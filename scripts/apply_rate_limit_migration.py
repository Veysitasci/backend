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

    if 'postgresql' in db_url and 'sslmode' not in db_url:
        separator = '&' if '?' in db_url else '?'
        db_url = f"{db_url}{separator}sslmode=require"

    migration_file = os.path.join(BASE_DIR, 'migrations', 'add_rate_limits_to_api_permission.sql')

    if not os.path.exists(migration_file):
        print(f"❌ Migration file not found: {migration_file}")
        return

    print(f"📝 Migration: {migration_file}")
    print(f"🌍 Database: {db_url[:40]}...")

    try:
        with open(migration_file, 'r', encoding='utf-8') as f:
            sql_content = f.read()

        statements = [s.strip() for s in sql_content.split(';') if s.strip() and not s.strip().startswith('--')]

        engine = create_engine(db_url)
        print("🚀 Connecting...")
        with engine.begin() as connection:
            for statement in statements:
                display = statement[:100].replace('\n', ' ')
                print(f"  ▶ {display}")
                connection.execute(text(statement))

        print("\n✅ Migration applied successfully!")
        print("   api_permission.rate_limit_per_minute  DEFAULT 100")
        print("   api_permission.rate_limit_per_hour    DEFAULT 1000")

    except Exception as e:
        print(f"\n❌ Error: {e}")
        import traceback
        traceback.print_exc()

if __name__ == "__main__":
    apply_migration()
