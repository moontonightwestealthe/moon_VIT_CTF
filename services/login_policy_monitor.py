"""Reconcile active sessions and sockets after the operator edits the workbook."""
from gevent.lock import Semaphore
from pathlib import Path
from flask import current_app
from models import db
from models.user import User
from services.login_allowlist import STUDENT_EMAIL, allowed_by_entries, read_entries
from services.login_sessions import revoke_disallowed
from services.websocket import _connections, disconnect_identities, socketio

_lock = Semaphore()
_started = False
_last_entries = None
_last_signature = None


def _file_signature():
    path = Path(current_app.config['LOGIN_ALLOWLIST_PATH'])
    try:
        info = path.stat()
    except OSError:
        return None
    return (str(path), info.st_dev, info.st_ino, info.st_size,
            info.st_mtime_ns, info.st_ctime_ns)


def reconcile(force=False):
    """Apply a readable workbook snapshot. Failed reads never revoke sessions."""
    global _last_entries, _last_signature
    with _lock:
        signature = _file_signature()
        if signature is None or (not force and signature == _last_signature):
            return
        entries = read_entries()
        if entries is None:
            return
        # An editor may replace or rewrite the file while it is being read.
        # Retry on the next check instead of applying a stale snapshot.
        if _file_signature() != signature:
            return
        # Each worker checks its own connections; another worker may have already
        # removed the shared Redis session records.
        identities = set(_connections.values())
        ids = {int(identity.split(':', 1)[0]) for identity in identities
               if ':' in identity and identity.split(':', 1)[0].isdigit()}
        users = {str(user.id): user for user in User.query.filter(User.id.in_(ids)).all()} if ids else {}
        disconnected = set()
        for identity in identities:
            user = users.get(identity.split(':', 1)[0])
            if (user and user.get_id() == identity and STUDENT_EMAIL.fullmatch(user.email or '')
                    and not allowed_by_entries(user.email, entries)):
                disconnected.add(identity)
        try:
            if force or entries != _last_entries:
                revoke_disallowed(entries)
                _last_entries = entries.copy()
            _last_signature = signature
        finally:
            # Even if Redis is down, removed users must leave local broadcast rooms.
            disconnect_identities(disconnected)


def start(app):
    """Start once per worker; called after the worker fork, never in the master."""
    global _started
    if _started or app.testing:
        return
    _started = True

    def run():
        while True:
            try:
                with app.app_context():
                    try:
                        reconcile()
                    finally:
                        db.session.remove()
            except Exception:
                app.logger.exception('Could not reconcile login authorization')
            socketio.sleep(2)

    socketio.start_background_task(run)
    app.logger.info('Login authorization monitor started')
