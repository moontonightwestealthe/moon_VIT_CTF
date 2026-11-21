import os
import shutil
from pathlib import Path
from tempfile import TemporaryDirectory

from flask import current_app


def backup_dir():
    """Return the private backup directory, creating it when needed."""
    directory = Path(current_app.config['BACKUP_FOLDER']).resolve()
    if directory.is_relative_to(Path(current_app.config['UPLOAD_FOLDER']).resolve()):
        raise ValueError('BACKUP_FOLDER must be outside UPLOAD_FOLDER')
    directory.mkdir(mode=0o700, parents=True, exist_ok=True)
    return directory


def migrate_legacy_backups():
    """Move old backup files out of uploads, leaving existing names alone."""
    legacy_dir = Path(current_app.config['UPLOAD_FOLDER']) / 'backups'
    if legacy_dir.is_symlink() or not legacy_dir.is_dir():
        return

    destination = backup_dir()
    for source in legacy_dir.iterdir():
        target = destination / source.name
        if source.is_symlink() or not source.is_file() or target.exists():
            continue

        try:
            # Stage the copy on the destination volume so a partial copy is never published.
            # The hard link publishes it atomically without replacing an existing backup.
            with TemporaryDirectory(prefix='.migration-', dir=destination) as staging_dir:
                staged_file = Path(staging_dir) / source.name
                shutil.copy2(source, staged_file)
                os.link(staged_file, target)
        except (FileNotFoundError, FileExistsError):
            # Another process may have migrated this file during startup.
            continue

        source.unlink(missing_ok=True)
        current_app.logger.info('Migrated legacy backup %s to %s', source.name, destination)
