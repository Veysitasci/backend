#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
🔧 Expand image and poster column sizes for Event table (Direct DB Connection)
"""

import os
import sys
from pathlib import Path
from dotenv import load_dotenv
from sqlalchemy import create_engine, text

# Determine directory
SCRIPTS_DIR = Path(__file__).parent.absolute()
BACKEND_DIR = SCRIPTS_DIR.parent

os.chdir(BACKEND_DIR)

print(f"📂 Backend Directory: {BACKEND_DIR}")
print(f"🐍 Python Working Dir: {os.getcwd()}")
print()

try:
    # Load .env file
    env_path = BACKEND_DIR / '.env'
    print(f"📝 Loading environment from: {env_path}")
    load_dotenv(env_path)
    
    db_url = os.getenv('DATABASE_URL')
    if not db_url:
        raise ValueError("DATABASE_URL not found in .env file")
        
    if db_url.startswith('postgres://'):
        db_url = db_url.replace('postgres://', 'postgresql://', 1)
        
    print(f"🌍 Connecting directly to: {db_url.split('@')[-1] if '@' in db_url else db_url}...")
    engine = create_engine(db_url)
    
    sql_statements = [
        "ALTER TABLE events ALTER COLUMN image TYPE TEXT;",
        "ALTER TABLE events ALTER COLUMN poster TYPE TEXT;"
    ]
    
    print("🔄 Altering events table columns (image, poster) to TYPE TEXT...")
    print("=" * 80)
    
    with engine.connect() as conn:
        for sql in sql_statements:
            print(f"⏳ Executing: {sql}", end=" ", flush=True)
            try:
                conn.execute(text(sql))
                conn.commit()
                print("✅")
            except Exception as e:
                print(f"⚠️  Error: {e}")
                raise e  # Fail fast to avoid InFailedSqlTransaction confusion
                
    print("=" * 80)
    print("✅ Column expansion completed successfully!")

except Exception as e:
    print(f"❌ Error: {e}")
    sys.exit(1)
