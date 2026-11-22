import unittest
from types import SimpleNamespace
from unittest.mock import patch

from tests.ui_fixture import app, seed
from sqlalchemy import create_engine, inspect, text
from models import db
from models.user import User
from routes.auth import oauth
from scripts.individual_schema import ensure_individual_schema


class GoogleLogin(unittest.TestCase):
    def setUp(self):
        seed()
        app.config.update(GOOGLE_CLIENT_ID='fixture', GOOGLE_CLIENT_SECRET='fixture',
                          GOOGLE_REDIRECT_URI='http://localhost/auth/google/callback')
        self.addCleanup(app.config.update, GOOGLE_CLIENT_ID='', GOOGLE_CLIENT_SECRET='', GOOGLE_REDIRECT_URI='')
        self.client = app.test_client()

    def callback(self, **overrides):
        claims = dict(sub='google-1', email='student@vitstudent.ac.in',
                      hd='vitstudent.ac.in', email_verified=True, name='VIT Student')
        claims.update(overrides)
        with app.app_context():
            client = oauth.create_client('google')
        with patch.object(client, 'authorize_access_token', return_value={'userinfo': claims}):
            return self.client.get('/auth/google/callback')

    def test_verified_student_keeps_identity_when_email_changes(self):
        self.assertEqual(self.callback().location, '/challenges/')
        self.assertEqual(self.client.get('/api/session').json['user']['username'], 'student')
        csrf = self.client.get('/api/session').json['csrf_token']
        self.client.post('/logout', headers={'X-CSRF-Token': csrf})
        self.assertEqual(self.callback(email='renamed@vitstudent.ac.in').location, '/challenges/')
        user = self.client.get('/api/session').json['user']
        self.assertEqual(user['username'], 'student')
        self.assertEqual(user['email'], 'renamed@vitstudent.ac.in')
        self.assertFalse(user['is_admin'])

    def test_domain_host_and_verification_are_all_required(self):
        for overrides in (
            {'email': 'student@gmail.com'},
            {'email': 'student@vitstudent.ac.in.example.com'},
            {'hd': None}, {'hd': 'example.com'}, {'email_verified': False}, {'sub': ''},
        ):
            with self.subTest(overrides=overrides):
                self.assertEqual(self.callback(**overrides).location, '/login')
                self.assertIsNone(self.client.get('/api/session').json['user'])

    def test_registration_number_becomes_username_on_sign_in(self):
        self.assertEqual(self.callback().location, '/challenges/')
        csrf = self.client.get('/api/session').json['csrf_token']
        self.client.post('/logout', headers={'X-CSRF-Token': csrf})
        self.assertEqual(self.callback(name='Student Name (24bce1234)').location, '/challenges/')
        self.assertEqual(self.client.get('/api/session').json['user']['username'], '24BCE1234')

    def test_registration_number_collision_does_not_prevent_sign_in(self):
        with app.app_context():
            db.session.add(User(username='24BCE1234', email='other@vitstudent.ac.in'))
            db.session.commit()
        self.assertEqual(self.callback(name='Student Name (24BCE1234)').location, '/challenges/')
        self.assertTrue(self.client.get('/api/session').json['user']['username'].startswith('24BCE1234-'))

    def test_legacy_link_resets_role_and_config_controls_bootstrap(self):
        with app.app_context():
            old = User(username='existing', email='student@vitstudent.ac.in', admin_granted=True)
            db.session.add(old)
            db.session.commit()
            old_id = old.id
        self.assertEqual(self.callback().location, '/challenges/')
        user = self.client.get('/api/session').json['user']
        self.assertEqual(user['id'], old_id)
        self.assertFalse(user['is_admin'])

        self.client = app.test_client()
        app.config['GOOGLE_ADMIN_EMAILS'] = frozenset({'organizer@vitstudent.ac.in'})
        self.assertEqual(self.callback(sub='organizer', email='organizer@vitstudent.ac.in').location, '/admin/')
        self.assertTrue(self.client.get('/api/session').json['user']['is_admin'])

    def test_unbound_session_disabled_user_and_missing_oauth_state_cannot_authenticate(self):
        with self.client.session_transaction() as session:
            session['_user_id'] = '1'
        self.assertIsNone(self.client.get('/api/session').json['user'])
        self.assertEqual(self.client.get('/auth/google/callback?code=untracked&state=unknown').location, '/login')
        self.assertIsNone(self.client.get('/api/session').json['user'])
        with app.app_context():
            db.session.get(User, 2).is_active = False
            db.session.commit()
        self.assertEqual(self.callback(sub='fixture-player', email='player@vitstudent.ac.in').location, '/login')
        self.assertIsNone(self.client.get('/api/session').json['user'])

    def test_legacy_login_and_team_endpoints_are_gone(self):
        self.assertEqual(self.client.post('/login', data={'username': 'preview-admin'}).status_code, 405)
        for path in ('/register', '/forgot-password', '/setup/', '/teams/', '/admin/flag-abuse',
                     '/admin/cheating-detection/analyze'):
            self.assertEqual(self.client.get(path).status_code, 404)

    def test_legacy_schema_upgrade_retains_user_and_is_idempotent(self):
        engine = create_engine('sqlite://')
        self.addCleanup(engine.dispose)
        seed_value = 'a' * 48
        challenge_flags = [
            {'id': 1, 'docker': True, 'flag': f'CYS{{{seed_value}}}'},
            {'id': 2, 'docker': False, 'flag': f'CYS{{{seed_value}}}'},
            {'id': 3, 'docker': True, 'flag': f'CYS{{{seed_value}}}'},
            {'id': 4, 'docker': True, 'flag': f'cys{{{seed_value}}}'},
            {'id': 5, 'docker': True, 'flag': f'CYS_CUSTOM{{{seed_value}}}'},
            {'id': 6, 'docker': True, 'flag': 'CYS{static_answer}'},
        ]
        with engine.begin() as connection:
            connection.execute(text('CREATE TABLE users (id INTEGER PRIMARY KEY, email TEXT, password_hash TEXT NOT NULL)'))
            connection.execute(text("INSERT INTO users VALUES (1, 'student@vitstudent.ac.in', 'old-hash')"))
            connection.execute(text('CREATE TABLE flag_abuse_attempts (id INTEGER PRIMARY KEY)'))
            connection.execute(text('CREATE TABLE challenges (id INTEGER PRIMARY KEY, docker_enabled BOOLEAN, flag TEXT)'))
            connection.execute(text('CREATE TABLE challenge_flags (id INTEGER PRIMARY KEY, challenge_id INTEGER, flag_value TEXT, flag_label TEXT)'))
            connection.execute(text('INSERT INTO challenges VALUES (:id, :docker, :flag)'), challenge_flags)
            connection.execute(text("INSERT INTO challenge_flags VALUES (1, 3, :flag, 'Primary Flag')"),
                               {'flag': challenge_flags[2]['flag']})
        with patch('scripts.individual_schema.db', SimpleNamespace(engine=engine)), \
                patch('scripts.individual_schema.Settings.get', return_value=None):
            ensure_individual_schema()
            ensure_individual_schema()
        schema = inspect(engine)
        self.assertEqual({column['name'] for column in schema.get_columns('users')}, {'id', 'email', 'google_sub'})
        self.assertTrue(any(index['unique'] and index['column_names'] == ['google_sub']
                            for index in schema.get_indexes('users')))
        self.assertFalse(schema.has_table('flag_abuse_attempts'))
        with engine.connect() as connection:
            self.assertEqual(connection.execute(text('SELECT email FROM users WHERE id=1')).scalar(),
                             'student@vitstudent.ac.in')
            self.assertEqual(connection.execute(text('SELECT flag FROM challenges ORDER BY id')).scalars().all(),
                             [f'VIT{{{seed_value}}}', *(row['flag'] for row in challenge_flags[1:])])
            self.assertEqual(connection.execute(text('SELECT flag_value FROM challenge_flags')).scalar(),
                             challenge_flags[2]['flag'])
