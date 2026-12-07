import unittest

from tests.ui_fixture import app, seed

URL = '/admin/api/versions'


class VersionInventoryTests(unittest.TestCase):
    def setUp(self):
        seed()
        self.client = app.test_client()

    def login(self, user):
        with self.client.session_transaction() as session:
            session['_user_id'] = user
            from tests.ui_fixture import register_test_session
            register_test_session(session)
            session['_fresh'] = True

    def test_only_admins_can_read_versions(self):
        self.assertEqual(self.client.get(URL, headers={'Accept': 'application/json'}).status_code, 401)
        self.login('2:fixture-player')
        response = self.client.get(URL)
        self.assertNotEqual(response.status_code, 200)
        self.assertNotIn(b'python_packages', response.data)

    def test_admin_gets_live_inventory(self):
        self.login('1:fixture-admin')
        response = self.client.get(URL)
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.headers['Cache-Control'], 'no-store')
        data = response.json
        names = {row['name'].lower() for row in data['python_packages']}
        self.assertTrue({'flask', 'pillow', 'sqlalchemy'} <= names)
        self.assertIn('react', {row['name'] for row in data['frontend_packages']})
        self.assertIn('Python', {row['name'] for row in data['runtime']})
        self.assertIn(b'versions-dialog', self.client.get('/admin/settings').data)


if __name__ == '__main__':
    unittest.main()
