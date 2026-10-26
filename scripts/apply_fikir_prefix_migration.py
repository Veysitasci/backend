"""
Tek seferlik migration: Mevcut API anahtarlarına 'fikir-' prefix ekler.

Çalıştırma:
    cd /home/veysitasci/Masaüstü/backend
    python apply_fikir_prefix_migration.py

Idempotent — birden fazla kez çalıştırılması güvenlidir.
"""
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

    migration_file = os.path.join(BASE_DIR, 'migrations', 'add_fikir_prefix_to_api_keys.sql')
    if not os.path.exists(migration_file):
        print(f"❌ Migration file not found: {migration_file}")
        return

    print(f"📝 Reading migration: {migration_file}")
    print(f"🌍 Using Database: {db_url[:30]}...")

    try:
        with open(migration_file, 'r', encoding='utf-8') as f:
            sql_content = f.read()

        statements = [s.strip() for s in sql_content.split(';') if s.strip()]

        engine = create_engine(db_url)

        print(f"🚀 Connecting to database...")
        with engine.begin() as connection:
            # Önce mevcut durumu raporla
            result = connection.execute(text(
                "SELECT COUNT(*) FROM \"user\" WHERE api_key IS NOT NULL"
            )).scalar()
            print(f"📊 Toplam API anahtarı: {result}")

            already_prefixed = connection.execute(text(
                "SELECT COUNT(*) FROM \"user\" WHERE api_key LIKE 'fikir-%'"
            )).scalar()
            print(f"✅ Zaten prefix'li: {already_prefixed}")

            to_update = connection.execute(text(
                "SELECT COUNT(*) FROM \"user\" WHERE api_key IS NOT NULL AND api_key NOT LIKE 'fikir-%'"
            )).scalar()
            print(f"🔧 Güncellenecek: {to_update}")

            if to_update == 0 and already_prefixed > 0:
                print("\n✨ Hiç güncelleme gerekmiyor — tüm anahtarlar zaten prefix'li.")
                return

            for statement in statements:
                display = statement[:80].replace('\n', ' ')
                print(f"🛰️  Executing: {display}...")
                connection.execute(text(statement))

            # Sonrası
            after = connection.execute(text(
                "SELECT COUNT(*) FROM \"user\" WHERE api_key LIKE 'fikir-%'"
            )).scalar()
            print(f"\n✅ Migration tamam — şu an prefix'li anahtar sayısı: {after}")

    except Exception as e:
        print(f"\n❌ Error: {e}")
        import traceback
        traceback.print_exc()


if __name__ == "__main__":
    apply_migration()
