import os
import sys

# Projenin kök dizinini sys.path'e ekle (backend klasöründen çalıştırıldığında)
BASE_DIR = os.path.dirname(os.path.abspath(__file__))
PARENT_DIR = os.path.dirname(BASE_DIR)
if PARENT_DIR not in sys.path:
    sys.path.insert(0, PARENT_DIR)

from flask import Flask
from backend.extensions import db
from backend.models.user import User, Badge, UserBadge, UserStats
from backend.utils.gamification import award_badge, award_quran_points, seed_quran_badges
from dotenv import load_dotenv

# Load env variables
BASE_DIR = os.path.dirname(os.path.abspath(__file__))
env_file = os.path.join(BASE_DIR, '.env')
load_dotenv(env_file)

def create_app():
    app = Flask(__name__)
    db_url = os.getenv('DATABASE_URL')
    if db_url and db_url.startswith('postgres://'):
        db_url = db_url.replace('postgres://', 'postgresql://', 1)
    app.config['SQLALCHEMY_DATABASE_URI'] = db_url
    app.config['SQLALCHEMY_TRACK_MODIFICATIONS'] = False
    db.init_app(app)
    return app

def sync_gamification():
    app = create_app()
    with app.app_context():
        print("🌱 1. Ensuring all badges are seeded...")
        seed_quran_badges(db)
        
        print("🔍 2. Scanning users for missing rewards...")
        users = User.query.order_by(User.id.asc()).all()
        total_users = len(users)
        
        welcome_count = 0
        early_bird_count = 0
        point_fix_count = 0
        
        for index, user in enumerate(users):
            # A. Welcome Badge
            # check if they have 'welcome' badge
            badge_welcome = Badge.query.filter_by(criteria='welcome').first()
            if badge_welcome:
                existing = UserBadge.query.filter_by(user_id=user.id, badge_id=badge_welcome.id).first()
                if not existing:
                    # Award welcome badge (this also adds 50 points)
                    award_badge(user, 'welcome', db)
                    welcome_count += 1
            
            # B. Early Bird Badge (First 100 users)
            if index < 100:
                badge_early = Badge.query.filter_by(criteria='early_bird').first()
                if badge_early:
                    existing_early = UserBadge.query.filter_by(user_id=user.id, badge_id=badge_early.id).first()
                    if not existing_early:
                        award_badge(user, 'early_bird', db)
                        early_bird_count += 1
            
            # C. Initial Points Check
            # If user has 0 points, give them the 100 registration points
            if (user.quran_points or 0) < 100:
                # Add points to reach at least 150 (100 welcome + 50 from welcome badge)
                diff = 150 - (user.quran_points or 0)
                if diff > 0:
                    award_quran_points(user, diff, db)
                    point_fix_count += 1
            
            if index % 50 == 0 and index > 0:
                print(f"   Processed {index}/{total_users} users...")
                db.session.commit()
        
        db.session.commit()
        print("\n✨ Sync Complete!")
        print(f"   - Welcome badges awarded: {welcome_count}")
        print(f"   - Early Bird badges awarded: {early_bird_count}")
        print(f"   - User point balances updated: {point_fix_count}")

if __name__ == "__main__":
    sync_gamification()
