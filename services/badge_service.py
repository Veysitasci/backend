# -*- coding: utf-8 -*-
"""badge_service.py"""
import logging
from backend.extensions import db
from backend.models.user import User, UserStats, Badge, UserBadge

logger = logging.getLogger(__name__)
def seed_badges():
    """Veritabanında rozet tanımları yoksa oluşturur"""
    try:
        # Rozet Tanımları
        badges = [
            {
                "criteria": "first_login",
                "name": "Bismillah",
                "icon": "🤲",
                "description": "Aramıza hoş geldin!",
            },
            {
                "criteria": "streak_3",
                "name": "İstikrarlı",
                "icon": "🔥",
                "description": "3 gün üst üste ziyaret.",
            },
            {
                "criteria": "streak_7",
                "name": "Haftalık Seri",
                "icon": "📅",
                "description": "Bir hafta boyunca aralıksız.",
            },
            {
                "criteria": "reads_10",
                "name": "Kuran Talebesi",
                "icon": "📖",
                "description": "10 cüz/sayfa okudun.",
            },
        ]

        added_count = 0
        for b in badges:
            exists = Badge.query.filter_by(criteria=b["criteria"]).first()
            if not exists:
                new_badge = Badge(
                    name=b["name"],
                    icon=b["icon"],
                    description=b["description"],
                    criteria=b["criteria"],
                )
                db.session.add(new_badge)
                added_count += 1

        if added_count > 0:
            db.session.commit()
            pass
    except Exception as e:
        pass
        db.session.rollback()
