# -*- coding: utf-8 -*-
"""
Migration: Enhanced UserSession Model
UserSession tablosuna yeni device detection ve geolocation sütunları ekle
"""

import os
import sys
from pathlib import Path

# Backend klasörüne import path'i ekle
# Script Location: backend/migrations/upgrade_user_session_device_detection.py
# Target: backend/
script_dir = Path(__file__).parent  # migrations/
backend_dir = script_dir.parent      # backend/
parent_dir = backend_dir.parent      # parent of backend/

# sys.path'e ekle (backend/ yerine parent/ ekle ki 'from backend.xxx' çalışsın)
if str(parent_dir) not in sys.path:
    sys.path.insert(0, str(parent_dir))
if str(backend_dir) not in sys.path:
    sys.path.insert(0, str(backend_dir))

# Çalışan dizini de ekle
if os.getcwd() not in sys.path:
    sys.path.insert(0, os.getcwd())

from backend.extensions import db
from backend.models.user import UserSession
from datetime import datetime
import logging

logger = logging.getLogger(__name__)

def apply_migration():
    """Migration'ı uygula"""
    
    print("🔄 Applying UserSession enhancement migration...")
    print("=" * 80)
    
    try:
        # Mevcut sütunları kontrol et
        from sqlalchemy import inspect, text
        inspector = inspect(db.engine)
        columns = [c['name'] for c in inspector.get_columns('user_session')]
        
        print(f"📊 Mevcut sütunlar: {columns}")
        print()
        
    except Exception as e:
        print(f"❌ Tablo kontrolü hatası: {e}")
        return False
    
    new_columns = {
        'device_type': {
            'type': 'VARCHAR(50)',
            'default': "'unknown'",
            'nullable': True,
            'desc': 'Cihaz tipi (phone, tablet, desktop, unknown)'
        },
        'browser': {
            'type': 'VARCHAR(100)',
            'default': 'NULL',
            'nullable': True,
            'desc': 'Tarayıcı adı'
        },
        'browser_version': {
            'type': 'VARCHAR(50)',
            'default': 'NULL',
            'nullable': True,
            'desc': 'Tarayıcı versiyonu'
        },
        'os': {
            'type': 'VARCHAR(100)',
            'default': 'NULL',
            'nullable': True,
            'desc': 'İşletim Sistemi'
        },
        'os_version': {
            'type': 'VARCHAR(50)',
            'default': 'NULL',
            'nullable': True,
            'desc': 'OS Versiyonu'
        },
        'user_agent': {
            'type': 'TEXT',
            'default': 'NULL',
            'nullable': True,
            'desc': 'Ham User-Agent (ilk 500 char)'
        },
        'country': {
            'type': 'VARCHAR(100)',
            'default': 'NULL',
            'nullable': True,
            'desc': 'Ülke adı'
        },
        'country_code': {
            'type': 'VARCHAR(5)',
            'default': 'NULL',
            'nullable': True,
            'desc': 'Ülke kodu (TR, US vb)'
        },
        'city': {
            'type': 'VARCHAR(100)',
            'default': 'NULL',
            'nullable': True,
            'desc': 'Şehir adı'
        },
        'isp': {
            'type': 'VARCHAR(150)',
            'default': 'NULL',
            'nullable': True,
            'desc': 'İnternet Sağlayıcı'
        },
        'is_new_device': {
            'type': 'BOOLEAN',
            'default': 'TRUE',
            'nullable': False,
            'desc': 'İlk giriş mi?'
        },
        'is_suspicious': {
            'type': 'BOOLEAN',
            'default': 'FALSE',
            'nullable': False,
            'desc': 'Şüpheli giriş mi?'
        },
        'is_vpn': {
            'type': 'BOOLEAN',
            'default': 'FALSE',
            'nullable': False,
            'desc': 'VPN kullanılıyor mu?'
        },
        'is_proxy': {
            'type': 'BOOLEAN',
            'default': 'FALSE',
            'nullable': False,
            'desc': 'Proxy kullanılıyor mu?'
        },
        'email_notification_sent': {
            'type': 'BOOLEAN',
            'default': 'FALSE',
            'nullable': False,
            'desc': 'Email gönderildi mi?'
        },
        'logout_reason': {
            'type': 'VARCHAR(255)',
            'default': 'NULL',
            'nullable': True,
            'desc': 'Çıkış nedeni'
        },
    }
    
    # Hangi sütunların eklenmesi gerektiğini belirle
    to_add = {k: v for k, v in new_columns.items() if k not in columns}
    
    if not to_add:
        print("✅ Tüm sütunlar zaten mevcut!")
        print()
        return True
    
    print(f"➕ Eklenecek sütunlar ({len(to_add)} adet):")
    for col_name, col_info in to_add.items():
        print(f"  - {col_name}: {col_info['desc']}")
    print()
    
    try:
        from sqlalchemy import text, event
        
        # Her bir sütunu ekle
        for col_name, col_info in to_add.items():
            sql = f"""
            ALTER TABLE user_session
            ADD COLUMN {col_name} {col_info['type']}
            DEFAULT {col_info['default']}
            {'NOT NULL' if not col_info['nullable'] else 'NULL'}
            """
            
            print(f"⏳ Adding column: {col_name}...", end=" ", flush=True)
            try:
                # SQLAlchemy 2.0+ uyumlu API
                with db.engine.connect() as conn:
                    conn.execute(text(sql))
                    conn.commit()
                print("✅")
            except Exception as col_err:
                # Sütun zaten varsa veya başka bir hata
                error_str = str(col_err).lower()
                if "already exists" in error_str or "duplicate column" in error_str:
                    print("⏭️  (zaten var)")
                else:
                    print(f"⚠️  ({str(col_err)[:50]})")
        
        # İndeks ekle
        print(f"⏳ Creating indexes...", end=" ", flush=True)
        
        index_queries = [
            "CREATE INDEX IF NOT EXISTS ix_user_session_device_type ON user_session(device_type)",
            "CREATE INDEX IF NOT EXISTS ix_user_session_country ON user_session(country_code)",
            "CREATE INDEX IF NOT EXISTS ix_user_session_is_new ON user_session(is_new_device)",
        ]
        
        for idx_sql in index_queries:
            try:
                with db.engine.connect() as conn:
                    conn.execute(text(idx_sql))
                    conn.commit()
            except Exception as e:
                logger.warning(f"Index oluşturma hatası: {e}")
        
        print("✅")
        
        print()
        print("=" * 80)
        print("✅ Migration başarıyla uygulandı!")
        print()
        print("Yeni özellikler:")
        print("  • Detaylı cihaz bilgisi (browser, OS, device type)")
        print("  • Geolocation (ülke, şehir, ISP)")
        print("  • Yeni cihaz algılaması")
        print("  • VPN/Proxy algılaması")
        print("  • Güvenlik flags'i")
        print("=" * 80)
        
        return True
        
    except Exception as e:
        print(f"❌ Migration hatası: {e}")
        print()
        import traceback
        traceback.print_exc()
        return False


if __name__ == '__main__':
    try:
        # App'i oluştur
        print("🔄 Flask uygulaması başlatılıyor...")
        from backend.app import create_app
        app = create_app()
        
        with app.app_context():
            success = apply_migration()
            sys.exit(0 if success else 1)
    
    except ModuleNotFoundError as e:
        print(f"❌ Modül hatası: {e}")
        print()
        print("💡 Çözüm: Lütfen aşağıdakilerden birini yapın:")
        print("  1. Backend root dizininden çalıştırın:")
        print(f"     cd {backend_dir}")
        print(f"     python migrations/upgrade_user_session_device_detection.py")
        print()
        print("  2. Veya PYTHONPATH ayarla:")
        print(f"     export PYTHONPATH={parent_dir}:$PYTHONPATH")
        print(f"     python migrations/upgrade_user_session_device_detection.py")
        print()
        sys.exit(1)
    
    except Exception as e:
        print(f"❌ Uygulama başlatılırken hata: {e}")
        import traceback
        traceback.print_exc()
        sys.exit(1)
