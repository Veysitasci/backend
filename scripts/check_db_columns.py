import os
import sys
from sqlalchemy import create_engine, text
from dotenv import load_dotenv

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
env_file = os.path.join(BASE_DIR, '.env')
load_dotenv(env_file)

def check_columns():
    db_url = os.getenv('DATABASE_URL')
    if db_url.startswith('postgres://'):
        db_url = db_url.replace('postgres://', 'postgresql://', 1)
    if 'postgresql' in db_url and 'sslmode' not in db_url:
        separator = '&' if '?' in db_url else '?'
        db_url = f"{db_url}{separator}sslmode=require"

    engine = create_engine(db_url)
    try:
        with engine.connect() as conn:
            result = conn.execute(text("SELECT column_name FROM information_schema.columns WHERE table_name = 'user'"))
            columns = [row[0] for row in result]
            print(f"Columns in 'user' table: {columns}")
            
            check_cols = ['quran_points', 'quran_points_daily', 'quran_points_weekly', 'quran_points_monthly']
            for col in check_cols:
                if col in columns:
                    print(f"✅ Column {col} exists")
                else:
                    print(f"❌ Column {col} MISSING")
                    
    except Exception as e:
        print(f"Error: {e}")

if __name__ == "__main__":
    check_columns()
