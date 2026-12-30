"""Telegram hesabı bağlama: bottaki koddan sitedeki onaya kadar bütün adımlar."""
import inspect
import os
import sys
import unittest
from datetime import datetime, timedelta
from unittest import mock

sys.path.append(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))

from backend.app import create_app
from backend.extensions import db
from backend.models.user import User

SITE = 'https://api.dolunaydigital.com'
AGENT = {'Origin': SITE, 'User-Agent': 'Mozilla/5.0 (Windows NT 10.0)', 'X-Bot-Secret': '123:sahte'}


class TestTelegramLinkFlow(unittest.TestCase):
    def test_link_from_bot_to_site(self):
        with mock.patch.dict(os.environ, {'TELEGRAM_BOT_TOKEN': '123:sahte'}):
            app = create_app()
            if not app.config['SQLALCHEMY_DATABASE_URI'].startswith('sqlite'):
                self.skipTest('Bu test veritabanına yazar; yalnızca SQLite ile çalışır')
            with app.app_context():
                db.create_all()
                User.query.filter_by(email='tg@example.test').delete()
                user = User(username='tg_test', email='tg@example.test', password_hash='x')
                user.telegram_otp = '654321'
                user.telegram_otp_expires_at = datetime.utcnow() + timedelta(minutes=5)
                user.api_permissions = {'telegram_link_draft': {'ip': '127.0.0.1', 'ua': AGENT['User-Agent']}}
                db.session.add(user)
                db.session.commit()
                user_id = user.id

            client = app.test_client()
            linked = client.post('/api/auth/link-telegram-bot', headers=AGENT, json={'otp': '654321', 'telegram_id': '555'})
            self.assertEqual(linked.status_code, 200, linked.get_json())
            self.assertEqual(
                linked.get_json()['verification_url'], f'{SITE}/verify-telegram-device?token=654321&tg_id=555')

            endpoint, _ = app.url_map.bind('localhost').match('/api/auth/verify-telegram-device', method='POST')
            view = inspect.unwrap(app.view_functions[endpoint]).__globals__
            sent = mock.Mock(return_value=(True, 'ok'))
            with mock.patch.dict(view, {'send_telegram_message': sent}), \
                    mock.patch('backend.services.email_service.send_email_via_smtp', return_value=True), \
                    mock.patch('backend.services.geolocation_service.GeolocationService.get_location_from_ip', return_value={}):
                done = client.post(
                    '/api/auth/verify-telegram-device', headers=AGENT, json={'token': '654321', 'tg_id': '555'})
            self.assertEqual(done.status_code, 200, done.get_json())
            self.assertIn(SITE + '/profile', str(sent.call_args))
            with app.app_context():
                self.assertEqual(db.session.get(User, user_id).telegram_id, '555')


if __name__ == '__main__':
    unittest.main()
