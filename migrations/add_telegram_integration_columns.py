#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
Add Telegram Integration Columns Migration
Kullanım: python migrations/add_telegram_integration_columns.py
"""

import os
import sys

def apply_migration():
    """Telegram entegrasyonu için gerekli column'ları ekle"""
    try:
        import sqlalchemy as sa
        from dotenv import load_dotenv
        import os
        
        # Load environment variables
        load_dotenv()
        
        # Get database URL
        database_url = os.getenv('DATABASE_URL')
        if not database_url:
            print("❌ DATABASE_URL environment variable bulunamadı!")
            return False
        
        print("🔄 Telegram entegrasyon column'ları ekleniyor...")
        
        # Create engine
        engine = sa.create_engine(database_url)
        
        # Check if columns already exist
        inspector = sa.inspect(engine)
        existing_columns = [col['name'] for col in inspector.get_columns('user')]
        
        columns_to_add = [
            ('telegram_id', 'VARCHAR(50)'),
            ('telegram_otp', 'VARCHAR(128)'),
            ('telegram_otp_expires_at', 'TIMESTAMP')
        ]
        
        with engine.connect() as conn:
            for column_name, column_type in columns_to_add:
                if column_name not in existing_columns:
                    print(f"   ➕ {column_name} column'ı ekleniyor...")
                    conn.execute(sa.text(f'ALTER TABLE "user" ADD COLUMN {column_name} {column_type}'))
                    conn.commit()
                else:
                    print(f"   ✅ {column_name} column'ı zaten var")
            
            # Create index if not exists
            existing_indexes = [idx['name'] for idx in inspector.get_indexes('user')]
            if 'idx_user_telegram_id' not in existing_indexes:
                print("   ➕ idx_user_telegram_id index'i oluşturuluyor...")
                conn.execute(sa.text('CREATE INDEX idx_user_telegram_id ON "user"(telegram_id)'))
                conn.commit()
            else:
                print("   ✅ idx_user_telegram_id index'i zaten var")
        
        engine.dispose()
        print("✅ Migration başarıyla tamamlandı!")
        return True
        
    except Exception as e:
        print(f"❌ Migration hatası: {e}")
        import traceback
        traceback.print_exc()
        return False

if __name__ == '__main__':
    # Backend directory'e git
    script_dir = os.path.dirname(os.path.abspath(__file__))
    backend_dir = os.path.dirname(script_dir)
    os.chdir(backend_dir)
    
    print(f"📂 Working Directory: {os.getcwd()}")
    print()
    
    success = apply_migration()
    sys.exit(0 if success else 1)
