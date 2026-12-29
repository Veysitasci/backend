# -*- coding: utf-8 -*-
"""Hız iyileştirmeleri: istatistik, hadis ve oturum kaydı. Bellekteki SQLite ile çalışır."""
import json
import os
import sys
import tempfile
import types
import unittest
from datetime import datetime, timedelta

BACKEND_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if BACKEND_DIR not in sys.path:
    sys.path.insert(0, BACKEND_DIR)
if 'backend' not in sys.modules:
    package = types.ModuleType('backend')
    package.__path__ = [BACKEND_DIR]
    sys.modules['backend'] = package

import jwt
from flask import Flask, jsonify
from sqlalchemy import event
from backend.extensions import cache, db
from backend.models.user import ApiRequestLog, User, UserSession
from backend.routes import hadith
from backend.routes.fikir_api import get_global_statistics
from backend.utils.decorators import token_required

SECRET = 'yalnizca-test-icin-kullanilan-uzun-anahtar'


class SpeedTest(unittest.TestCase):
    def setUp(self):
        self.folder = tempfile.TemporaryDirectory()
        self.addCleanup(self.folder.cleanup)
        app = Flask(__name__)
        app.config.update(SECRET_KEY=SECRET, SQLALCHEMY_DATABASE_URI='sqlite:///:memory:', TESTING=True,
                          UPLOAD_FOLDER=self.folder.name)
        db.init_app(app)
        app.register_blueprint(hadith.hadith_bp)
        app.add_url_rule('/istatistik', view_func=get_global_statistics)
        app.add_url_rule('/ben', 'ben', token_required(lambda user: jsonify(id=user.id)))
        self.context = app.app_context()
        self.context.push()
        db.create_all()
        self.queries = []
        event.listen(db.engine, 'before_cursor_execute', lambda c, cur, sql, *rest: self.queries.append(sql))
        self.client = app.test_client()
        cache.clear()
        hadith._json_cache.clear()
        hadith._collections_cache.clear()

    def tearDown(self):
        db.session.remove()
        self.context.pop()

    def log(self, status=200, ms=10, **ago):
        db.session.add(ApiRequestLog(endpoint='/api/x', method='GET', status_code=status, response_time_ms=ms,
                                     created_at=datetime.now() - timedelta(**ago)))
        db.session.commit()

    def usage(self):
        return self.client.get('/istatistik').get_json()['apiUsage']

    def test_statistics_values(self):
        self.log()
        self.log(status=500, ms=30)
        self.log(ms=0, days=3)
        self.log(days=40)
        usage = self.usage()
        self.assertEqual((usage['totalRequests'], usage['successRate'], usage['avgLatency']), (4, 75.0, 16.7))
        traffic = usage['trafficData']
        self.assertEqual(len(traffic), 14)
        self.assertEqual(traffic[-1], {'date': datetime.now().strftime('%Y-%m-%d'), 'requests': 2})
        self.assertEqual([t['requests'] for t in traffic[:-1]], [0] * 10 + [1, 0, 0])
        self.assertEqual(len(usage['recentRequests']), 4)

    def test_statistics_without_data(self):
        usage = self.usage()
        self.assertEqual((usage['totalRequests'], usage['successRate'], usage['avgLatency']), (0, 100, 0))

    def test_statistics_uses_few_queries_and_is_cached(self):
        self.log()
        self.queries.clear()
        first = self.usage()
        self.assertLessEqual(len(self.queries), 3)
        self.queries.clear()
        self.assertEqual(self.usage(), first)
        self.assertEqual(self.queries, [])

    def test_failed_statistics_are_not_cached(self):
        ApiRequestLog.__table__.drop(db.engine)
        self.assertFalse(self.client.get('/istatistik').get_json()['success'])
        db.create_all()
        self.assertTrue(self.client.get('/istatistik').get_json()['success'])

    def write_hadiths(self, **collections):
        os.makedirs(os.path.join(self.folder.name, 'hadith_data', 'tr'), exist_ok=True)
        for name, count in collections.items():
            data = {'metadata': {'sections': {'1': 'Bir'}},
                    'hadiths': [{'hadithnumber': f'{name}-{i}', 'text': f'{name}-{i}', 'reference': {'book': i % 2, 'hadith': i}} for i in range(count)]}
            with open(os.path.join(self.folder.name, 'hadith_data', 'tr', name + '.json'), 'w', encoding='utf8') as f:
                json.dump(data, f)

    def test_collections_are_read_once(self):
        self.write_hadiths(bukhari=5, muslim=3)
        first = self.client.get('/api/hadith/collections/tr').get_json()
        self.assertEqual({c['id']: c['totalHadiths'] for c in first['collections']}, {'bukhari': 5, 'muslim': 3})
        hadith._json_cache.clear()
        self.assertEqual(self.client.get('/api/hadith/collections/tr').get_json(), first)
        self.assertEqual(hadith._json_cache, {})
        self.assertEqual(self.client.get('/api/hadith/collections/yok').status_code, 404)

    def test_random_covers_every_hadith(self):
        self.write_hadiths(bukhari=3, muslim=2)
        body = self.client.get('/api/hadith/random?lang=tr&count=10').get_json()
        self.assertEqual(body['count'], 5)
        self.assertEqual(sorted(h['collectionId'] for h in body['hadiths']), ['bukhari'] * 3 + ['muslim'] * 2)
        self.assertEqual(len({json.dumps(h, sort_keys=True) for h in body['hadiths']}), 5)
        section = self.client.get('/api/hadith/random?lang=tr&count=10&section=1').get_json()
        self.assertEqual(section['count'], 2)
        self.assertEqual(self.client.get('/api/hadith/random?lang=tr&section=99').status_code, 404)

    def test_session_is_touched_only_when_stale(self):
        values = {c.name: c.name for c in User.__table__.columns
                  if not c.nullable and not c.primary_key and c.default is None and c.type.python_type is str}
        db.session.execute(User.__table__.insert().values(id=1, **values))
        required = {c.name: c.name for c in UserSession.__table__.columns
                    if not c.nullable and not c.primary_key and c.default is None and c.type.python_type is str}
        db.session.execute(UserSession.__table__.insert().values(id=1, **{**required, 'user_id': 1, 'is_active': True}))
        db.session.commit()
        token = jwt.encode({'sub': '1', 'type': 'auth', 'sid': 1}, SECRET, algorithm='HS256')

        def visit(last):
            db.session.execute(UserSession.__table__.update().values(last_active_at=last))
            db.session.commit()
            db.session.remove()
            self.queries.clear()
            self.assertEqual(self.client.get('/ben', headers={'Authorization': f'Bearer {token}'}).status_code, 200)
            wrote = any(q.startswith('UPDATE') for q in self.queries)
            db.session.remove()
            return wrote, db.session.get(UserSession, 1).last_active_at

        recent = datetime.utcnow() - timedelta(seconds=30)
        self.assertEqual(visit(recent), (False, recent))
        for stale in (None, datetime.utcnow() - timedelta(minutes=10), datetime.utcnow() + timedelta(days=1)):
            wrote, last = visit(stale)
            self.assertTrue(wrote, stale)
            self.assertLess(abs(datetime.utcnow() - last), timedelta(seconds=10))


if __name__ == '__main__':
    unittest.main()
