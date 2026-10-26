import os
import sys

# Projenin kök dizinini sys.path'e ekle (backend klasöründen çalıştırıldığında)
BASE_DIR = os.path.dirname(os.path.abspath(__file__))
PARENT_DIR = os.path.dirname(BASE_DIR)
if PARENT_DIR not in sys.path:
    sys.path.insert(0, PARENT_DIR)

from flask import Flask
from backend.extensions import db
from backend.utils.gamification import seed_quran_badges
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

if __name__ == "__main__":
    app = create_app()
    with app.app_context():
        print("🌱 Seeding Quran API badges...")
        added = seed_quran_badges(db)
        print(f"✅ Seeding complete. {added} new badges added.")
