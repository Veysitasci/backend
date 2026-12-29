# -*- coding: utf-8 -*-
"""Tespih, sıralama ve dosya uç noktaları. Bellekteki SQLite ile çalışır; gerçek veritabanına bağlanmaz."""
import hashlib
import json
import os
import sys
import tempfile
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

import jwt
from flask import Flask
from backend.extensions import db
from backend.models.leaderboard import LeaderboardEntry
from backend.models.user import User
from backend.routes import files
from backend.routes.files import files_bp
from backend.routes.leaderboard import leaderboard_bp
from backend.routes.tasbih import tasbih_bp

SECRET = 'yalnizca-test-icin-kullanilan-uzun-anahtar'


class ApiTest(unittest.TestCase):
    def setUp(self):
        app = Flask(__name__)
        app.config.update(SECRET_KEY=SECRET, SQLALCHEMY_DATABASE_URI='sqlite:///:memory:', TESTING=True)
        db.init_app(app)
        for blueprint in (tasbih_bp, leaderboard_bp, files_bp):
            app.register_blueprint(blueprint)
        self.context = app.app_context()
        self.context.push()
        db.create_all()
        for uid in (1, 2):
            values = {c.name: f'{c.name}{uid}' for c in User.__table__.columns
                      if not c.nullable and not c.primary_key and c.default is None and c.type.python_type is str}
            db.session.execute(User.__table__.insert().values(id=uid, **values))
        db.session.commit()
        self.client = app.test_client()

    def tearDown(self):
        db.session.remove()
        self.context.pop()

    def open(self, method, path, body=None, uid=1):
        token = jwt.encode({'sub': str(uid), 'type': 'auth'}, SECRET, algorithm='HS256')
        return self.client.open('/api' + path, method=method, json=body, headers={'Authorization': f'Bearer {token}'})

    def call(self, *args, **kwargs):
        r = self.open(*args, **kwargs)
        return r.status_code, r.get_json()

    def entry(self, uid=1):
        db.session.rollback()          # yalnızca gerçekten kaydedilmiş olanı gör
        return LeaderboardEntry.query.filter_by(user_id=uid).first()

    def test_all_require_login(self):
        for method, path in (('POST', '/user/tasbih/update'), ('POST', '/user/tasbih/session/end'), ('GET', '/user/tasbih/stats'),
                             ('POST', '/leaderboard/update'), ('GET', '/files/quran-data'), ('GET', '/files/universities-data'),
                             ('GET', '/files/quran-loader'), ('GET', '/files/checksum/ayetler.json')):
            self.assertEqual(self.client.open('/api' + path, method=method).status_code, 401, path)


class TasbihTest(ApiTest):
    def count(self, n, uid=1, **extra):
        return self.call('POST', '/user/tasbih/update', {'tasbihType': 'subhanallah', 'tasbihName': 'Sübhanallah', 'count': n, **extra}, uid=uid)

    def test_count_total_and_points_are_saved(self):
        self.assertEqual(self.count(33)[0], 200)
        status, body = self.count(100)
        self.assertEqual((status, body['tasbih']['count'], body['tasbih']['totalCount']), (200, 100, 100))
        self.assertEqual((self.entry().tasbihs_completed, self.entry().tasbih_points), (100, 15))
        # Sayaç sıfırlanınca toplam düşmez
        self.count(0)
        self.assertEqual(self.count(20)[1]['tasbih']['totalCount'], 120)

    def test_points_do_not_change_when_ranking_recalculates(self):
        self.count(100)
        before = self.entry().tasbih_points
        self.assertEqual(self.call('POST', '/leaderboard/update')[0], 200)
        self.assertEqual(self.entry().tasbih_points, before)

    def test_invalid_counts(self):
        for bad in (-1, '33', None, True):
            self.assertEqual(self.count(bad)[0], 400, bad)
        self.assertEqual(self.call('POST', '/user/tasbih/update', {'count': 3})[0], 400)
        self.assertEqual(self.call('POST', '/user/tasbih/update', [1])[0], 400)

    def test_session_and_stats(self):
        self.count(33, mode='realistic')
        status, stats = self.call('GET', '/user/tasbih/stats')
        self.assertEqual((status, stats['totalCount'], stats['totalSessions']), (200, 33, 1))
        sid = stats['recentSessions'][0]['id']
        end = {'sessionId': str(sid), 'finalCount': 40, 'durationSeconds': 90}
        self.assertEqual(self.call('POST', '/user/tasbih/session/end', end, uid=2)[0], 404)
        status, body = self.call('POST', '/user/tasbih/session/end', end)
        self.assertEqual((status, body['session']['count'], body['session']['durationSeconds']), (200, 40, 90))
        self.assertIsNotNone(body['session']['endedAt'])
        self.assertEqual(self.call('POST', '/user/tasbih/session/end', {'sessionId': 'yok'})[0], 404)
        self.assertEqual(self.call('POST', '/user/tasbih/session/end', {})[0], 400)
        self.assertEqual(self.call('GET', '/user/tasbih/stats', uid=2)[1]['totalSessions'], 0)


class LeaderboardTest(ApiTest):
    def test_update_ranks_users(self):
        body = {'tasbihType': 'a', 'tasbihName': 'A', 'count': 1000}
        self.call('POST', '/user/tasbih/update', body, uid=2)
        self.assertEqual(self.call('POST', '/leaderboard/update')[0], 200)
        status, body = self.call('POST', '/leaderboard/update', uid=2)
        self.assertEqual(status, 200)
        self.assertIn('levelUp', body)
        self.assertEqual((self.entry(2).rank, self.entry(1).rank, self.entry(2).total_points), (1, 2, 150))


class FilesTest(ApiTest):
    def test_download_and_checksum(self):
        content = json.dumps({'sure': 'Fâtiha'}).encode()
        digest = hashlib.sha256(content).hexdigest()
        with tempfile.TemporaryDirectory() as folder:
            path = os.path.join(folder, 'veri.json')
            with open(path, 'wb') as f:
                f.write(content)
            for constant, url, name in (('QURAN_DATA_FILE', 'quran-data', 'ayetler.json'),
                                        ('UNIVERSITIES_DATA_FILE', 'universities-data', 'universities-data.json'),
                                        ('QURAN_LOADER_FILE', 'quran-loader', 'quran-loader.json')):
                with mock.patch.object(files, constant, path):
                    r = self.open('GET', '/files/' + url)
                    self.assertEqual((r.status_code, r.data, r.headers['X-File-Hash']), (200, content, digest))
                    r.close()
                    status, body = self.call('GET', '/files/checksum/' + name)
                    self.assertEqual((status, body['hash'], body['size']), (200, digest, len(content)))

    def test_missing_file_is_404_and_unknown_name_rejected(self):
        with mock.patch.object(files, 'QURAN_DATA_FILE', os.path.join(BACKEND_DIR, 'olmayan.json')):
            self.assertEqual(self.call('GET', '/files/quran-data')[0], 404)
            self.assertEqual(self.call('GET', '/files/checksum/ayetler.json')[0], 404)
        self.assertEqual(self.call('GET', '/files/checksum/config.py')[0], 400)


if __name__ == '__main__':
    unittest.main()
