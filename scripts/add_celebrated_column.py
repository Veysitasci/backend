import os
import sys

# Projenin kök dizinini sys.path'e ekle (backend klasöründen çalıştırıldığında)
BASE_DIR = os.path.dirname(os.path.abspath(__file__))
PARENT_DIR = os.path.dirname(BASE_DIR)
if PARENT_DIR not in sys.path:
    sys.path.insert(0, PARENT_DIR)

try:
    from dotenv import load_dotenv
    env_file = os.path.join(PARENT_DIR, '.env')
    if os.path.exists(env_file):
        load_dotenv(env_file)
except Exception:
    pass

def apply_migration():
    use_sqlite = os.getenv('USE_SQLITE', 'true').lower() == 'true'
    db_url = os.getenv('DATABASE_URL')
    
    if use_sqlite or not db_url:
        import sqlite3
        sqlite_path = os.path.join(PARENT_DIR, 'data', 'fikir_app.db')
        if not os.path.exists(sqlite_path):
            sqlite_path = os.path.join(BASE_DIR, 'data', 'fikir_app.db')
        print(f"[INFO] SQLite: {sqlite_path} kontrol ediliyor...")
        try:
            con = sqlite3.connect(sqlite_path)
            cur = con.cursor()
            cur.execute("PRAGMA table_info(user_badge)")
            cols = [c[1] for c in cur.fetchall()]
            if 'is_celebrated' not in cols:
                cur.execute("ALTER TABLE user_badge ADD COLUMN is_celebrated BOOLEAN DEFAULT 0")
                con.commit()
                print("[SUCCESS] SQLite: 'is_celebrated' kolonu basariyla eklendi!")
            else:
                print("[INFO] SQLite: 'is_celebrated' kolonu zaten mevcut.")
            con.close()
        except Exception as e:
            print(f"[ERROR] SQLite Hatasi: {e}")
        return

    if db_url.startswith('postgres://'):
        db_url = db_url.replace('postgres://', 'postgresql://', 1)

    try:
        from sqlalchemy import create_engine, text
        engine = create_engine(db_url)
        with engine.connect() as conn:
            print("🚀 Adding 'is_celebrated' column to 'user_badge' table in PostgreSQL...")
            conn.execute(text('ALTER TABLE "user_badge" ADD COLUMN IF NOT EXISTS is_celebrated BOOLEAN DEFAULT FALSE'))
            conn.commit()
            print("✅ PostgreSQL Migration applied successfully!")
    except Exception as e:
        print(f"❌ Error: {e}")

if __name__ == "__main__":
    apply_migration()
