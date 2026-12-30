"""API listesi gerçek erişim kurallarıyla uyuşuyor mu, eski sayfa adresleri siteye gidiyor mu?"""
import inspect
import os
import re
import sys
import unittest
from unittest import mock

sys.path.append(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))

from backend.app import create_app
from backend.services.api_catalog import ENDPOINTS, OPEN

SITE = 'https://api.dolunaydigital.com'
SAMPLES = {'lang': 'tr', 'edition': 'diyanet', 'collection': 'bukhari', 'filename': '1.mp3'}


def sample(path):
    return re.sub(r'{(\w+)}', lambda m: SAMPLES.get(m[1], '1'), path)


class TestApiCatalog(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = create_app()
        cls.client = cls.app.test_client()

    def test_listed_endpoints_exist(self):
        urls = self.app.url_map.bind('localhost')
        for _, _, method, path, _ in ENDPOINTS:
            endpoint, _ = urls.match(sample(path), method=method)
            self.assertNotEqual(endpoint, 'serve_portal_assets', path)

    def test_listed_access_matches_the_guard(self):
        for access, _, method, path, _ in ENDPOINTS:
            status = self.client.open(sample(path), method=method).status_code
            if access == OPEN:
                self.assertLess(status, 400, path)
            else:
                self.assertIn(status, (401, 403), path)

    def test_browser_gets_page_and_programs_get_json(self):
        page = self.client.get('/api', headers={'Accept': 'text/html,application/xhtml+xml,*/*;q=0.8'})
        self.assertEqual(page.mimetype, 'text/html')
        self.assertIn('API anahtarı ister', page.get_data(as_text=True))
        for headers in ({}, {'Accept': '*/*'}, {'Accept': 'application/json'}):
            data = self.client.get('/api', headers=headers).get_json()
            self.assertEqual(data['status'], 'success')
            self.assertEqual(set(data['endpoints']), {'open', 'api_key', 'login'})

    def test_old_pages_go_to_the_site(self):
        for path, target in (
            ('/', '/'),
            ('/login', '/login'),
            ('/reset-password?token=a.b-c_d', '/reset-password?token=a.b-c_d'),
            ('/profile', '/profile'),
            ('/server-dashboard', '/status'),
            ('/fikir/doc', '/doc'),
        ):
            response = self.client.get(path)
            self.assertEqual((response.status_code, response.location), (302, SITE + target), path)
            self.assertEqual(response.headers['Cache-Control'], 'no-store', path)

    def test_reset_mail_opens_the_site(self):
        # app.py modülü "routes" veya "backend.routes" adıyla yükleyebilir: kullanılanı yamala
        endpoint, _ = self.app.url_map.bind('localhost').match('/api/auth/forgot-password', method='POST')
        auth = inspect.unwrap(self.app.view_functions[endpoint]).__globals__
        auth = auth.get('auth_module').__dict__ if 'auth_module' in auth else auth
        mail = inspect.unwrap(auth['send_password_reset_email']).__globals__
        user, send = mock.Mock(), mock.Mock(return_value=True)
        with mock.patch.dict(auth, {
            'User': user,
            'require_turnstile_verification': lambda *_: None,
            'generate_token': lambda *_, **__: 'anahtar',
        }), mock.patch.dict(mail, {'send_email_via_smtp': send}):
            user.query.filter_by.return_value.first.return_value = mock.Mock(id=1, email='a@b.test')
            for client in ('FIKIR-Quran-API', 'FIKIR-Mobile-App'):
                response = self.client.post(
                    '/api/auth/forgot-password', json={'email': 'a@b.test'},
                    headers={'Origin': SITE, 'X-App-Client': client})
                self.assertEqual(response.status_code, 200, client)
                html = send.call_args[0][2]
                self.assertIn(SITE + '/reset-password?token=anahtar', html, client)
                self.assertNotIn('onrender.com', html, client)

    def test_redirect_cannot_leave_the_site(self):
        for path in ('//kotu.test/x', '/%2F%2Fkotu.test', '/@kotu.test', '/https://kotu.test'):
            location = self.client.get(path).location
            if location:
                self.assertTrue(location.startswith((SITE + '/', 'http://localhost/')), (path, location))

    def test_mobile_app_pages_stay_here(self):
        for path in ('/privacy', '/delete-account', '/mobile-app/privacy-policy', '/app/'):
            self.assertEqual(self.client.get(path).status_code, 200, path)

    def test_unknown_api_path_is_not_redirected(self):
        self.assertIn(self.client.get('/api/yok-boyle-bir-yer').status_code, (403, 404))


if __name__ == '__main__':
    unittest.main()
