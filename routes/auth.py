import re
from datetime import datetime
from urllib.parse import unquote, urlsplit
from uuid import uuid4

from authlib.integrations.flask_client import OAuth
from authlib.integrations.base_client import OAuthError
from flask import Blueprint, current_app, flash, get_flashed_messages, jsonify, redirect, render_template, request, session, url_for
from flask_login import current_user, login_required, login_user, logout_user
from joserfc.errors import JoseError
from requests.exceptions import RequestException
from sqlalchemy import func
from sqlalchemy.exc import IntegrityError

from models import db
from models.user import GOOGLE_DOMAIN, User
from routes.arena import arena_page
from security_utils import CSRFProtection
from utils.audit import log_audit_event
from utils.identity import first_name, initials, split_vit_name


auth_bp = Blueprint('auth', __name__)
oauth = OAuth()
oauth.register(
    'google',
    server_metadata_url='https://accounts.google.com/.well-known/openid-configuration',
    client_kwargs={'scope': 'openid email profile', 'code_challenge_method': 'S256', 'default_timeout': 10},
)


def google_login_configured():
    secret = current_app.secret_key
    if not current_app.testing and (
        not secret or len(secret) < 32 or secret.startswith(('dev-secret-key', 'change-this'))
    ):
        return False
    return all(current_app.config.get(key) for key in (
        'GOOGLE_CLIENT_ID', 'GOOGLE_CLIENT_SECRET', 'GOOGLE_REDIRECT_URI',
    ))


def _local_next(value):
    if not value:
        return None
    decoded = unquote(value)
    if (not decoded.startswith('/') or decoded.startswith('//') or '\\' in decoded
            or any(ord(char) < 32 for char in decoded)):
        return None
    return value if not urlsplit(decoded).netloc else None


def _google_identity(claims):
    if not claims or claims.get('email_verified') is not True or claims.get('hd') != GOOGLE_DOMAIN:
        return None
    email = claims.get('email')
    subject = claims.get('sub')
    if not isinstance(email, str) or len(email) > 120 or not isinstance(subject, str) or not 0 < len(subject) <= 255:
        return None
    email = email.lower()
    if not re.fullmatch(r'[a-z0-9._%+\-]+@vitstudent\.ac\.in', email):
        return None
    return subject, email


def _sign_in_google_user(subject, email, name):
    # Google subject identifies returning users. A verified Workspace address can
    # claim a matching old participant row once, retaining its ID and progress.
    for _ in range(3):
        user = User.query.filter_by(google_sub=subject).first()
        email_matches = User.query.filter(func.lower(User.email) == email).limit(2).all()
        if len(email_matches) > 1:
            return None
        existing = next(iter(email_matches), None)
        if existing and (existing.google_sub not in (None, subject) or (user and user.id != existing.id)):
            return None
        user = user or existing
        try:
            _, reg_no = split_vit_name(name if isinstance(name, str) else None, '')
            if user is None:
                username = reg_no or email.split('@', 1)[0][:80]
                if User.query.filter_by(username=username).first():
                    username = f'{username[:67]}-{uuid4().hex[:12]}'
                user = User(username=username, email=email, google_sub=subject)
                db.session.add(user)
            elif not user.is_active:
                return None
            elif user.google_sub is None:
                linked = User.query.filter_by(id=user.id, google_sub=None).update(
                    {User.google_sub: subject, User.admin_granted: False}
                )
                if not linked:
                    db.session.rollback()
                    continue

            user.email = email
            if reg_no and user.username != reg_no:
                owner = User.query.filter_by(username=reg_no).first()
                if owner is None or owner.id == user.id:
                    user.username = reg_no
            if isinstance(name, str) and name.strip():
                user.full_name = name.strip()[:120]
            user.last_login = datetime.utcnow()
            user.last_ip_address = request.remote_addr
            db.session.commit()
            return user
        except IntegrityError:
            db.session.rollback()
    return None


@auth_bp.get('/login')
def login():
    if current_user.is_authenticated:
        return redirect(url_for('index'))
    return arena_page() or render_template('login.html', google_enabled=google_login_configured(),
                                          next_page=_local_next(request.args.get('next')))


