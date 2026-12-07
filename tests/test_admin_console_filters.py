import csv
import io
import re
import unittest
from datetime import datetime

from models import db
from models.challenge import Challenge
from models.hint import HintUnlock
from models.settings import Settings
from models.submission import Submission
from models.user import User
from tests.ui_fixture import app, seed
from utils.flag_hmac import generate_hmac_flag


class AdminConsoleTests(unittest.TestCase):
    def setUp(self):
        seed()
        self.client = app.test_client()
        with self.client.session_transaction() as session:
            session['_user_id'] = '1:fixture-admin'
            from tests.ui_fixture import register_test_session
            register_test_session(session)
            session['_fresh'] = True

    def test_hint_log_filters_search_all_rows_and_use_platform_dates(self):
        with app.app_context():
            Settings.set('timezone', 'Asia/Kolkata')
            for index in range(51):
                db.session.add(HintUnlock(
                    hint_id=1, user_id=2, cost_paid=index,
                    unlocked_at=datetime(2026, 11, 21, 20, index),
                ))
            db.session.add(HintUnlock(
                hint_id=1, user_id=2, cost_paid=999,
                unlocked_at=datetime(2026, 11, 22, 18, 30),
            ))
            db.session.commit()

        filters = '?user=PREVIEW-PLAYER&challenge=Inspect&start_date=2026-11-22&end_date=2026-11-22'
        first = self.client.get('/admin/hint-logs' + filters)
        self.assertEqual(first.status_code, 200)
        self.assertIn('id="totalHints">51<', first.text)
        self.assertIn('end_date=2026-11-22', first.text)
        second = self.client.get('/admin/hint-logs' + filters + '&page=2')
        self.assertIn('2026-11-22 01:30:00', second.text)
        self.assertIn('id="totalHints">0<', self.client.get('/admin/hint-logs?user=%25').text)
        self.assertEqual(self.client.get('/admin/hint-logs/api?user_id=2').json['total'], 52)

    def test_user_directory_and_export_identify_admins_and_escape_formulas(self):
        with app.app_context():
            player = db.session.get(User, 2)
            player.username = '=preview'
            player.full_name = '@student name 24BYB1004'
            player.is_active = False
            db.session.add(Submission(user_id=2, challenge_id=1, submitted_flag='local-attempt', is_correct=False))
            db.session.commit()

        directory = self.client.get('/admin/users')
        self.assertIn('1 registered participant', directory.text)
        self.assertIn('data-role="admin"', directory.text)
        self.assertIn('data-status="disabled"', directory.text)
        self.assertIn('24byb1004', directory.text)
        self.assertIn('<td>24BYB1004</td>', directory.text)
        self.assertNotIn('>player@vitstudent.ac.in<', directory.text)
        activity = self.client.get('/admin/users/2/activity')
        self.assertEqual(activity.status_code, 200)
        self.assertIn('@Student Name activity', activity.text)
        self.assertNotIn('=preview', activity.text)
        self.assertIn('local-attempt', activity.text)
        self.assertIn('Incorrect', activity.text)

        response = self.client.get('/admin/users/export')
        self.assertEqual(response.status_code, 200)
        self.assertIn('"ID","Username"', response.text)
        admin, player = list(csv.DictReader(io.StringIO(response.text)))
        self.assertEqual(admin['Role'], 'Admin')
        self.assertEqual(player['Role'], 'Participant')
        self.assertEqual(player['Status'], 'Disabled')
        self.assertEqual(player['Username'], "'=preview")
        self.assertEqual(player['Display name'], "'@Student Name")
        self.assertEqual(player['Reg no'], '24BYB1004')

    def test_dynamic_verification_supports_user_challenge_without_an_instance(self):
        with app.app_context():
            challenge = db.session.get(Challenge, 1)
            challenge.docker_enabled = True
            challenge.flag = 'local{placeholder}'
            db.session.commit()
            flag = generate_hmac_flag(1, None, 2, 'local')

        page = self.client.get('/admin/dynamic-flags')
        self.assertEqual(page.status_code, 200)
        self.assertIn('<code>local</code>', page.text)
        csrf_token = re.search(r'name="csrf-token" content="([^"]+)"', page.text).group(1)
        endpoint = '/admin/dynamic-flags/verify'
        for user_id, valid in [(2, True), (1, False)]:
            with self.subTest(user_id=user_id):
                response = self.client.post(
                    endpoint, json={'user_id': user_id, 'challenge_id': 1, 'submitted_flag': flag},
                    headers={'X-CSRF-Token': csrf_token},
                )
                self.assertEqual(response.status_code, 200)
                self.assertIs(response.json['verification']['valid'], valid)

