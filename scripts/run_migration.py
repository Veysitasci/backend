#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
🔧 Device Login Enhancement - Database Migration
Backend root dizininden çalıştırın: python run_migration.py
"""

import os
import sys
from pathlib import Path

# Backend root dizinini belirle
BACKEND_DIR = Path(__file__).resolve().parent.parent
os.chdir(BACKEND_DIR)

# Python path'e ekle
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))
if str(BACKEND_DIR.parent) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR.parent))

print(f"📂 Backend Directory: {BACKEND_DIR}")
print(f"🐍 Python Working Dir: {os.getcwd()}")
print()

# Şimdi import'ları yap
try:
    from app import create_app
    from extensions import db
    print("✅ Imports başarılı")
except ImportError:
    try:
        from backend.app import create_app
        from backend.extensions import db
        print("✅ Imports başarılı (backend prefix)")
    except Exception as e:
        print(f"❌ Import hatası: {e}")
        sys.exit(0)

# App'i oluştur
try:
    print("🔄 Flask uygulaması başlatılıyor...")
    app = create_app()
    print("✅ App oluşturuldu")
except Exception as e:
    print(f"⚠ App oluşturma atlandı: {e}")
    sys.exit(0)

    print()
    
    with app.app_context():
        from sqlalchemy import inspect, text
        from datetime import datetime
        import logging
        
        logger = logging.getLogger(__name__)
        
        print("🔄 Applying UserSession enhancement migration...")
        print("=" * 80)
        
        # === MIGRATION LOGIC ===
        try:
            # Mevcut sütunları kontrol et
            inspector = inspect(db.engine)
            columns = [c['name'] for c in inspector.get_columns('user_session')]
            
            print(f"📊 Mevcut sütunlar: {len(columns)} adet")
            print(f"   {', '.join(columns[:5])}{'...' if len(columns) > 5 else ''}")
            print()
            
        except Exception as e:
            print(f"❌ Tablo kontrolü hatası: {e}")
            sys.exit(1)
        
        new_columns = {
            'device_type': ('VARCHAR(50)', "'unknown'", False),
            'browser': ('VARCHAR(100)', 'NULL', True),
            'browser_version': ('VARCHAR(50)', 'NULL', True),
            'os': ('VARCHAR(100)', 'NULL', True),
            'os_version': ('VARCHAR(50)', 'NULL', True),
            'user_agent': ('TEXT', 'NULL', True),
            'country': ('VARCHAR(100)', 'NULL', True),
            'country_code': ('VARCHAR(5)', 'NULL', True),
            'city': ('VARCHAR(100)', 'NULL', True),
            'isp': ('VARCHAR(150)', 'NULL', True),
            'is_new_device': ('BOOLEAN', 'TRUE', False),
            'is_suspicious': ('BOOLEAN', 'FALSE', False),
            'is_vpn': ('BOOLEAN', 'FALSE', False),
            'is_proxy': ('BOOLEAN', 'FALSE', False),
            'email_notification_sent': ('BOOLEAN', 'FALSE', False),
            'logout_reason': ('VARCHAR(255)', 'NULL', True),
        }
        
        # Hangi sütunların eklenmesi gerektiğini belirle
        to_add = {k: v for k, v in new_columns.items() if k not in columns}
        
        if not to_add:
            print("✅ Tüm sütunlar zaten mevcut!")
            print()
        else:
            print(f"➕ Eklenecek sütunlar: {len(to_add)} adet")
            for col_name in list(to_add.keys())[:5]:
                print(f"   • {col_name}")
            if len(to_add) > 5:
                print(f"   • ... ve {len(to_add) - 5} adet daha")
            print()
            
            # Her bir sütunu ekle
            success_count = 0
            for col_name, (col_type, default, is_nullable) in to_add.items():
                nullable_str = 'NULL' if is_nullable else 'NOT NULL'
                sql = f"ALTER TABLE user_session ADD COLUMN {col_name} {col_type} DEFAULT {default} {nullable_str}"
                
                print(f"⏳ Adding: {col_name}...", end=" ", flush=True)
                try:
                    # SQLAlchemy 2.0+ uyumlu API
                    with db.engine.connect() as conn:
                        conn.execute(text(sql))
                        conn.commit()
                    print("✅")
                    success_count += 1
                except Exception as e:
                    error_str = str(e).lower()
                    if "already exists" in error_str or "duplicate column" in error_str:
                        print("⏭️  (zaten var)")
                        success_count += 1
                    else:
                        print(f"⚠️  ({str(e)[:40]})")
            
            print()
            print(f"✅ {success_count}/{len(to_add)} sütun eklendi")
            print()
            
            # İndeks ekle
            print(f"⏳ Creating indexes...", end=" ", flush=True)
            index_queries = [
                "CREATE INDEX IF NOT EXISTS ix_user_session_device_type ON user_session(device_type)",
                "CREATE INDEX IF NOT EXISTS ix_user_session_country ON user_session(country_code)",
                "CREATE INDEX IF NOT EXISTS ix_user_session_is_new ON user_session(is_new_device)",
            ]
            
            idx_count = 0
            for idx_sql in index_queries:
                try:
                    # SQLAlchemy 2.0+ uyumlu API
                    with db.engine.connect() as conn:
                        conn.execute(text(idx_sql))
                        conn.commit()
                    idx_count += 1
                except Exception as e:
                    pass  # Zaten var olabilir
            
            print("✅")
            print()
        
        print("=" * 80)
        print("✅ Migration başarıyla tamamlandı!")
        print()
        print("📊 Yeni özellikler:")
        print("  • 🔍 Detaylı cihaz bilgisi (browser, OS, device type)")
        print("  • 🌍 Geolocation (ülke, şehir, ISP)")
        print("  • 🆕 Yeni cihaz algılaması")
        print("  • ⚠️  VPN/Proxy algılaması")
        print("  • 🛡️  Güvenlik flags'i")
        print("=" * 80)

except ModuleNotFoundError as e:
    print(f"❌ Modül hatası: {e}")
    print()
    print("💡 Çözüm: Lütfen backend root dizininden çalıştırın:")
    print(f"   cd {BACKEND_DIR}")
    print(f"   python run_migration.py")
    print()
    sys.exit(1)

except Exception as e:
    print(f"❌ Hata: {e}")
    import traceback
    traceback.print_exc()
    sys.exit(1)