@auth_bp.get('/api/session')
def session_info():
    from models.settings import Settings

    messages = get_flashed_messages(with_categories=True) if request.args.get('messages') else []
    user = None
    if current_user.is_authenticated:
        display_name, reg_no = split_vit_name(current_user.full_name, current_user.username)
        user = {
            'id': current_user.id, 'username': current_user.username, 'email': current_user.email,
            'full_name': current_user.full_name, 'is_admin': current_user.is_admin,
            'created_at': current_user.created_at.isoformat() if current_user.created_at else None,
            'display_name': display_name, 'first_name': first_name(display_name),
            'reg_no': reg_no, 'initials': initials(display_name),
        }
    logo = Settings.get('ctf_logo', '')
    event = {
        'name': Settings.get('ctf_name', current_app.config['CTF_NAME']),
        'subtitle': Settings.get('event_subtitle', ''),
        'description': Settings.get('ctf_description', current_app.config['CTF_DESCRIPTION']),
        'logo': url_for('serve_logo', filename=logo) if logo else None,
        'scoreboard_visible': Settings.get('scoreboard_visible', True, type='bool'),
        'first_blood_bonus': Settings.get('first_blood_bonus', 0, type='int'),
        'act_system': Settings.get('act_system_enabled', False, type='bool'),
        'theme': Settings.get('site_theme', 'default'),
        'background_css': Settings.get('custom_background_css', '')
        if Settings.get('custom_background_enabled', False, type='bool') else '',
    }
    response = jsonify(user=user, csrf_token=CSRFProtection.generate_csrf_token(),
                       google_enabled=google_login_configured(), messages=messages, event=event)
    response.headers['Cache-Control'] = 'no-store'
    return response


@auth_bp.get('/auth/google')
def google_login():
    if current_user.is_authenticated:
        return redirect(url_for('index'))
    if not google_login_configured():
        return redirect(url_for('auth.login'))
    session['google_next'] = _local_next(request.args.get('next'))
    try:
        return oauth.google.authorize_redirect(current_app.config['GOOGLE_REDIRECT_URI'],
                                               hd=GOOGLE_DOMAIN, prompt='select_account')
    except (OAuthError, RequestException, ValueError):
        flash('Google sign-in is temporarily unavailable. Please try again.', 'error')
        return redirect(url_for('auth.login'))


@auth_bp.get('/auth/google/callback')
def google_callback():
    if not google_login_configured():
        return redirect(url_for('auth.login'))
    next_page = session.pop('google_next', None)
    try:
        claims = oauth.google.authorize_access_token().get('userinfo')
    except (OAuthError, JoseError, RequestException, ValueError):
        claims = None

    identity = _google_identity(claims)
    if not identity:
        log_audit_event(action='LOGIN_FAILED')
        flash(f'Sign in with a verified Google Workspace account at @{GOOGLE_DOMAIN}.', 'error')
        return redirect(url_for('auth.login'))

    user = _sign_in_google_user(*identity, claims.get('name'))
    if user is None:
        log_audit_event(action='LOGIN_FAILED')
        flash('This account cannot sign in. Contact an event administrator.', 'error')
        return redirect(url_for('auth.login'))

    session.clear()
    login_user(user)
    log_audit_event(user_id=user.id, action='LOGIN_SUCCESS')
    destination = 'admin.dashboard' if user.is_admin else 'challenges.list_challenges'
    return redirect(next_page or url_for(destination))


@auth_bp.post('/logout')
@login_required
@CSRFProtection.csrf_protect()
def logout():
    user_id = current_user.id
    logout_user()
    session.clear()
    log_audit_event(user_id=user_id, action='LOGOUT')
    flash('You have been logged out', 'info')
    return redirect(url_for('index'))


@auth_bp.get('/profile')
@auth_bp.get('/api/profile', defaults={'as_json': True}, endpoint='profile_data')
@login_required
def profile(as_json=False):
    from services.scoring import ScoringService

    if not as_json:
        page = arena_page()
        if page is not None:
            return page
    progress = ScoringService.get_user_progress(current_user.id)
    if as_json:
        return jsonify(progress)
    return render_template('profile.html', user=current_user, progress=progress)
