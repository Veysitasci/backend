# -*- coding: utf-8 -*-
"""validators.py - Enhanced with security validations"""

import re
from backend.extensions import db
from backend.models.user import Badge, UserBadge
from backend.utils.security import sanitize_email, sanitize_username, sanitize_string, is_safe_sql_input


def is_valid_email(email: str) -> bool:
    """Email doğrulama - Güvenlik için sanitize edilmiş versiyon"""
    try:
        sanitize_email(email)
        return True
    except ValueError:
        return False


def is_strong_password(password: str) -> bool:
    """
    Şifre güçlülük kontrolü
    - Minimum 6 karakter
    - Maksimum 128 karakter
    - Önerilen: Büyük harf, küçük harf, rakam, özel karakter
    """
    if not password or len(password) < 6:
        return False
    
    if len(password) > 128:
        return False
    
    # SQL injection riski kontrolü
    if not is_safe_sql_input(password):
        return False
    
    return True


def is_valid_username(username: str) -> bool:
    """Kullanıcı adı doğrulama"""
    try:
        sanitize_username(username)
        return True
    except ValueError:
        return False


def check_and_assign_badges(user):
    """Kullanıcının istatistiklerine göre rozet verir"""
    # User'ın mevcut rozetlerini manuel query ile al
    user_badges = UserBadge.query.filter_by(user_id=user.id).all()
    earned_badge_ids = [b.badge_id for b in user_badges]

    potential_badges = [
        {
            "criteria": "first_login",
            "name": "Bismillah",
            "icon": "🤲",
            "desc": "Aramıza hoş geldin!",
        },
        {
            "criteria": "streak_3",
            "name": "İstikrarlı",
            "icon": "🔥",
            "desc": "3 gün üst üste ziyaret.",
        },
        {
            "criteria": "streak_7",
            "name": "Haftalık Seri",
            "icon": "📅",
            "desc": "Bir hafta boyunca aralıksız.",
        },
        {
            "criteria": "reads_10",
            "name": "Kuran Talebesi",
            "icon": "📖",
            "desc": "10 cüz/sayfa okudun.",
        },
    ]

    new_badges = []

    for pb in potential_badges:
        badge_def = Badge.query.filter_by(criteria=pb["criteria"]).first()
        if not badge_def:
            badge_def = Badge(
                name=pb["name"],
                icon=pb["icon"],
                description=pb["desc"],
                criteria=pb["criteria"],
            )
            db.session.add(badge_def)
            db.session.commit()

        if badge_def.id in earned_badge_ids:
            continue

        award = False
        if pb["criteria"] == "first_login":
            award = True
        elif pb["criteria"] == "streak_3" and (getattr(user, 'streak_count', 0) or 0) >= 3:
            award = True
        elif pb["criteria"] == "streak_7" and (getattr(user, 'streak_count', 0) or 0) >= 7:
            award = True
        elif pb["criteria"] == "reads_10" and (getattr(user, 'total_reads', 0) or 0) >= 10:
            award = True

        if award:
            new_ub = UserBadge(user_id=user.id, badge_id=badge_def.id)
            db.session.add(new_ub)
            new_badges.append(pb["name"])

    if new_badges:
        db.session.commit()