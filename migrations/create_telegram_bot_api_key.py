#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
Create Telegram Bot API Key
Kullanım: python migrations/create_telegram_bot_api_key.py
"""

import os
import sys
import secrets

def create_telegram_bot_api_key():
    """Telegram bot için özel API key oluştur"""
    try:
        import sqlalchemy as sa
        from dotenv import load_dotenv
        
        # Load environment variables
        load_dotenv()
        
        # Get database URL
        database_url = os.getenv('DATABASE_URL')
        if not database_url:
            print("❌ DATABASE_URL environment variable bulunamadı!")
            return False
        
        print("🔄 Telegram bot için API key oluşturuluyor...")
        
        # Create engine
        engine = sa.create_engine(database_url)
        
        # Generate unique API key
        api_key = f"fikir-{secrets.token_urlsafe(32)}"
        
        print(f"🔑 API Key: {api_key}")
        
        # Check if telegram bot user exists
        inspector = sa.inspect(engine)
        existing_columns = [col['name'] for col in inspector.get_columns('user')]
        
        with engine.connect() as conn:
            # Check if any user exists to assign API key
            result = conn.execute(sa.text('SELECT id, username, api_key FROM "user" WHERE role = :role LIMIT 1'), {'role': 'admin'})
            user = result.fetchone()
            
            if user:
                user_id = user[0]
                username = user[1]
                existing_api_key = user[2]
                
                if existing_api_key:
                    print(f"   ✅ Admin kullanıcı bulundu: {username} (ID: {user_id})")
                    print(f"   ✅ Mevcut API key: {existing_api_key}")
                    api_key = existing_api_key
                    print(f"   ℹ️  Mevcut API key kullanılıyor (yeni oluşturulmadı)")
                else:
                    print(f"   ✅ Admin kullanıcı bulundu: {username} (ID: {user_id})")
                    print(f"   ➕ API key atanıyor...")
                    conn.execute(sa.text('UPDATE "user" SET api_key = :api_key WHERE id = :user_id'), 
                               {'api_key': api_key, 'user_id': user_id})
                    conn.commit()
                    print(f"   ✅ API key atandı")
            else:
                print("   ❌ Admin kullanıcı bulunamadı!")
                print("   ℹ️  Lütfen önce backend'de bir admin kullanıcı oluşturun")
                return False, None
        
        engine.dispose()
        print(f"\n✅ API Key başarıyla oluşturuldu: {api_key}")
        print(f"📝 Lütfen bu key'i .env dosyasına ekleyin:")
        print(f"   TELEGRAM_API_KEY={api_key}")
        return True, api_key
        
    except Exception as e:
        print(f"❌ Hata: {e}")
        import traceback
        traceback.print_exc()
        return False, None

if __name__ == '__main__':
    # Backend directory'e git
    script_dir = os.path.dirname(os.path.abspath(__file__))
    backend_dir = os.path.dirname(script_dir)
    os.chdir(backend_dir)
    
    print(f"📂 Working Directory: {os.getcwd()}")
    print()
    
    success, api_key = create_telegram_bot_api_key()
    if success and api_key:
        # Update .env file
        env_path = os.path.join(backend_dir, '.env')
        if os.path.exists(env_path):
            with open(env_path, 'a') as f:
                f.write(f"\nTELEGRAM_API_KEY={api_key}\n")
            print(f"✅ .env dosyasına eklendi")
    
    sys.exit(0 if success else 1)
