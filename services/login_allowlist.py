"""Backend policy for VIT login, backed by an operator-maintained workbook."""
import re
from pathlib import Path

from flask import current_app
from services.exclusive_access import _cells_from_xlsx, MAX_CELLS, MAX_UPLOAD_BYTES

STUDENT_EMAIL = re.compile(r'[a-z0-9._%+\-]+@vitstudent\.ac\.in\Z')
STAFF_EMAIL = re.compile(r'[a-z0-9._%+\-]+@vit\.ac\.in\Z')


def read_entries():
    """Return a validated snapshot, or None when the workbook cannot be read."""
    try:
        path = Path(current_app.config['LOGIN_ALLOWLIST_PATH'])
        with path.open('rb') as source:
            data = source.read(MAX_UPLOAD_BYTES + 1)
        if len(data) > MAX_UPLOAD_BYTES:
            raise ValueError('workbook exceeds size limit')
        entries = set()
        for index, cell in enumerate(_cells_from_xlsx(data)):
            if index >= MAX_CELLS:
                raise ValueError('workbook exceeds cell limit')
            if isinstance(cell, str):
                entries.add(cell.strip().lower())
        return entries
    except Exception:
        current_app.logger.exception('Could not read login allowlist; denying student access')
        return None


def allowed_by_entries(email, entries):
    if not isinstance(email, str):
        return False
    if STAFF_EMAIL.fullmatch(email):
        return True
    return bool(STUDENT_EMAIL.fullmatch(email) and entries is not None and
                (email in entries or '*@vitstudent.ac.in' in entries))


def allowed(email):
    if isinstance(email, str) and STAFF_EMAIL.fullmatch(email):
        return True
    return allowed_by_entries(email, read_entries())
