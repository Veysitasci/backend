# -*- coding: utf-8 -*-
"""
Models Package - Tüm modelleri tek yerden export et
Circular import sorunlarını önler

⚠️ ÖNEMLİ: Modelleri doğrudan model dosyalarından import edin!
Bu dosyadan import yapmak SQLAlchemy mapper çakışmalarına yol açabilir.

Doğru kullanım:
  from backend.models.user import User, UserStats
  from backend.models.event import Event

Yanlış kullanım:
  from backend.models import User, UserStats  # ❌ Mapper çakışması!
"""

# NOT: Modelleri burada import ETMİYORUZ!
# Bu dosya sadece dokümantasyon ve __all__ tanımı için.
# Modelleri doğrudan model dosyalarından import edin.

__all__ = [
    # User
    'User',
    'UserStats',
    # 'UserTasbih',  # Kaldırıldı - user.py'de tanımlı değil
    'UserQada',
    'UserQadaDaily',
    'UserPrayerDaily',
    'Badge',
    'UserBadge',
    
    # Event
    'Event',
    'EventParameter',
    'EventParticipant',
    'Activity',  # Legacy
    'ActivityParticipant',  # Legacy
    
    # Routine
    'Routine',
    'RoutineSession',
    'RoutineContent',
    'RoutineParticipant',
    
    # Hatim
    'Hatim',
    'HatimPart',
    'HatimJoinRequest',
    
    # Guest
    'GuestProfile',
    
    # Content
    'WeeklyTopic',
    'SpecialDay',
    'Newsletter',
    'NewsletterSubscriber',
    
    # Other
    'Contact',
    'Gallery',
    'AdminLog',
    'DiyanetPrayerTime',
    'UserNote',

    # Survey
    'Survey',
    'SurveyResponse',
    'SurveyDismissal',

    # Lock Screen Images
    'LockScreenImage'
]
