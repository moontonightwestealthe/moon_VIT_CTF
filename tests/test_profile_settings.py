import base64
import io
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

from sqlalchemy import inspect, text

from tests.ui_fixture import app, seed
from models import db
from models.user import User
from scripts.db_schema import ensure_user_profile_schema
from services.cache import cache_service
from services.standings import set_frozen


PNG = base64.b64decode(
    'iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAQAAAC1HAwCAAAAC0lEQVR42mP8/x8AAwMCAO+j3ioAAAAASUVORK5CYII='
)
SETTINGS = '/api/profile/settings'
STANDINGS = '/scoreboard/api/view'


class ProfileSettingsTests(unittest.TestCase):
    def setUp(self):
        seed()
        folder = self.enterContext(TemporaryDirectory(dir=Path.cwd()))
        self.folder = Path(folder)
        self.enterContext(patch.dict(app.config, {'AVATAR_UPLOAD_FOLDER': folder}))
        self.client = app.test_client()
        self.token = self.login()

    def login(self, admin=False):
        with self.client.session_transaction() as session:
            session['_user_id'] = '1:fixture-admin' if admin else '2:fixture-player'
            from tests.ui_fixture import register_test_session
            register_test_session(session)
            session['_fresh'] = True
        return self.client.get('/api/session').json['csrf_token']

    def save(self, **data):
        response = self.client.post(SETTINGS, data=data, content_type='multipart/form-data',
                                    headers={'X-CSRF-Token': self.token})
        response.request.input_stream.close()
        return response

    def test_saved_and_submitted_display_names_are_ignored(self):
        with app.app_context():
            db.session.execute(text("UPDATE users SET display_name = 'Legacy alias' WHERE id = 2"))
            db.session.commit()

        expected = {'public_name': 'Preview Player', 'avatar_url': None}
        self.assertEqual(self.client.get(SETTINGS).json, expected)
        response = self.save(display_name='New alias')
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json, expected)
        with app.app_context():
            self.assertEqual(db.session.execute(text('SELECT display_name FROM users WHERE id = 2')).scalar(),
                             'Legacy alias')

    def test_avatar_rejects_wrong_magic_and_oversize_file(self):
        fake = self.save(avatar=(io.BytesIO(b'plain text'), 'fake.png', 'image/png'))
        self.assertEqual(fake.status_code, 400)
        oversized = PNG.ljust(app.config['AVATAR_MAX_BYTES'] + 1, b'\x00')
        self.assertEqual(self.save(avatar=(io.BytesIO(oversized), 'big.png')).status_code, 413)
        self.assertIsNone(self.client.get(SETTINGS).json['avatar_url'])
        self.assertEqual(list(self.folder.iterdir()), [])

    def test_avatar_requires_login_and_is_removed_on_replace_or_clear(self):
        response = self.save(avatar=(io.BytesIO(PNG), 'picture.png', 'text/plain'))
        self.assertEqual(response.status_code, 200)
        first = response.json['avatar_url']
        anonymous = app.test_client().get(first, headers={'Accept': 'application/json'})
        self.assertEqual(anonymous.status_code, 401)
        with self.client.get(first) as picture:
            self.assertEqual(picture.status_code, 200)
            self.assertEqual(picture.mimetype, 'image/png')
            self.assertEqual(picture.headers['X-Content-Type-Options'], 'nosniff')
            self.assertTrue(picture.data.startswith(b'\x89PNG\r\n\x1a\n'))  # re-encoded, not the raw upload

        replaced = self.save(avatar=(io.BytesIO(PNG), 'picture.png'))
        self.assertEqual(replaced.status_code, 200)
        second = replaced.json['avatar_url']
        self.assertNotEqual(first, second)
        self.assertEqual(self.client.get(first).status_code, 404)
        self.assertIsNone(self.save(remove_avatar='1').json['avatar_url'])
        self.assertEqual(self.client.get(second).status_code, 404)
        self.assertEqual(list(self.folder.iterdir()), [])

    def test_profile_and_live_and_frozen_leaderboard_use_current_identity(self):
        with app.app_context():
            player = db.session.get(User, 2)
            player.username = 'anirudhreddy.b2024'
            player.full_name = 'ANIRUDH REDDY B 24BYB1004'
            db.session.commit()
        initial = self.client.get(STANDINGS).json['me']
        cache_service.set_user_score(2, 123)
        updated = self.save(avatar=(io.BytesIO(PNG), 'picture.png'))
        self.assertEqual(updated.status_code, 200)
        self.assertIsNone(cache_service.get_user_score(2))
        self.assertIsNone(cache_service.get('scoreboard:individual'))
        avatar_url = updated.json['avatar_url']
        standings = self.client.get(STANDINGS).json
        for profile in (self.client.get('/api/session').json['user'], self.client.get('/api/profile').json,
                        standings['rows'][0], standings['me']):
            self.assertEqual(profile['public_name'], 'Anirudh Reddy B')
            self.assertEqual(profile['reg_no'], '24BYB1004')
            self.assertEqual(profile['avatar_url'], avatar_url)
        self.assertNotIn('username', standings['me'])

        with app.app_context():
            set_frozen(True)
        self.assertEqual(self.save(remove_avatar='1').status_code, 200)
        frozen = self.client.get(STANDINGS).json['me']
        self.assertEqual(frozen['public_name'], 'Anirudh Reddy B')
        self.assertEqual(frozen['reg_no'], '24BYB1004')
        self.assertIsNone(frozen['avatar_url'])
        self.assertEqual(frozen['rank'], initial['rank'])
        self.assertEqual(frozen['score'], initial['score'])

    def test_profile_post_requires_csrf_token(self):
        response = self.client.post(SETTINGS, data={'remove_avatar': '1'},
                                    content_type='multipart/form-data')
        self.assertEqual(response.status_code, 403)
        self.assertIsNone(self.client.get(SETTINGS).json['avatar_url'])

    def test_schema_upgrade_is_idempotent_on_existing_sqlite_table(self):
        with app.app_context():
            db.drop_all()
            with db.engine.begin() as connection:
                connection.execute(text('CREATE TABLE users (id INTEGER PRIMARY KEY, username VARCHAR(80))'))
                connection.execute(text("INSERT INTO users VALUES (1, 'existing')"))
            self.addCleanup(seed)
            ensure_user_profile_schema()
            ensure_user_profile_schema()
            with db.engine.connect() as connection:
                self.assertEqual(connection.execute(text('SELECT * FROM users')).one(), (1, 'existing', None, None))
                self.assertTrue(any(index['unique'] and index['column_names'] == ['display_name']
                                    for index in inspect(connection).get_indexes('users')))
