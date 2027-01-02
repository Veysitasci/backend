# -*- coding: utf-8 -*-
"""Hesap silme: bellekteki SQLite'ta yabancı anahtarlar açıkken çalışır; gerçek veritabanına bağlanmaz."""
import glob
import importlib
import os
import sys
import types
import unittest
from datetime import date, datetime

BACKEND_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if BACKEND_DIR not in sys.path:
    sys.path.insert(0, BACKEND_DIR)
if 'backend' not in sys.modules:
    package = types.ModuleType('backend')
    package.__path__ = [BACKEND_DIR]
    sys.modules['backend'] = package

from flask import Flask
from sqlalchemy import event, select, func
from backend.extensions import db
from backend.services.account_deletion import AccountDeletionBlocked, delete_user_completely

for path in glob.glob(os.path.join(BACKEND_DIR, 'models', '*.py')):
    name = os.path.splitext(os.path.basename(path))[0]
    if name != '__init__':
        importlib.import_module(f'backend.models.{name}')

USER_LINKED = {'user_id', 'reporter_id', 'created_by', 'banned_by', 'responded_by', 'uploaded_by',
               'target_user_id', 'admin_user_id', 'olusturan_user_id'}


class AccountDeletionTest(unittest.TestCase):
    def setUp(self):
        app = Flask(__name__)
        app.config.update(SQLALCHEMY_DATABASE_URI='sqlite:///:memory:', TESTING=True)
        db.init_app(app)
        self.context = app.app_context()
        self.context.push()
        event.listen(db.engine, 'connect', lambda conn, _: conn.execute('PRAGMA foreign_keys=ON'))
        db.engine.dispose()
        db.create_all()
        self.tables = db.metadata.tables
        self.serial = 0

    def tearDown(self):
        db.session.remove()
        self.context.pop()

    def add(self, table, **values):
        """Zorunlu sütunları örnek değerle doldurup satır ekler."""
        self.serial += 1
        table = self.tables[table]
        for column in table.columns:
            if column.name in values or column.nullable or column.default is not None:
                continue
            parent = next((fk.column.table.name for fk in column.foreign_keys), None)
            if parent:
                values[column.name] = 1 if parent == 'user' else self.add(parent)
                continue
            kind = column.type.python_type
            if column.primary_key and kind is int:
                continue
            values[column.name] = {str: f's{self.serial}', int: self.serial, bool: False, float: 1.0,
                                   datetime: datetime.utcnow(), date: date.today(),
                                   dict: {}, list: [], object: {}}[kind]
        return db.session.execute(table.insert().values(**values)).inserted_primary_key[0]

    def count(self, table, condition=None):
        query = select(func.count()).select_from(self.tables[table])
        return db.session.execute(query if condition is None else query.where(condition)).scalar()

    def links(self):
        users = self.tables['user']
        return [c for t in db.metadata.sorted_tables for c in t.columns
                for fk in c.foreign_keys if fk.column.table is users]

    def test_every_table_linked_to_user_is_cleared(self):
        self.add('user', id=1, role='admin')
        self.add('user', id=2, role='user')
        for column in self.links():
            self.assertIn(column.name, USER_LINKED)
            self.add(column.table.name, **{column.name: 2})
        db.session.commit()

        delete_user_completely(db.session, 2)
        db.session.commit()

        self.assertEqual(self.count('user', self.tables['user'].c.id == 2), 0)
        self.assertEqual(self.count('user', self.tables['user'].c.id == 1), 1)
        for column in self.links():
            self.assertEqual(self.count(column.table.name, column == 2), 0, str(column))
        self.assertGreater(self.count('announcements'), 0)

    def test_replies_from_others_do_not_block_deletion(self):
        self.add('user', id=1, role='user')
        self.add('user', id=2, role='user')
        question = self.add('questions', user_id=2)
        comment = self.add('question_comments', user_id=1, question_id=question)
        self.add('comment_votes', user_id=1, comment_id=comment)
        other = self.add('questions', user_id=1)
        db.session.commit()
        delete_user_completely(db.session, 2)
        db.session.commit()
        self.assertEqual(self.count('questions'), 1)
        self.assertEqual(self.count('questions', self.tables['questions'].c.id == other), 1)

    def test_last_admin_with_announcements_is_refused(self):
        self.add('user', id=1, role='super_admin')
        self.add('announcements', created_by=1)
        db.session.commit()
        with self.assertRaises(AccountDeletionBlocked):
            delete_user_completely(db.session, 1)
        db.session.rollback()
        self.assertEqual(self.count('user'), 1)


if __name__ == '__main__':
    unittest.main()
