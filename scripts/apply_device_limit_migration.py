#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Device Limit Migration Script

Bu script user tablosuna device_limit kolonunu ekler.
Kullanım: python apply_device_limit_migration.py
"""

import os
import sys
from sqlalchemy import create_engine, text
from dotenv import load_dotenv

# Path setup
BASE_DIR = os.path.dirname(os.path.abspath(__file__))
env_file = os.path.join(BASE_DIR, '.env')

if not os.path.exists(env_file):
    print(f"❌ .env file not found at: {env_file}")
    sys.exit(1)

load_dotenv(env_file)

def run_migration():
    """
    device_limit kolonunu user tablosuna ekle
    """
    db_url = os.getenv('DATABASE_URL')
    if not db_url:
        print("❌ DATABASE_URL not found in .env")
        return

    # Handle postgres scheme fix
    if db_url.startswith('postgres://'):
        db_url = db_url.replace('postgres://', 'postgresql://', 1)
    
    # SSL mode fix
    if 'postgresql' in db_url and 'sslmode' not in db_url:
        separator = '&' if '?' in db_url else '?'
        db_url = f"{db_url}{separator}sslmode=require"

    print("="*80)
    print("🔧 Migration: device_limit kolonu ekleniyor...")
    print("="*80)
    print(f"🌍 Database: {db_url[:20]}...")
    
    engine = create_engine(db_url)
    
    try:
        with engine.connect() as conn:
            # Önce kontrol et
            result = conn.execute(text('SELECT column_name FROM information_schema.columns WHERE table_name = \'user\' AND column_name = \'device_limit\''))
            if result.fetchone():
                print("\n✅ device_limit kolonu zaten mevcut! Migration atlanıyor.")
                return
            
            print("\n🔄 device_limit kolonu ekleniyor...")
            # device_limit kolonunu ekle (varsayılan: 5)
            conn.execute(text('ALTER TABLE "user" ADD COLUMN device_limit INTEGER NOT NULL DEFAULT 5'))
            
            # Index ekle
            conn.execute(text('CREATE INDEX IF NOT EXISTS ix_user_device_limit ON "user" (device_limit)'))
            
            conn.commit()
        
        print("\n✅ Migration başarılı!")
        print("   - device_limit kolonu eklendi (varsayılan: 5)")
        print("   - Index oluşturuldu: ix_user_device_limit")
        print("\n" + "="*80)
        print("🎉 Çoklu cihaz desteği aktif!")
        print("="*80)
        
    except Exception as e:
        print(f"\n❌ Migration hatası: {e}")
        import traceback
        traceback.print_exc()
        sys.exit(1)

if __name__ == "__main__":
    run_migration()
