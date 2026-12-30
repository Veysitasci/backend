"""Telegram botu backend'e kabul edilen kimlikle bağlanıyor mu, düğmeleri doğru siteye gidiyor mu?"""
import importlib
import os
import sys
import unittest
from unittest import mock

BACKEND_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
for path in (BACKEND_DIR, os.path.join(BACKEND_DIR, 'scripts')):
    if path not in sys.path:
        sys.path.insert(0, path)

from utils import app_token

SITE = 'https://api.dolunaydigital.com'
ENV = {
    'TELEGRAM_BOT_TOKEN': '123:sahte',
    'TELEGRAM_BOT_INTERNAL_SECRET': '',
    'MASTER_API_TOKEN': '',
    'APP_SECRET_KEY': 'yalnizca-test',
    'BACKEND_INTERNAL_URL': '',
    'RENDER_EXTERNAL_URL': 'https://backend.example.test',
    'PORTAL_URL': '',
    'PORT': '7860',
}


class TestTelegramBotLinks(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        # Bot Windows'ta ekran çıktısını değiştirir; testte buna gerek yok
        with mock.patch.dict(os.environ, ENV), mock.patch.object(sys, 'platform', 'linux'):
            sys.modules.pop('quran_telegram_bot', None)
            cls.bot = importlib.import_module('quran_telegram_bot')

    def test_bot_uses_the_same_port_as_the_server(self):
        self.assertEqual(self.bot.API_BASE_URL, 'http://127.0.0.1:7860')

    def test_backend_accepts_the_bot_signature(self):
        with mock.patch.object(app_token, 'APP_SECRET_KEY', ENV['APP_SECRET_KEY']):
            result = app_token.validate_app_token(self.bot.generate_app_token())
        self.assertTrue(result['valid'], result['error'])

    def test_bot_token_is_the_fallback_secret(self):
        self.assertEqual(self.bot.BOT_INTERNAL_SECRET, ENV['TELEGRAM_BOT_TOKEN'])

    def test_data_requests_never_go_to_the_website(self):
        tried = []

        def fail(request, timeout=None):
            tried.append(request.full_url)
            raise OSError('kapalı')

        with mock.patch.object(self.bot.urllib.request, 'urlopen', fail):
            self.bot.backend_api('/api/x', 'GET')
        self.assertEqual(tried, ['http://127.0.0.1:7860/api/x', 'https://backend.example.test/api/x'])

    def test_ayah_command_shows_the_text(self):
        def answer(endpoint, method='POST', data=None):
            text = 'Arapça metin' if '/v2/ar/' in endpoint else 'Türkçe metin'
            return {'success': True, 'data': {'ayah': {'text': text}}}

        with mock.patch.object(self.bot, 'backend_api', answer), \
                mock.patch.object(self.bot, 'get_user_lang', return_value='tr'), \
                mock.patch.object(self.bot, 'send_msg') as send:
            self.bot.handle_ayet(1, '/ayet 1 1')
        self.assertIn('Arapça metin', send.call_args[0][1])
        self.assertIn('Türkçe metin', send.call_args[0][1])

    def test_search_cites_the_right_verse(self):
        found = {'success': True, 'data': [
            {'surah_number': 2, 'numberInSurah': 105, 'text': 'rahmetini'},
            {'text': 'yeri bilinmeyen'},
        ]}
        with mock.patch.object(self.bot, 'backend_api', return_value=found), \
                mock.patch.object(self.bot, 'get_user_lang', return_value='tr'), \
                mock.patch.object(self.bot, 'send_msg') as send:
            self.bot.handle_search(1, '/ara rahmet')
        message = send.call_args[0][1]
        self.assertIn('Bakara, 2:105', message)
        self.assertNotIn('1:1', message)
        self.assertNotIn('yeri bilinmeyen', message)

    def test_buttons_open_the_site(self):
        self.assertEqual(self.bot.PORTAL_URL, SITE)
        for name in ('scripts/quran_telegram_bot.py', 'services/telegram_notifier.py'):
            with open(os.path.join(BACKEND_DIR, name), encoding='utf-8') as source:
                self.assertNotIn('fikirogrencitoplulugu.org.tr', source.read(), name)


if __name__ == '__main__':
    unittest.main()
