# -*- coding: utf-8 -*-
"""Hız sınırları. Bellekteki SQLite ile çalışır; gerçek veritabanına bağlanmaz."""
import os
import sys
import time
import types
import unittest
from unittest import mock

BACKEND_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if BACKEND_DIR not in sys.path:
    sys.path.insert(0, BACKEND_DIR)
if 'backend' not in sys.modules:
    package = types.ModuleType('backend')
    package.__path__ = [BACKEND_DIR]
    sys.modules['backend'] = package

from flask import Blueprint, Flask
from backend.extensions import auth_limit, client_ip, limiter
from backend.utils.app_token import generate_expected_signature

MASTER = 'yalnizca-test-ana-anahtari-0123456789'


def app_token():
    stamp = str(int(time.time() * 1000))
    return f"cihaz:{stamp}:{generate_expected_signature('cihaz', stamp)}"


def view(name):
    """Sınırlayıcı fonksiyonları adıyla ayırır; her birinin adı farklı olmalı."""
    def f():
        return 'ok'
    f.__name__ = f.__qualname__ = name
    return f


def build_app():
    app = Flask(__name__)
    app.config['TESTING'] = True
    bp = Blueprint('deneme', __name__)
    bp.add_url_rule('/api/login', 'login', auth_limit(view('login')), methods=['POST'])
    bp.add_url_rule('/api/yaz', 'yaz', limiter.limit('3 per minute')(view('yaz')), methods=['POST'])
    bp.add_url_rule('/api/oku', 'oku', limiter.limit('3 per minute')(view('oku')))
    bp.add_url_rule('/api/genel', 'genel', view('genel'), methods=['GET', 'POST'])
    bp.add_url_rule('/assets/a.js', 'dosya', view('dosya'))
    fikir = Blueprint('fikir_api', __name__)
    fikir.add_url_rule('/api/fikir/x', 'x', limiter.limit('3 per minute')(view('x')), methods=['GET', 'POST'])
    app.register_blueprint(bp)
    app.register_blueprint(fikir)
    limiter.init_app(app)
    return app


class RateLimitTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = build_app()

    def setUp(self):
        limiter.reset()
        env = mock.patch.dict(os.environ, {'RENDER': 'true', 'MASTER_API_TOKEN': MASTER})
        env.start()
        self.addCleanup(env.stop)
        self.client = self.app.test_client()

    def hit(self, path, method='GET', ip='203.0.113.1', body=None, **headers):
        headers = {k.replace('_', '-'): v for k, v in headers.items()}
        return self.client.open(path, method=method, json=body, headers={'CF-Connecting-IP': ip, **headers}).status_code

    def allowed(self, times, *args, **kwargs):
        return sum(self.hit(*args, **kwargs) == 200 for _ in range(times))

    def login(self, email='a@ornek.test', **kwargs):
        return self.hit('/api/login', 'POST', body={'email': email, 'password': 'x'}, **kwargs)

    def test_app_token_does_not_lift_login_limit(self):
        for token in ('uydurma', app_token()):
            limiter.reset()
            codes = [self.login(X_App_Token=token) for _ in range(7)]
            self.assertEqual(codes, [200] * 5 + [429] * 2, token)

    def test_same_account_is_counted_despite_letter_case(self):
        self.assertEqual([self.login(e) for e in ('A@ornek.test', ' a@ORNEK.test ') * 3][-1], 429)

    def test_people_sharing_a_network_do_not_block_each_other(self):
        self.assertEqual({self.login(f'kisi{i}@ornek.test') for i in range(25)}, {200})

    def test_trying_many_accounts_from_one_network_is_stopped(self):
        codes = [self.login(f'kisi{i}@ornek.test') for i in range(35)]
        self.assertEqual((codes.count(200), codes[-1]), (30, 429))

    def test_other_network_is_not_affected(self):
        for _ in range(6):
            self.login()
        self.assertEqual(self.login(ip='203.0.113.2'), 200)

    def test_broken_login_body_is_limited_too(self):
        codes = [self.hit('/api/login', 'POST', body=[1]) for _ in range(6)]
        self.assertEqual(codes[-1], 429)

    def test_app_reads_are_free_but_writes_count(self):
        token = app_token()
        self.assertEqual(self.allowed(10, '/api/oku', X_App_Token=token), 10)
        self.assertEqual(self.allowed(10, '/api/yaz', 'POST', X_App_Token=token), 3)
        self.assertEqual(self.allowed(10, '/api/oku', X_App_Token='uydurma'), 3)

    def test_default_limit(self):
        token = app_token()
        self.assertEqual(self.allowed(40, '/api/genel', 'POST', X_App_Token=token), 40)
        self.assertLessEqual(self.allowed(120, '/api/genel'), 100)
        self.assertEqual(self.allowed(120, '/assets/a.js'), 120)

    def test_quran_api(self):
        self.assertEqual(self.allowed(6, '/api/fikir/x', 'POST', X_App_Token=app_token()), 6)
        # Geliştirici anahtarı, yanına uygulama jetonu eklenerek sınırsız yapılamaz
        self.assertEqual(self.allowed(6, '/api/fikir/x', X_App_Token=app_token(), X_Fikir_Token='gelistirici'), 3)
        self.assertEqual(self.allowed(6, '/api/fikir/x', X_Fikir_Token=MASTER), 6)

    def test_client_ip(self):
        def ip(**headers):
            headers = {k.replace('_', '-'): v for k, v in headers.items()}
            with self.app.test_request_context('/', headers=headers, environ_base={'REMOTE_ADDR': '10.0.0.9'}):
                return client_ip()
        self.assertEqual(ip(CF_Connecting_IP='198.51.100.7', X_Forwarded_For='1.2.3.4'), '198.51.100.7')
        self.assertEqual(ip(X_Forwarded_For='1.2.3.4'), '10.0.0.9')
        self.assertEqual(ip(CF_Connecting_IP='bozuk'), '10.0.0.9')
        self.assertEqual(ip(CF_Connecting_IP='2001:db8:1:2:aaaa::1'), ip(CF_Connecting_IP='2001:db8:1:2:bbbb::9'))
        with mock.patch.dict(os.environ):
            del os.environ['RENDER']      # Cloudflare arkasında değilken başlığa güvenilmez
            self.assertEqual(ip(CF_Connecting_IP='198.51.100.7'), '10.0.0.9')


if __name__ == '__main__':
    unittest.main()
