# -*- coding: utf-8 -*-
"""Kaza namazı uç noktaları. Bellekteki SQLite ile çalışır; gerçek veritabanına bağlanmaz."""
import os
import sys
import types
import unittest
from datetime import date, timedelta

BACKEND_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if BACKEND_DIR not in sys.path:
    sys.path.insert(0, BACKEND_DIR)
if 'backend' not in sys.modules:
    package = types.ModuleType('backend')
    package.__path__ = [BACKEND_DIR]
    sys.modules['backend'] = package

import jwt
from flask import Flask
from backend.extensions import db
from backend.models.user import User, UserQada, UserQadaDaily
from backend.routes.qada import qada_bp

SECRET = 'yalnizca-test-icin-kullanilan-uzun-anahtar'
BASE = '/api/user/qada'
CONFIG = {'baluhAge': {'year': 2010, 'month': 5}, 'intervals': [{'from': 2010, 'to': 2012}], 'selectedMode': 'easy',
          'qadaData': {'totalMissedDays': 10, 'totalRakatsNeeded': 200},
          'completion': {'dailyCapacity': 20, 'estimatedEndDate': '2027-01-10'}}


class QadaTest(unittest.TestCase):
    def setUp(self):
        app = Flask(__name__)
        app.config.update(SECRET_KEY=SECRET, SQLALCHEMY_DATABASE_URI='sqlite:///:memory:', TESTING=True)
        db.init_app(app)
        app.register_blueprint(qada_bp)
        self.context = app.app_context()
        self.context.push()
        for model in (User, UserQada, UserQadaDaily):
            model.__table__.create(db.engine)
        for uid in (1, 2):
            values = {c.name: f'{c.name}{uid}' for c in User.__table__.columns
                      if not c.nullable and not c.primary_key and c.default is None and c.type.python_type is str}
            db.session.execute(User.__table__.insert().values(id=uid, **values))
        db.session.commit()
        self.client = app.test_client()

    def tearDown(self):
        db.session.remove()
        self.context.pop()

    def call(self, method, path, body=None, uid=1):
        token = jwt.encode({'sub': str(uid), 'type': 'auth'}, SECRET, algorithm='HS256')
        r = self.client.open(BASE + path, method=method, json=body, headers={'Authorization': f'Bearer {token}'})
        return r.status_code, r.get_json()

    def save_day(self, day, uid=1, **counts):
        return self.call('POST', f'/daily/{day}', {'daily_data': counts}, uid)

    def test_every_endpoint_requires_login(self):
        for method, path in (('POST', '/config'), ('GET', '/config'), ('PUT', '/config'), ('DELETE', '/config'),
                             ('POST', '/daily/2026-01-01'), ('GET', '/daily/2026-01-01'), ('GET', '/monthly/2026/1'),
                             ('GET', '/stats'), ('GET', '/calendar/2026/1')):
            self.assertEqual(self.client.open(BASE + path, method=method).status_code, 401, (method, path))

    def test_config_save_read_update_delete(self):
        self.assertEqual(self.call('GET', '/config')[0], 404)
        self.assertEqual(self.call('POST', '/config', CONFIG)[0], 200)
        status, body = self.call('GET', '/config')
        self.assertEqual(status, 200)
        self.assertEqual({k: body[k] for k in CONFIG}, CONFIG)

        self.assertEqual(self.call('PUT', '/config', {'selectedMode': 'hard'})[0], 200)
        self.assertEqual(self.call('PUT', '/config', {'selectedMode': 'yok'})[0], 400)
        self.assertEqual(self.call('GET', '/config')[1]['selectedMode'], 'hard')

        self.save_day('2026-01-05', fajr=1)
        status, body = self.call('DELETE', '/config')
        self.assertEqual((status, body['deletedConfig'], body['deletedDailyRecords']), (200, 1, 1))
        self.assertEqual(self.call('GET', '/config')[0], 404)

    def test_mobile_payload_is_saved_and_counted(self):
        """Uygulamanın gönderdiği biçimin aynısı (core/kazaPrayerService.ts)"""
        counts = {'fajr': 2, 'dhuhr': 1, 'asr': 0, 'maghrib': 1, 'isha': 0, 'witr': 1}
        status, body = self.call('POST', '/daily/2026-01-05', {'daily_data': counts, 'farz_data': {'fajr': True}})
        self.assertEqual((status, body['totalRakatsToday']), (200, 2 * 2 + 4 + 3 + 3))
        self.assertEqual(self.call('GET', '/daily/2026-01-05')[1]['daily_data'], counts)

    def test_saving_a_day_again_replaces_it(self):
        self.save_day('2026-01-05', fajr=1)
        self.save_day('2026-01-05', fajr=3)
        self.assertEqual(self.call('GET', '/daily/2026-01-05')[1]['totalRakatsToday'], 6)
        self.assertEqual(self.call('GET', '/monthly/2026/1')[1]['daysCount'], 1)

    def test_rakat_format_and_extras_still_work(self):
        body = {'daily_data': {'fajr': {'completedRakats': 2}, 'asr': {'completedRakats': None}}, 'extra_rakats': {'x': 4}}
        self.assertEqual(self.call('POST', '/daily/2026-01-05', body)[1]['totalRakatsToday'], 6)

    def test_dates_and_bad_bodies(self):
        # Türkiye gece yarısını geçmiş, UTC sunucu henüz geçmemiş olabilir
        self.assertEqual(self.save_day(date.today() + timedelta(days=1), fajr=1)[0], 200)
        self.assertEqual(self.save_day(date.today() + timedelta(days=2), fajr=1)[0], 400)
        self.assertEqual(self.save_day('5-ocak', fajr=1)[0], 400)
        self.assertEqual(self.call('GET', '/daily/5-ocak')[0], 400)
        self.assertEqual(self.call('POST', '/daily/2026-01-05', {'daily_data': [1]})[0], 400)
        self.assertEqual(self.call('GET', '/daily/2026-01-06')[1]['totalRakatsToday'], 0)

    def test_month_and_calendar(self):
        for day in ('2025-12-31', '2026-01-01', '2026-01-31', '2026-02-01'):
            self.save_day(day, dhuhr=1)
        status, month = self.call('GET', '/monthly/2026/1')
        self.assertEqual((status, month['daysCount'], month['totalRakats']), (200, 2, 8))
        self.assertEqual(self.call('GET', '/monthly/2025/12')[1]['daysCount'], 1)
        status, body = self.call('GET', '/calendar/2026/1')
        self.assertEqual((status, len(body['calendar'])), (200, 31))
        self.assertEqual([d['day'] for d in body['calendar'] if d['hasData']], [1, 31])
        self.assertEqual(len(self.call('GET', '/calendar/2025/12')[1]['calendar']), 31)
        self.assertEqual(self.call('GET', '/monthly/2026/13')[0], 400)
        self.assertEqual(self.call('GET', '/calendar/2026/13')[0], 400)

    def test_stats(self):
        self.assertEqual(self.call('GET', '/stats')[0], 404)
        self.call('POST', '/config', CONFIG)
        self.save_day(date.today(), dhuhr=1)
        self.save_day(date.today() - timedelta(days=200), dhuhr=4)
        status, body = self.call('GET', '/stats?days=30')
        self.assertEqual(status, 200)
        self.assertEqual((body['stats']['totalCompletedInPeriod'], body['stats']['progressPercentage']), (4, 10.0))
        self.assertEqual(self.call('GET', '/stats?days=0')[0], 400)

    def test_accounts_are_separate(self):
        self.call('POST', '/config', CONFIG)
        self.save_day('2026-01-05', fajr=1)
        self.assertEqual(self.call('GET', '/config', uid=2)[0], 404)
        self.assertEqual(self.call('GET', '/daily/2026-01-05', uid=2)[1]['totalRakatsToday'], 0)
        self.call('DELETE', '/config', uid=2)
        self.assertEqual(self.call('GET', '/daily/2026-01-05')[1]['totalRakatsToday'], 2)


if __name__ == '__main__':
    unittest.main()
