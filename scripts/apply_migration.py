import os
import sys
from sqlalchemy import create_engine, text
from dotenv import load_dotenv

# Path setup
BASE_DIR = os.path.dirname(os.path.abspath(__file__))
# Check for .env file in BASE_DIR
env_file = os.path.join(BASE_DIR, '.env')
if not os.path.exists(env_file):
    print(f"❌ .env file not found at: {env_file}")
    sys.exit(1)

load_dotenv(env_file)

def apply_migration():
    """
    Standalone migration applier that bypasses main app imports.
    """
    # Get database URL from environment like config.py does
    db_url = os.getenv('DATABASE_URL')
    if not db_url:
        print("❌ DATABASE_URL not found in .env")
        return

    # Handle postgres scheme fix if needed
    if db_url.startswith('postgres://'):
        db_url = db_url.replace('postgres://', 'postgresql://', 1)
    
    # SSL mode fix
    if 'postgresql' in db_url and 'sslmode' not in db_url:
        separator = '&' if '?' in db_url else '?'
        db_url = f"{db_url}{separator}sslmode=require"

    migration_file = os.path.join(BASE_DIR, 'migrations', 'add_ai_analysis_stats.sql')
    
    if not os.path.exists(migration_file):
        print(f"❌ Migration file not found: {migration_file}")
        return

    print(f"📝 Reading migration: {migration_file}")
    print(f"🌍 Using Database: {db_url[:15]}...")
    
    try:
        with open(migration_file, 'r', encoding='utf-8') as f:
            sql_content = f.read()
        
        # Split SQL into individual statements
        statements = [s.strip() for s in sql_content.split(';') if s.strip()]
        
        # Create engine directly
        engine = create_engine(db_url)
        
        print(f"🚀 Connecting to database...")
        with engine.begin() as connection:
            for statement in statements:
                # Python < 3.12 doesn't allow backslash in f-string expression
                display_stmt = statement[:60].replace('\n', ' ')
                print(f"🛰️ Executing: {display_stmt}...")
                connection.execute(text(statement))
            
        print("\n✅ Migration applied successfully!")
        
    except Exception as e:
        print(f"\n❌ Error applying migration: {e}")
        import traceback
        traceback.print_exc()

if __name__ == "__main__":
    apply_migration()
