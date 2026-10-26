import os
import sys
from sqlalchemy import create_engine, text
from dotenv import load_dotenv

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
env_file = os.path.join(BASE_DIR, '.env')
load_dotenv(env_file)

def check_badge_count():
    db_url = os.getenv('DATABASE_URL')
    if not db_url:
        print("❌ DATABASE_URL not found")
        return

    if db_url.startswith('postgres://'):
        db_url = db_url.replace('postgres://', 'postgresql://', 1)

    try:
        engine = create_engine(db_url)
        with engine.connect() as conn:
            result = conn.execute(text("SELECT COUNT(*) FROM badge"))
            count = result.scalar()
            print(f"🎖️ Badge count: {count}")
            
            if count == 0:
                print("⚠️ Badge table is empty! Seeding required.")
            else:
                result = conn.execute(text("SELECT criteria FROM badge"))
                badges = [row[0] for row in result]
                print(f"📋 Badges: {', '.join(badges)}")
                
    except Exception as e:
        print(f"❌ Error: {e}")

if __name__ == "__main__":
    check_badge_count()
