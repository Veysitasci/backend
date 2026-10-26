# -*- coding: utf-8 -*-
"""jwt_helper.py"""

import os
from datetime import datetime, timedelta, timezone

import jwt

SECRET_KEY = os.environ.get('SECRET_KEY', 'dev-secret-key')
def create_jwt_token(user_id: int, token_type: str, expires_hours: int = 24) -> str:
    payload = {
        "exp": datetime.now(timezone.utc) + timedelta(hours=expires_hours),
        "iat": datetime.now(timezone.utc),
        "sub": str(user_id),
        "type": token_type,
    }
    return jwt.encode(payload, SECRET_KEY, algorithm="HS256")


def format_turkish_date(date_obj, include_day=True):
    """Tarihi Türkçe formatta döndür - UTF-8 encoding ile"""
    turkish_months = {
        1: 'Ocak', 2: 'Şubat', 3: 'Mart', 4: 'Nisan',
        5: 'Mayıs', 6: 'Haziran', 7: 'Temmuz', 8: 'Ağustos',
        9: 'Eylül', 10: 'Ekim', 11: 'Kasım', 12: 'Aralık'
    }
    
    turkish_days = {
        0: 'Pazartesi', 1: 'Salı', 2: 'Çarşamba', 3: 'Perşembe',
        4: 'Cuma', 5: 'Cumartesi', 6: 'Pazar'
    }
    
    day = date_obj.day
    month = turkish_months[date_obj.month]
    year = date_obj.year
    
    if include_day:
        weekday = turkish_days[date_obj.weekday()]
        return f"{day} {month} {year}, {weekday}"
    else:
        return f"{day} {month} {year}"
