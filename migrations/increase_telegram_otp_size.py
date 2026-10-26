#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
Increase telegram_otp column size from VARCHAR(6) to VARCHAR(50)
"""

import os
import sys
import sqlalchemy as sa

def apply_migration():
    """telegram_otp column boyutunu artır"""
    try:
        # .env dosyasını yükle
        script_dir = os.path.dirname(os.path.abspath(__file__))
        backend_dir = os.path.dirname(script_dir)
        env_path = os.path.join(backend_dir, '.env')
        
        if os.path.exists(env_path):
            with open(env_path) as f:
                for line in f:
                    line = line.strip()
                    if line and not line.startswith('#') and '=' in line:
                        key, value = line.split('=', 1)
                        os.environ[key.strip()] = value.strip()
        
        database_url = os.getenv('DATABASE_URL')
        if not database_url:
            print("❌ DATABASE_URL bulunamadı!")
            return False
        
        print("🔄 telegram_otp column boyutu artırılıyor...")
        
        engine = sa.create_engine(database_url)
        
        with engine.connect() as conn:
            # Column boyutunu artır
            conn.execute(sa.text('ALTER TABLE "user" ALTER COLUMN telegram_otp TYPE VARCHAR(50)'))
            conn.commit()
            print("   ✅ telegram_otp column boyutu VARCHAR(50) olarak güncellendi")
        
        engine.dispose()
        print("✅ Migration başarıyla tamamlandı!")
        return True
        
    except Exception as e:
        print(f"❌ Hata: {e}")
        import traceback
        traceback.print_exc()
        return False

if __name__ == '__main__':
    script_dir = os.path.dirname(os.path.abspath(__file__))
    backend_dir = os.path.dirname(script_dir)
    os.chdir(backend_dir)
    
    success = apply_migration()
    sys.exit(0 if success else 1)
