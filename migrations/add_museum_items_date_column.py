#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Migration: museum_items tablosuna eksik date kolonunu ekler.
Prod veritabanında /api/v2/museums sorgularının patlamasının ana nedeni budur.
"""

import os
import sys
from pathlib import Path

script_dir = Path(__file__).resolve().parent
backend_dir = script_dir.parent
parent_dir = backend_dir.parent

for path in (parent_dir, backend_dir):
    if str(path) not in sys.path:
        sys.path.insert(0, str(path))

from backend.app import create_app
from backend.extensions import db
from sqlalchemy import inspect, text


def apply_migration() -> bool:
    """museum_items.date kolonu yoksa ekler."""

    print("🔄 Applying museum_items date column migration...")
    print("=" * 80)

    app = create_app()
    with app.app_context():
        try:
            inspector = inspect(db.engine)
            columns = [column['name'] for column in inspector.get_columns('museum_items')]
            print(f"📊 Mevcut museum_items sütunları: {columns}")
        except Exception as exc:
            print(f"❌ Tablo kontrolü başarısız: {exc}")
            return False

        if 'date' in columns:
            print("✅ date kolonu zaten mevcut, işlem yapılmadı.")
            return True

        statements = [
            "ALTER TABLE museum_items ADD COLUMN IF NOT EXISTS date VARCHAR(250)",
            "ALTER TABLE museum_items ADD COLUMN date VARCHAR(250)",
        ]

        for statement in statements:
            try:
                print("⏳ date kolonu ekleniyor...", end=" ", flush=True)
                with db.engine.connect() as conn:
                    conn.execute(text(statement))
                    conn.commit()
                print("✅")
                print("✅ Migration başarıyla tamamlandı!")
                return True
            except Exception as exc:
                error_text = str(exc).lower()
                if 'already exists' in error_text or 'duplicate column' in error_text:
                    print("⏭️  (zaten var)")
                    return True
                print(f"⚠️  ({exc})")

        print("❌ Migration tamamlanamadı.")
        return False


if __name__ == '__main__':
    raise SystemExit(0 if apply_migration() else 1)
