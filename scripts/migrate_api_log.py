import sys
import os

# Backend dizinini path'e ekle
sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from app import create_app
from extensions import db
from sqlalchemy import text

def migrate():
    app = create_app()
    with app.app_context():
        print(f"Using database: {app.config['SQLALCHEMY_DATABASE_URI']}")
        try:
            # Check if column exists
            # For PostgreSQL
            check_sql = text("SELECT column_name FROM information_schema.columns WHERE table_name='api_request_log' AND column_name='ip_address'")
            result = db.session.execute(check_sql).fetchone()
            
            if not result:
                print("Adding 'ip_address' column to 'api_request_log' table...")
                alter_sql = text("ALTER TABLE api_request_log ADD COLUMN ip_address VARCHAR(45)")
                db.session.execute(alter_sql)
                db.session.commit()
                print("Successfully added column.")
            else:
                print("Column 'ip_address' already exists.")
                
        except Exception as e:
            print(f"Error during migration: {e}")
            # Try SQLite fallback if PostgreSQL check fails
            try:
                print("Attempting SQLite migration...")
                alter_sql = text("ALTER TABLE api_request_log ADD COLUMN ip_address VARCHAR(45)")
                db.session.execute(alter_sql)
                db.session.commit()
                print("Successfully added column (SQLite).")
            except Exception as e2:
                print(f"SQLite migration also failed: {e2}")

if __name__ == "__main__":
    migrate()
