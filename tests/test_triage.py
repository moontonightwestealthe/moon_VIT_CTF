import re
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch
from urllib.parse import parse_qs, urlsplit

from tests.ui_fixture import seed, app, Settings
from models import db
from models.challenge import Challenge
from models.file import ChallengeFile
from services.backup_paths import backup_dir, migrate_legacy_backups


class TriageTests(unittest.TestCase):
    def setUp(self):
        seed()
        self.client = app.test_client()
        root = Path(self.enterContext(TemporaryDirectory()))
        self.upload_folder = root / 'uploads'
        self.backup_folder = root / 'backups'
        self.enterContext(patch.dict(app.config, UPLOAD_FOLDER=self.upload_folder,
                                     BACKUP_FOLDER=self.backup_folder))

    def token(self, path='/login'):
        response = self.client.get(path)
        self.assertEqual(response.status_code, 200, path)
        return re.search(r'name="csrf-token" content="([^"]+)"', response.text).group(1)

    def login(self, admin=False):
        with self.client.session_transaction() as session:
            session['_user_id'] = '1:fixture-admin' if admin else '2:fixture-player'
            from tests.ui_fixture import register_test_session
            register_test_session(session)
            session['_fresh'] = True

    def write_upload(self, relative_path, contents):
        path = self.upload_folder / relative_path
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(contents)
        return path

    def challenge_file(self, *, enabled=True, published=True):
        contents = b'Attachment for the fixture challenge'
        relative_path = Path('challenges/1/stored.txt')
        path = self.write_upload(relative_path, contents)
        with app.app_context():
            challenge = db.session.get(Challenge, 1)
            challenge.is_enabled = enabled
            challenge.is_visible = published
            file_record = ChallengeFile(
                challenge=challenge, relative_path=str(relative_path), filepath=str(path),
                original_filename='challenge.txt', stored_filename=path.name, mime_type='text/plain',
            )
            db.session.add(file_record)
            db.session.commit()
            return file_record.get_download_url(), contents

    def test_anonymous_cannot_download_legacy_backup(self):
        contents = b'Private backup contents'
        path = 'backups/backup_20261121_123456.sql.gz'
        self.write_upload(path, contents)

        response = self.client.get(f'/files/{path}')
        self.assertIn(response.status_code, (302, 404))
        self.assertNotIn(contents, response.data)

        self.login(admin=True)
        response = self.client.get(f'/files/{path}')
        self.assertEqual(response.status_code, 404)
        self.assertNotIn(contents, response.data)

    def test_anonymous_challenge_file_uses_login_manager(self):
        url, contents = self.challenge_file()

        response = self.client.get(url)
        self.assertEqual(response.status_code, 302)
        location = urlsplit(response.location)
        self.assertEqual(location.path, '/login')
        self.assertEqual(parse_qs(location.query)['next'], [url])
        self.assertNotIn(contents, response.data)

        response = self.client.get(url, headers={'Accept': 'application/json'})
        self.assertEqual(response.status_code, 401)
        self.assertFalse(response.json['success'])

    def test_player_can_download_enabled_published_challenge_file(self):
        url, contents = self.challenge_file()
        self.login()

        with self.client.get(url) as response:
            self.assertEqual(response.status_code, 200)
            self.assertEqual(response.data, contents)
            self.assertEqual(response.headers['Content-Disposition'], 'attachment; filename=challenge.txt')

    def test_player_cannot_download_disabled_challenge_file(self):
        url, _ = self.challenge_file(enabled=False)
        self.login()
        self.assertEqual(self.client.get(url).status_code, 404)

    def test_player_cannot_download_unpublished_challenge_file(self):
        url, _ = self.challenge_file(published=False)
        self.login()
        self.assertEqual(self.client.get(url).status_code, 404)

    def test_only_admin_can_download_challenge_file_while_event_is_paused(self):
        url, contents = self.challenge_file()
        with app.app_context():
            Settings.set('ctf_paused', True, 'bool')

        self.login()
        self.assertEqual(self.client.get(url).status_code, 404)

        self.login(admin=True)
        with self.client.get(url) as response:
            self.assertEqual(response.status_code, 200)
            self.assertEqual(response.data, contents)

    def test_backup_dir_is_outside_upload_folder(self):
        with app.app_context():
            directory = backup_dir()
            self.assertEqual(directory, self.backup_folder.resolve())
            self.assertTrue(directory.is_dir())
            self.assertFalse(directory.is_relative_to(self.upload_folder.resolve()))
            with patch.dict(app.config, BACKUP_FOLDER=self.upload_folder / 'backups'):
                with self.assertRaises(ValueError):
                    backup_dir()

    def test_legacy_backup_migration_skips_conflicts_and_is_idempotent(self):
        legacy = self.write_upload('backups/backup_old.sql.gz', b'Legacy dump')
        metadata = self.write_upload('backups/backup_old.json', b'{"legacy": true}')
        duplicate = self.write_upload('backups/backup_existing.sql.gz', b'Older dump')
        with app.app_context():
            directory = backup_dir()
            existing = directory / duplicate.name
            existing.write_bytes(b'Newer dump')
            with self.assertLogs(app.logger, level='INFO') as logs:
                migrate_legacy_backups()
                migrate_legacy_backups()

        self.assertEqual(len(logs.records), 2)
        self.assertFalse(legacy.exists())
        self.assertFalse(metadata.exists())
        self.assertEqual((directory / legacy.name).read_bytes(), b'Legacy dump')
        self.assertEqual((directory / metadata.name).read_bytes(), b'{"legacy": true}')
        self.assertEqual(existing.read_bytes(), b'Newer dump')
        self.assertEqual(duplicate.read_bytes(), b'Older dump')
