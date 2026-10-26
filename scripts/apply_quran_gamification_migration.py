import os
import sys
from sqlalchemy import create_engine, text
from dotenv import load_dotenv

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
env_file = os.path.join(BASE_DIR, '.env')
if not os.path.exists(env_file):
    print(f"❌ .env file not found at: {env_file}")
    sys.exit(1)

load_dotenv(env_file)

def apply_migration():
    db_url = os.getenv('DATABASE_URL')
    if not db_url:
        print("❌ DATABASE_URL not found in .env")
        return

    if db_url.startswith('postgres://'):
        db_url = db_url.replace('postgres://', 'postgresql://', 1)

    # Add sslmode=require for local dev if needed, or follow config.py logic
    if 'postgresql' in db_url and 'sslmode' not in db_url:
        separator = '&' if '?' in db_url else '?'
        db_url = f"{db_url}{separator}sslmode=require"

    migration_file = os.path.join(BASE_DIR, 'migrations', 'add_quran_gamification_columns.sql')

    if not os.path.exists(migration_file):
        print(f"❌ Migration file not found: {migration_file}")
        return

    print(f"📝 Migration: {migration_file}")
    print(f"🌍 Database: {db_url[:40]}...")

    try:
        with open(migration_file, 'r', encoding='utf-8') as f:
            sql_content = f.read()

        # Split by semicolon and filter statements
        raw_statements = sql_content.split(';')
        statements = []
        for s in raw_statements:
            # Remove comments from within the statement
            lines = s.split('\n')
            clean_lines = [l for l in lines if not l.strip().startswith('--')]
            clean_stmt = ' '.join(clean_lines).strip()
            if clean_stmt:
                statements.append(clean_stmt)

        engine = create_engine(db_url)
        print("🚀 Connecting...")
        with engine.begin() as connection:
            for statement in statements:
                display = statement[:100].replace('\n', ' ')
                print(f"  ▶ {display}")
                connection.execute(text(statement))

        print("\n✅ Gamification migration applied successfully!")

    except Exception as e:
        print(f"\n❌ Error: {e}")
        import traceback
        traceback.print_exc()

if __name__ == "__main__":
    apply_migration()
