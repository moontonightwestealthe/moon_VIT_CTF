"""Display names derived from VIT account names."""
import re


_REG_NO = re.compile(r'\b\d{2}[A-Z]{3}\d{4}\b', re.IGNORECASE)


def split_vit_name(full_name, username):
    """Return the display name and optional uppercased registration number."""
    name = full_name or ''
    match = _REG_NO.search(name)
    if match:
        name = re.sub(r'\(\s*\)', '', _REG_NO.sub(' ', name))
    name = ' '.join(name.split())
    if name.casefold() == (username or '').casefold() and re.search(r'[._+@\d]', name):
        name = ''
    display_name = name.title() or 'Participant'
    return display_name, match.group().upper() if match else None


def first_name(display_name):
    words = (display_name or '').split(maxsplit=1)
    return words[0] if words else ''


def initials(display_name):
    words = (display_name or '').split()
    return ''.join(word[0] for word in words[:2]).upper()[:2]
