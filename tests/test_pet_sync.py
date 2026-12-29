# -*- coding: utf-8 -*-
"""Yoldaş eşitleme uç noktası. Bellekteki SQLite ile çalışır; gerçek veritabanına bağlanmaz."""
import copy
import os
import sys
import types
import unittest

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
from backend.models.pet import UserPet
from backend.models.user import User
from backend.routes.pet import pet_bp

SECRET = 'yalnizca-test-icin-kullanilan-uzun-anahtar'


def animal(name):
    return {'id': name, 'name': name, 'paletteId': 'x', 'needs': {'hunger': 80, 'thirst': 80, 'affection': 80},
            'needsUpdatedAt': 1700000000000, 'unlockedMoves': [], 'unlockedItems': [], 'equippedItems': []}


PET = {'activeAnimal': 'cat', 'animals': {'cat': animal('cat'), 'bird': animal('bird')},
       'hasene': {'total': 10, 'rewardedKeysToday': []}, 'lastOpenedAt': 1700000000000}


class PetSyncTest(unittest.TestCase):
    def setUp(self):
        app = Flask(__name__)
        app.config.update(SECRET_KEY=SECRET, SQLALCHEMY_DATABASE_URI='sqlite:///:memory:', TESTING=True)
        db.init_app(app)
        app.register_blueprint(pet_bp)
        self.context = app.app_context()
        self.context.push()
        User.__table__.create(db.engine)
        UserPet.__table__.create(db.engine)
        # Yalnızca kimlik gerekli; kullanıcı tablosunun diğer zorunlu alanları burada önemsiz
        for uid in (1, 2):
            values = {c.name: f'{c.name}{uid}' for c in User.__table__.columns
                      if not c.nullable and not c.primary_key and c.default is None and c.type.python_type is str}
            db.session.execute(User.__table__.insert().values(id=uid, **values))
        db.session.commit()
        self.client = app.test_client()

    def tearDown(self):
        db.session.remove()
        self.context.pop()

    def headers(self, uid=1):
        return {'Authorization': 'Bearer ' + jwt.encode({'sub': str(uid), 'type': 'auth'}, SECRET, algorithm='HS256')}

    def get(self, uid=1):
        return self.client.get('/api/user/pet', headers=self.headers(uid)).get_json()

    def put(self, base, write, uid=1, total=10, **extra):
        pet = copy.deepcopy(PET)
        pet['hasene']['total'] = total
        pet.update(extra)
        r = self.client.put('/api/user/pet', headers=self.headers(uid), json={'pet': pet, 'baseVersion': base, 'writeId': write})
        return r.status_code, r.get_json()

    def test_requires_login(self):
        self.assertEqual(self.client.get('/api/user/pet').status_code, 401)
        self.assertEqual(self.client.put('/api/user/pet', json={}).status_code, 401)

    def test_empty_then_saved_and_read_back(self):
        self.assertEqual(self.get(), {'pet': None, 'version': 0, 'recentWrites': []})
        status, body = self.put(0, 'a')
        self.assertEqual((status, body['version']), (200, 1))
        self.assertEqual(self.get()['pet'], PET)

    def test_accounts_are_separate(self):
        self.put(0, 'a', uid=1, total=99)
        self.assertIsNone(self.get(uid=2)['pet'])

    def test_stale_write_is_rejected_with_current_record(self):
        self.put(0, 'a', total=20)
        self.put(1, 'b', total=30)
        for base in (0, 1, 7):
            status, body = self.put(base, f'eski{base}', total=5)
            self.assertEqual((status, body['version'], body['pet']['hasene']['total']), (409, 2, 30))

    def test_repeated_write_is_not_applied_twice(self):
        self.put(0, 'a', total=20)
        status, body = self.put(0, 'a', total=20)
        self.assertEqual((status, body['version']), (200, 1))
        self.put(1, 'b', total=30)
        status, body = self.put(0, 'a', total=20)
        self.assertEqual((status, body['version'], body['pet']['hasene']['total']), (200, 2, 30))

    def test_invalid_records_are_rejected(self):
        self.assertEqual(self.put(0, 'a', activeAnimal='dog')[0], 400)
        self.assertEqual(self.put(0, 'a', animals={'cat': animal('cat')})[0], 400)
        self.assertEqual(self.put(0, 'a', hasene={'total': -1})[0], 400)
        self.assertEqual(self.put(0, 'a', hasene={'total': 1, 'x': 'y' * 20000})[0], 413)
        self.assertEqual(self.put('0', 'a')[0], 400)
        self.assertEqual(self.put(0, '')[0], 400)
        for raw in ('[]', 'null', 'bozuk'):
            r = self.client.put('/api/user/pet', headers=self.headers(), data=raw, content_type='application/json')
            self.assertEqual(r.status_code, 400)
        self.assertEqual(self.get()['version'], 0)

    def test_unknown_top_level_fields_are_dropped(self):
        self.put(0, 'a', soundEnabled=True)
        self.assertNotIn('soundEnabled', self.get()['pet'])


if __name__ == '__main__':
    unittest.main()
