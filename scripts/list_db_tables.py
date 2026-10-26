import os
import sys
from sqlalchemy import create_engine, text
from dotenv import load_dotenv

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
env_file = os.path.join(BASE_DIR, '.env')
load_dotenv(env_file)

def list_tables():
    db_url = os.getenv('DATABASE_URL')
    if not db_url:
        print("❌ DATABASE_URL not found in .env")
        return

    if db_url.startswith('postgres://'):
        db_url = db_url.replace('postgres://', 'postgresql://', 1)

    if 'postgresql' in db_url and 'sslmode' not in db_url:
        separator = '&' if '?' in db_url else '?'
        db_url = f"{db_url}{separator}sslmode=require"

    try:
        engine = create_engine(db_url)
        with engine.connect() as conn:
            # Query for all table names in public schema
            result = conn.execute(text("SELECT table_name FROM information_schema.tables WHERE table_schema = 'public'"))
            tables = [row[0] for row in result]
            print("📋 Tables in database:")
            for table in sorted(tables):
                print(f"  - {table}")
    except Exception as e:
        print(f"❌ Error: {e}")

if __name__ == "__main__":
    list_tables()
