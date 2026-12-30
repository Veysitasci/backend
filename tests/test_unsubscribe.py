"""E-postadaki abonelikten çıkma bağlantıları anahtarsız açılır ama yalnızca imzalı kodla çalışır."""
import os
import sys
import unittest
from datetime import datetime, timedelta, timezone

import jwt

sys.path.append(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))
os.environ.setdefault('SECRET_KEY', 'yalnizca-test-icin-uzun-bir-anahtar-0000')

from backend.app import create_app
from backend.extensions import db
from backend.models.user import User
from backend.routes.newsletter import NewsletterSubscriber, generate_newsletter_token
from backend.services.email_service import generate_unsubscribe_token

MAIL = '/api/unsubscribe'
NEWSLETTER = '/api/newsletter/unsubscribe'


def forged(key, **claims):
    claims.setdefault('exp', datetime.now(timezone.utc) + timedelta(days=1))
    return jwt.encode(claims, key, algorithm='HS256')


class TestUnsubscribe(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = create_app()
        uri = cls.app.config['SQLALCHEMY_DATABASE_URI']
        if not uri.startswith('sqlite'):
            raise unittest.SkipTest('Bu test veritabanına yazar; yalnızca SQLite ile çalışır')
        cls.client = cls.app.test_client()
        with cls.app.app_context():
            db.create_all()
            User.query.filter_by(email='cikis@example.test').delete()
            NewsletterSubscriber.query.filter_by(email='cikis@example.test').delete()
            user = User(username='cikis_test', email='cikis@example.test', password_hash='x')
            user.email_notifications_enabled = True
            db.session.add_all([user, NewsletterSubscriber(email='cikis@example.test', is_active=True)])
            db.session.commit()
            cls.user_id = user.id

    def state(self):
        with self.app.app_context():
            user = db.session.get(User, self.user_id)
            subscriber = NewsletterSubscriber.query.filter_by(email='cikis@example.test').first()
            return bool(user.email_notifications_enabled), bool(subscriber.is_active)

    def test_1_bad_codes_change_nothing(self):
        real = os.environ['SECRET_KEY']
        user, email = str(self.user_id), 'cikis@example.test'
        past = datetime.now(timezone.utc) - timedelta(days=1)
        for url in (
            MAIL, MAIL + '?token=x', NEWSLETTER, NEWSLETTER + '?token=x',
            f"{MAIL}?token={forged('sahte' * 8, sub=user, type='unsubscribe')}",
            f"{MAIL}?token={forged(real, sub=user, type='auth')}",
            f"{MAIL}?token={forged(real, sub=user, type='unsubscribe', exp=past)}",
            f"{NEWSLETTER}?token={forged('sahte' * 8, email=email)}",
            f"{NEWSLETTER}?token={forged(real, email=email, exp=past)}",
        ):
            status = self.client.get(url).status_code
            self.assertGreaterEqual(status, 400, url)
            self.assertNotEqual(status, 403, url)
        self.assertEqual(self.state(), (True, True))

    def test_2_signed_codes_work_without_a_key(self):
        response = self.client.get(f'{MAIL}?token={generate_unsubscribe_token(self.user_id)}')
        self.assertEqual(response.status_code, 200)
        self.assertEqual(self.state(), (False, True))
        response = self.client.get(f"{NEWSLETTER}?token={generate_newsletter_token('cikis@example.test')}")
        self.assertEqual(response.status_code, 200)
        self.assertEqual(self.state(), (False, False))

    def test_3_neighbours_stay_closed(self):
        for path in ('/api/newsletter', '/api/newsletter/subscribe', '/api/unsubscribe/x', '/api/user/me'):
            self.assertIn(self.client.get(path).status_code, (401, 403), path)


if __name__ == '__main__':
    unittest.main()
