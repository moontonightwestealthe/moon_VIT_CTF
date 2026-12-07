"""Server-side registry for revocable, independently identified login sessions."""
import secrets
from datetime import timedelta

from flask import current_app, session
from redis.exceptions import RedisError

from services.cache import cache_service

SESSION_KEY = 'login_session_id'
PREFIX = 'auth:session:'


def create(identity):
    token = secrets.token_urlsafe(32)
    lifetime = current_app.config['PERMANENT_SESSION_LIFETIME']
    seconds = int(lifetime.total_seconds() if isinstance(lifetime, timedelta) else lifetime)
    cache_service.redis_client.set(PREFIX + token, identity, ex=seconds)
    session[SESSION_KEY] = token


def valid(identity):
    token = session.get(SESSION_KEY)
    if not isinstance(token, str) or len(token) != 43:
        return False
    try:
        return cache_service.redis_client.get(PREFIX + token) == identity
    except RedisError:
        current_app.logger.exception('Could not validate login session')
        return False


def revoke():
    token = session.get(SESSION_KEY)
    if not isinstance(token, str) or len(token) != 43:
        return
    cache_service.redis_client.delete(PREFIX + token)


def revoke_disallowed(entries):
    """Revoke all sessions whose current student email is absent from a valid sheet."""
    from models.user import User
    from services.login_allowlist import STUDENT_EMAIL, allowed_by_entries

    client = cache_service.redis_client
    keys = list(client.scan_iter(match=PREFIX + '*', count=500))
    if not keys:
        return set()
    values = client.mget(keys)
    pairs = [(key, value) for key, value in zip(keys, values) if isinstance(value, str)]
    user_ids = {int(value.split(':', 1)[0]) for _, value in pairs
                if ':' in value and value.split(':', 1)[0].isdigit()}
    if not user_ids:
        return set()
    users = {str(user.id): user for user in User.query.filter(User.id.in_(user_ids)).all()}
    revoked = set()
    for key, identity in pairs:
        user = users.get(identity.split(':', 1)[0])
        if (user and user.get_id() == identity and STUDENT_EMAIL.fullmatch(user.email or '')
                and not allowed_by_entries(user.email, entries)):
            # The identity is checked again before deleting, so a concurrent update
            # cannot cause a different session to be revoked.
            if client.get(key) == identity:
                client.delete(key)
                revoked.add(identity)
    return revoked
