"""Exclusive Access mode: during an event, only listed email addresses may use the site.

Admins are never locked out. Everyone else must be on the allowlist, which admins upload
as an Excel (.xlsx) or CSV file. Enforcement happens in the Flask-Login user loader, so a
blocked account is treated as signed out on every page, API call and socket connection.
"""
import csv
import io
import re
import zipfile

from models import db
from models.access_allowlist import AccessAllowlistEntry
from models.settings import Settings
from models.user import GOOGLE_DOMAIN

SETTING = 'exclusive_access_enabled'
BLOCKED_MESSAGE = "Event going on right now, you don't have access."
MAX_UPLOAD_BYTES = 5 * 1024 ** 2
MAX_UNCOMPRESSED_BYTES = 50 * 1024 ** 2
MAX_CELLS = 500_000
MAX_EMAILS = 20_000
EMAIL = re.compile(r'[A-Za-z0-9._%+\-]+@[A-Za-z0-9.\-]+\.[A-Za-z]{2,}')


class AllowlistError(ValueError):
    pass


def is_enabled():
    return Settings.get(SETTING, False, type='bool')


def set_enabled(enabled):
    Settings.set(SETTING, bool(enabled), 'bool', 'Only allowlisted emails can use the site')


def is_allowed(email):
    if not email:
        return False
    return db.session.query(
        AccessAllowlistEntry.query.filter_by(email=email.strip().lower()).exists()
    ).scalar()


def blocks(user):
    """True when Exclusive Access is on and this signed-in user may not use the site."""
    return (is_enabled() and not user.is_admin
            and not user.email.lower().endswith('@vit.ac.in') and not is_allowed(user.email))


def _cells_from_xlsx(data):
    try:
        archive = zipfile.ZipFile(io.BytesIO(data))
    except zipfile.BadZipFile as error:
        raise AllowlistError('The file is not a valid .xlsx workbook.') from error
    with archive:
        if sum(info.file_size for info in archive.infolist()) > MAX_UNCOMPRESSED_BYTES:
            raise AllowlistError('The workbook is too large once uncompressed.')

    from openpyxl import load_workbook

    try:
        workbook = load_workbook(io.BytesIO(data), read_only=True, data_only=True)
    except Exception as error:  # openpyxl raises many types for malformed files
        raise AllowlistError('The workbook could not be read.') from error
    try:
        for sheet in workbook.worksheets:
            for row in sheet.iter_rows(values_only=True):
                yield from row
    finally:
        workbook.close()


def _cells_from_csv(data):
    try:
        text = data.decode('utf-8-sig')
    except UnicodeDecodeError:
        text = data.decode('latin-1')
    for row in csv.reader(io.StringIO(text)):
        yield from row


def parse_allowlist(filename, data):
    """Return (emails, skipped_other_domain) found anywhere in the sheet's cells."""
    if len(data) > MAX_UPLOAD_BYTES:
        raise AllowlistError('The file must be 5 MB or smaller.')
    name = (filename or '').lower()
    if name.endswith('.xlsx'):
        cells = _cells_from_xlsx(data)
    elif name.endswith('.csv'):
        cells = _cells_from_csv(data)
    else:
        raise AllowlistError('Upload an Excel (.xlsx) or CSV file.')

    emails, skipped = set(), set()
    for count, cell in enumerate(cells):
        if count >= MAX_CELLS:
            raise AllowlistError('The sheet has too many cells.')
        if not isinstance(cell, str):
            continue
        for match in EMAIL.findall(cell):
            email = match.lower()
            (emails if email.endswith('@' + GOOGLE_DOMAIN) else skipped).add(email)
        if len(emails) > MAX_EMAILS:
            raise AllowlistError(f'The sheet lists more than {MAX_EMAILS} addresses.')
    return sorted(emails), sorted(skipped)


def replace_allowlist(emails, keep_existing=False):
    if not keep_existing:
        AccessAllowlistEntry.query.delete()
        existing = set()
    else:
        existing = {email for (email,) in db.session.query(AccessAllowlistEntry.email)}
    db.session.add_all(AccessAllowlistEntry(email=email) for email in emails if email not in existing)
    db.session.commit()
    return AccessAllowlistEntry.query.count()


def clear_allowlist():
    AccessAllowlistEntry.query.delete()
    db.session.commit()
