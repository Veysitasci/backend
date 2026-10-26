
import os
import sys

# Proje kök dizinini sys.path'e ekle
current_dir = os.path.dirname(os.path.abspath(__file__))
parent_dir = os.path.dirname(current_dir)
if parent_dir not in sys.path:
    sys.path.insert(0, parent_dir)
if current_dir not in sys.path:
    sys.path.insert(0, current_dir)

try:
    from backend.app import create_app
    from backend.extensions import db
    from backend.models.user import User, UserBadge, Badge
except ImportError:
    from app import create_app
    from extensions import db
    from models.user import User, UserBadge, Badge

app = create_app()
with app.app_context():
    api_key = "fikir-9234f196e40f4956505f79f6341aca6a45e41bdb17645097e4ccd48013b1a43c"
    user = User.query.filter_by(api_key=api_key).first()
    if not user:
        print("User not found")
    else:
        print(f"User: {user.username}")
        print(f"Quran Points: {user.quran_points}")
        print(f"Total Reads (Requests): {user.total_reads}")
        
        badges = UserBadge.query.filter_by(user_id=user.id).all()
        print(f"Badges earned: {len(badges)}")
        for ub in badges:
            b = db.session.get(Badge, ub.badge_id)
            print(f" - {b.criteria}: {b.name}")
