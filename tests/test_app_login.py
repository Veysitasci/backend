"""Dolunay Digital mobil uygulamasının girişi: sitedeki onaydan uygulamadaki API anahtarına kadar."""
import base64
import hashlib
import os
import sys
import unittest
from unittest import mock

sys.path.append(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))

from backend.app import create_app
from backend.extensions import db, generate_token, limiter
from backend.models.user import User, UserSession

SITE = {'Origin': 'https://api.dolunaydigital.com', 'User-Agent': 'Mozilla/5.0 (Linux; Android 15) Chrome/140'}
APP = {'User-Agent': 'okhttp/5.0'}
VERIFIER = 'v' * 64
CHALLENGE = base64.urlsafe_b64encode(hashlib.sha256(VERIFIER.encode()).digest()).rstrip(b'=').decode()


class TestAppLogin(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = create_app()
        if not cls.app.config['SQLALCHEMY_DATABASE_URI'].startswith('sqlite'):
            raise unittest.SkipTest('Bu test veritabanına yazar; yalnızca SQLite ile çalışır')

    def setUp(self):
        self.enterContext(mock.patch.object(limiter, 'enabled', False))
        self.enterContext(mock.patch(
            'backend.services.geolocation_service.GeolocationService.get_location_from_ip', return_value={}))
        with self.app.app_context():
            db.create_all()
            old = User.query.filter_by(email='app@example.test').first()
            if old:
                UserSession.query.filter_by(user_id=old.id).delete()
                db.session.delete(old)
                db.session.commit()
            user = User(username='app_test', email='app@example.test', password_hash='x', is_active=True)
            db.session.add(user)
            db.session.commit()
            self.user_id = user.id
            self.site_token = generate_token(user.id)
        self.client = self.app.test_client()

    def user(self, **changes):
        with self.app.app_context():
            user = db.session.get(User, self.user_id)
            for name, value in changes.items():
                setattr(user, name, value)
            db.session.commit()
            return user.api_key

    def bearer(self, token, base=APP):
        return {**base, 'Authorization': f'Bearer {token}'}

    def approve(self, challenge=CHALLENGE):
        return self.client.post(
            '/api/auth/app/approve', headers=self.bearer(self.site_token, SITE), json={'challenge': challenge})

    def exchange(self, code, verifier=VERIFIER):
        return self.client.post('/api/auth/app/token', headers=APP, json={'code': code, 'verifier': verifier})

    def login(self):
        reply = self.exchange(self.approve().get_json()['code'])
        self.assertEqual(reply.status_code, 200, reply.get_json())
        return reply.get_json()

    def test_login_fills_the_api_key_and_it_works(self):
        data = self.login()
        self.assertTrue(data['api']['apiKey'].startswith('fikir-'))
        self.assertTrue(data['api']['baseUrl'].startswith('https://') and data['api']['baseUrl'].endswith('/api'))
        self.assertEqual(data['user']['username'], 'app_test')
        for agent in ('okhttp/5.0', 'Dalvik/2.1.0 (Linux; Android 15)', 'Mozilla/5.0 (iPhone) Mobile'):
            headers = {'User-Agent': agent, data['api']['keyHeader']: data['api']['apiKey']}
            for path in ('/api/fikir/prayer/methods', '/api/audio/quran/reciters'):
                self.assertEqual(self.client.get(path, headers=headers).status_code, 200, (agent, path))
            self.assertIn(self.client.get(path, headers={**headers, 'X-Fikir-Token': 'fikir-x'}).status_code, (401, 403))
            self.assertIn(self.client.get(path, headers={'User-Agent': agent}).status_code, (401, 403))

    def test_existing_key_is_kept(self):
        self.user(api_key='fikir-mevcut')
        self.assertEqual(self.login()['api']['apiKey'], 'fikir-mevcut')

    def test_code_works_once(self):
        code = self.approve().get_json()['code']
        self.assertEqual(self.exchange(code).status_code, 200)
        self.assertEqual(self.exchange(code).status_code, 400)

    def test_stolen_code_is_useless(self):
        code = self.approve().get_json()['code']
        self.assertEqual(self.exchange(code, 'x' * 64).status_code, 400)
        self.assertEqual(self.client.get('/api/auth/app/config', headers=self.bearer(code)).status_code, 401)
        self.assertEqual(self.exchange(code).status_code, 200)

    def test_old_code_and_other_tokens_are_rejected(self):
        with mock.patch('backend.routes.app_login.CODE_SECONDS', -1):
            code = self.approve().get_json()['code']
        self.assertEqual(self.exchange(code).status_code, 400)
        for bad in (self.site_token, 'x', None, 5):
            self.assertEqual(self.exchange(bad).status_code, 400)

    def test_approve_needs_a_signed_in_user_and_a_valid_challenge(self):
        url = '/api/auth/app/approve'
        self.assertEqual(self.client.post(url, headers=SITE, json={'challenge': CHALLENGE}).status_code, 401)
        self.assertEqual(self.client.post(url, headers=self.bearer(self.site_token), json={}).status_code, 403)
        for bad in ('kısa', CHALLENGE + 'a', None, 5):
            self.assertEqual(self.approve(bad).status_code, 400)

    def test_inactive_user_cannot_finish(self):
        code = self.approve().get_json()['code']
        self.user(is_active=False)
        self.assertEqual(self.exchange(code).status_code, 400)

    def test_renew_key_and_logout(self):
        data = self.login()
        app = self.bearer(data['token'])
        renewed = self.client.post('/api/auth/app/key', headers=app)
        self.assertEqual(renewed.status_code, 201)
        new_key = renewed.get_json()['api']['apiKey']
        self.assertNotEqual(new_key, data['api']['apiKey'])
        self.assertEqual(self.client.get('/api/auth/app/config', headers=app).get_json()['api']['apiKey'], new_key)
        self.assertEqual(self.client.post('/api/auth/app/logout', headers=app).status_code, 200)
        self.assertEqual(self.client.get('/api/auth/app/config', headers=app).status_code, 401)

    def test_site_session_cannot_use_app_addresses(self):
        self.assertEqual(
            self.client.post('/api/auth/app/key', headers=self.bearer(self.site_token)).status_code, 401)


if __name__ == '__main__':
    unittest.main()
