import os
import sys

# Projenin kök dizinini sys.path'e ekle (backend klasöründen çalıştırıldığında)
BASE_DIR = os.path.dirname(os.path.abspath(__file__))
PARENT_DIR = os.path.dirname(BASE_DIR)
if PARENT_DIR not in sys.path:
    sys.path.insert(0, PARENT_DIR)

from sqlalchemy import create_engine, text
from dotenv import load_dotenv

load_dotenv(os.path.join(BASE_DIR, '.env'))

def apply_migration():
    db_url = os.getenv('DATABASE_URL')
    if not db_url:
        print("❌ DATABASE_URL not found")
        return

    if db_url.startswith('postgres://'):
        db_url = db_url.replace('postgres://', 'postgresql://', 1)

    try:
        engine = create_engine(db_url)
        with engine.connect() as conn:
            print("🚀 Adding 'points' and 'category' columns to 'badge' table...")
            conn.execute(text('ALTER TABLE "badge" ADD COLUMN IF NOT EXISTS points INTEGER DEFAULT 50'))
            conn.execute(text('ALTER TABLE "badge" ADD COLUMN IF NOT EXISTS category VARCHAR(20) DEFAULT \'standard\''))
            conn.commit()
            print("✅ Migration applied successfully!")
    except Exception as e:
        print(f"❌ Error: {e}")

if __name__ == "__main__":
    apply_migration()
