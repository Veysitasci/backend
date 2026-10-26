import os
import sys
from sqlalchemy import create_engine, text
from dotenv import load_dotenv

# Path setup
BASE_DIR = os.path.dirname(os.path.abspath(__file__))
env_file = os.path.join(BASE_DIR, '.env')
if not os.path.exists(env_file):
    print(f"❌ .env file not found at: {env_file}")
    sys.exit(1)

load_dotenv(env_file)

def reset_user_ai_stats(email):
    """
    Resets AI analysis count and text for a specific user by email.
    """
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
        
        print(f"🚀 Connecting to database to reset stats for: {email}")
        with engine.begin() as connection:
            # First find the user_id
            user_query = text('SELECT id FROM "user" WHERE email = :email')
            result = connection.execute(user_query, {"email": email}).fetchone()
            
            if not result:
                print(f"❌ User with email {email} not found.")
                return
            
            user_id = result[0]
            print(f"👤 Found user_id: {user_id}")
            
            # Reset user_stats
            reset_query = text("""
                UPDATE user_stats 
                SET daily_ai_analysis_count = 0, 
                    last_ai_analysis_text = NULL,
                    last_ai_analysis_date = NULL
                WHERE user_id = :user_id
            """)
            connection.execute(reset_query, {"user_id": user_id})
            
        print(f"✅ AI Analysis stats reset for {email}!")
        
    except Exception as e:
        print(f"❌ Error resetting stats: {e}")

if __name__ == "__main__":
    target_email = "tscvys00@gmail.com"
    reset_user_ai_stats(target_email)
