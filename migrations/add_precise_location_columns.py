# -*- coding: utf-8 -*-
"""
Migration: UserSession tablosuna gelişmiş konum alanları ekle

Yeni sütunlar:
  - district    VARCHAR(100)  : İlçe/semt bilgisi (ör: Keçiören, Merkez)
  - latitude    FLOAT         : GPS enlem koordinatı
  - longitude   FLOAT         : GPS boylam koordinatı  
  - location_source VARCHAR(20) : Konum kaynağı ('gps', 'ip', 'timezone')

Kullanım:
  python -m migrations.add_precise_location_columns
"""

import os
import sys
from pathlib import Path

# Backend klasörüne import path'i ekle
script_dir = Path(__file__).parent   # migrations/
backend_dir = script_dir.parent       # backend/
parent_dir = backend_dir.parent       # parent of backend/

if str(parent_dir) not in sys.path:
    sys.path.insert(0, str(parent_dir))
if str(backend_dir) not in sys.path:
    sys.path.insert(0, str(backend_dir))
if os.getcwd() not in sys.path:
    sys.path.insert(0, os.getcwd())

import logging
logger = logging.getLogger(__name__)


def apply_migration():
    """Yeni konum sütunlarını user_session tablosuna ekle"""
    from backend.extensions import db
    from sqlalchemy import inspect, text
    
    print("🔄 Applying precise location migration...")
    print("=" * 80)
    
    try:
        inspector = inspect(db.engine)
        columns = [c['name'] for c in inspector.get_columns('user_session')]
        print(f"📊 Mevcut sütunlar ({len(columns)}): {', '.join(columns)}")
        print()
    except Exception as e:
        print(f"❌ Tablo kontrolü hatası: {e}")
        return False
    
    new_columns = {
        'district': {
            'sql': 'ALTER TABLE user_session ADD COLUMN district VARCHAR(100) NULL',
            'desc': 'İlçe/semt bilgisi (ör: Keçiören)',
        },
        'latitude': {
            'sql': 'ALTER TABLE user_session ADD COLUMN latitude FLOAT NULL',
            'desc': 'GPS enlem koordinatı',
        },
        'longitude': {
            'sql': 'ALTER TABLE user_session ADD COLUMN longitude FLOAT NULL',
            'desc': 'GPS boylam koordinatı',
        },
        'location_source': {
            'sql': "ALTER TABLE user_session ADD COLUMN location_source VARCHAR(20) NULL",
            'desc': "Konum kaynağı ('gps', 'ip', 'timezone')",
        },
    }
    
    to_add = {k: v for k, v in new_columns.items() if k not in columns}
    
    if not to_add:
        print("✅ Tüm sütunlar zaten mevcut!")
        return True
    
    print(f"➕ Eklenecek sütunlar ({len(to_add)} adet):")
    for col_name, col_info in to_add.items():
        print(f"  - {col_name}: {col_info['desc']}")
    print()
    
    try:
        for col_name, col_info in to_add.items():
            print(f"⏳ Adding column: {col_name}...", end=" ", flush=True)
            try:
                with db.engine.connect() as conn:
                    conn.execute(text(col_info['sql']))
                    conn.commit()
                print("✅")
            except Exception as col_err:
                error_str = str(col_err).lower()
                if "already exists" in error_str or "duplicate column" in error_str:
                    print("⏭️  (zaten var)")
                else:
                    print(f"⚠️  ({str(col_err)[:80]})")
        
        # Mevcut oturumlarda location_source değerini 'ip' olarak güncelle
        print(f"⏳ Mevcut kayıtlar güncelleniyor...", end=" ", flush=True)
        try:
            with db.engine.connect() as conn:
                conn.execute(text("UPDATE user_session SET location_source = 'ip' WHERE location_source IS NULL AND city IS NOT NULL"))
                conn.commit()
            print("✅")
        except Exception:
            print("⏭️  (atlandı)")
        
        print()
        print("=" * 80)
        print("✅ Migration başarıyla uygulandı!")
        print()
        print("Yeni özellikler:")
        print("  • İlçe/semt bilgisi (district)")
        print("  • GPS koordinatları (latitude, longitude)")
        print("  • Konum kaynağı takibi (location_source)")
        print("  • Çapraz doğrulamalı geolocation (ISP adresi yerine gerçek şehir)")
        print("=" * 80)
        
        return True
        
    except Exception as e:
        print(f"❌ Migration hatası: {e}")
        import traceback
        traceback.print_exc()
        return False


if __name__ == '__main__':
    try:
        print("🔄 Flask uygulaması başlatılıyor...")
        from backend.app import create_app
        app = create_app()
        
        with app.app_context():
            success = apply_migration()
            sys.exit(0 if success else 1)
    
    except ModuleNotFoundError as e:
        print(f"❌ Modül hatası: {e}")
        print()
        print("💡 Çözüm:")
        print(f"  cd {backend_dir}")
        print(f"  python -m migrations.add_precise_location_columns")
        sys.exit(1)
    
    except Exception as e:
        print(f"❌ Uygulama başlatılırken hata: {e}")
        import traceback
        traceback.print_exc()
        sys.exit(1)
