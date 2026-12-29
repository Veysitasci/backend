# -*- coding: utf-8 -*-
"""Giriş sırasında e-posta doğrulama. Bellekteki SQLite ile çalışır, e-posta göndermez."""
import os
import socket
import sys
import types
import unittest
from datetime import datetime, timedelta
from unittest import mock

BACKEND_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if BACKEND_DIR not in sys.path:
    sys.path.insert(0, BACKEND_DIR)
if 'backend' not in sys.modules:
    package = types.ModuleType('backend')
    package.__path__ = [BACKEND_DIR]
    sys.modules['backend'] = package

from flask import Flask
from backend.extensions import db, limiter
from backend.models.user import TemporaryCode, User
from backend.routes import auth
from backend.services import email_service

EMAIL = 'ogrenci@example.test'
NETWORK_ATTEMPTS = []


def _no_network(*args, **kwargs):
    NETWORK_ATTEMPTS.append(args)
    raise OSError('Testte ağ kapalı')


# Arka plan iş parçacıkları testten uzun yaşayabilir; bu yüzden kalıcı olarak kapatılır.
# Aksi halde .env içindeki gerçek posta ayarıyla gönderim denenir.
socket.create_connection = _no_network
socket.socket.connect = _no_network
email_service.send_email_via_smtp = lambda *args, **kwargs: True
PASSWORD = 'Yalnizca-Test-1!'


class EmailVerificationTest(unittest.TestCase):
    def setUp(self):
        self.app = Flask(__name__)
        self.app.config.update(
            TESTING=True, SECRET_KEY='yalnizca-test-anahtari-0123456789abcdef',
            SQLALCHEMY_DATABASE_URI='sqlite:///:memory:', RATELIMIT_ENABLED=False)
        db.init_app(self.app)
        limiter.init_app(self.app)
        limiter.enabled = False
        self.app.register_blueprint(auth.auth_bp, url_prefix='/api')
        self.sent = []
        patches = [
            mock.patch.object(auth, 'require_turnstile_verification', return_value=None),
            mock.patch.object(auth, 'send_verification_email',
                              side_effect=lambda email, code: self.sent.append((email, code)) or True),
        ]
        for p in patches:
            p.start()
            self.addCleanup(p.stop)
        self.ctx = self.app.app_context()
        self.ctx.push()
        self.addCleanup(self.ctx.pop)
        db.create_all()
        self.addCleanup(db.drop_all)
        self.add_user(EMAIL, 'ogrenci')
        self.client = self.app.test_client()

    def add_user(self, email, username):
        user = User(username=username, email=email, is_verified=False, is_active=True)
        user.set_password(PASSWORD)
        db.session.add(user)
        db.session.commit()

    def login(self, name=EMAIL, password=PASSWORD):
        return self.client.post('/api/auth/login', json={'email': name, 'password': password})

    def verify(self, code, email=EMAIL):
        return self.client.post('/api/auth/verify', json={'email': email, 'code': code})

    def wrong(self):
        return '111111' if self.sent[-1][1] != '111111' else '222222'

    def test_login_tells_client_where_code_went(self):
        res = self.login('ogrenci')
        self.assertEqual(res.status_code, 403)
        self.assertTrue(res.get_json()['requiresVerification'])
        self.assertEqual(res.get_json()['email'], EMAIL)
        self.assertEqual(self.sent[0][0], EMAIL)

    def test_wrong_password_sends_nothing(self):
        res = self.login(password='yanlis')
        self.assertEqual(res.status_code, 401)
        self.assertNotIn('email', res.get_json())
        self.assertEqual(self.sent, [])

    def test_code_opens_session_and_next_login_works(self):
        self.login()
        res = self.verify(self.sent[0][1])
        self.assertEqual(res.status_code, 200, res.get_json())
        self.assertTrue(res.get_json()['token'])
        self.assertEqual(TemporaryCode.query.count(), 0)
        again = self.login()
        self.assertEqual(again.status_code, 200, again.get_json())
        self.assertTrue(again.get_json()['token'])

    def test_repeated_login_keeps_first_code_valid(self):
        self.login()
        self.login()
        self.client.post('/api/auth/resend-verification', json={'email': EMAIL})
        self.assertEqual(len(self.sent), 3)
        self.assertEqual(len({code for _, code in self.sent}), 1)
        self.assertEqual(self.verify(self.sent[0][1]).status_code, 200)

    def test_code_lives_as_long_as_email_says(self):
        self.login()
        row = TemporaryCode.query.one()
        left = row.expires_at - datetime.utcnow()
        self.assertGreater(left, timedelta(hours=23, minutes=59))
        row.expires_at = datetime.utcnow() - timedelta(seconds=1)
        db.session.commit()
        res = self.verify(self.sent[0][1])
        self.assertEqual(res.status_code, 400)
        self.assertIn('süresi', res.get_json()['message'])

    def test_guessing_is_limited_and_resend_does_not_reset_it(self):
        self.login()
        first = self.sent[0][1]
        for _ in range(4):
            self.assertEqual(self.verify(self.wrong()).status_code, 400)
        self.login()
        self.assertIn('Çok fazla', self.verify(self.wrong()).get_json()['message'])
        self.assertEqual(self.verify(first).status_code, 400)
        self.assertFalse(User.query.one().is_verified)
        self.login()
        self.assertEqual(self.verify(self.sent[-1][1]).status_code, 200)

    def test_mixed_case_email(self):
        self.add_user('Karisik@Example.test', 'karisik')
        self.login('karisik')
        self.assertEqual(self.verify(self.sent[-1][1], 'karisik@example.test').status_code, 200)

    def test_codes_are_bound_to_their_account(self):
        self.add_user('baska@example.test', 'baska')
        self.login()
        self.login('baska')
        if self.sent[0][1] != self.sent[1][1]:
            self.assertEqual(self.verify(self.sent[0][1], 'baska@example.test').status_code, 400)

    def test_z_nothing_touched_the_network(self):
        self.assertEqual(NETWORK_ATTEMPTS, [])


if __name__ == '__main__':
    unittest.main()
