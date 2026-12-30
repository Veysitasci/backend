#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
Telegram Bot API Routes - Next-Gen Engine
Telegram botu için güvenli, amaca yönelik ve esnek backend rotaları.
- Kullanıcı profil & ayar yönetimi (@telegram_bot_only)
- FİKİR Astronomik ve Geocoding motoru destekli küresel şehir arama
- Dinamik namaz vakitleri (Diyanet & Aladhan/Fikir astronomik hesaplama)
- Kur'an sure & ayet ses akışı (Telegram native sendAudio uyumlu)
- Sure & ayet metin ve meal verileri
"""

from datetime import datetime
import os
import re
import json
import logging
from flask import Blueprint, request, jsonify, send_from_directory, current_app, redirect

try:
    from backend.models.user import User, UserStats
    from backend.extensions import db
    from backend.utils.logger import logger
    from backend.utils.bot_auth import telegram_bot_only
    from backend.services.geocoding_service import GeocodingService
    from backend.services.diyanet_scraper import get_or_fetch_city_prayer_times, _normalize
except ImportError:
    from models.user import User, UserStats
    from extensions import db
    from utils.logger import logger
    from utils.bot_auth import telegram_bot_only
    from services.geocoding_service import GeocodingService
    from services.diyanet_scraper import get_or_fetch_city_prayer_times, _normalize

telegram_bot_bp = Blueprint('telegram_bot', __name__)

BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
AUDIO_DIR = os.path.join(BASE_DIR, 'uploads', 'quran-audio', 'full_audio')
AYET_AUDIO_DIR = os.path.join(BASE_DIR, 'uploads', 'quran-audio', 'timing_audio')

# 114 Sure Temel Bilgisi
SURAHS = {
    1: ("Fâtiha", "الفاتحة", 7, "Mekkî"),
    2: ("Bakara", "البقرة", 286, "Medenî"),
    3: ("Âl-i İmrân", "آل عمران", 200, "Medenî"),
    4: ("Nisâ", "النساء", 176, "Medenî"),
    5: ("Mâide", "المائدة", 120, "Medenî"),
    6: ("En'âm", "الأنعام", 165, "Mekkî"),
    7: ("A'râf", "الأعراف", 206, "Mekkî"),
    8: ("Enfâl", "الأنفال", 75, "Medenî"),
    9: ("Tevbe", "التوبة", 129, "Medenî"),
    10: ("Yûnus", "يونس", 109, "Mekkî"),
    11: ("Hûd", "هود", 123, "Mekkî"),
    12: ("Yûsuf", "يوسف", 111, "Mekkî"),
    13: ("Ra'd", "الرعد", 43, "Medenî"),
    14: ("İbrâhîm", "إبراهيم", 52, "Mekkî"),
    15: ("Hicr", "الحجر", 99, "Mekkî"),
    16: ("Nahl", "النحل", 128, "Mekkî"),
    17: ("İsrâ", "الإسراء", 111, "Mekkî"),
    18: ("Kehf", "الكهف", 110, "Mekkî"),
    19: ("Meryem", "مريم", 98, "Mekkî"),
    20: ("Tâhâ", "طه", 135, "Mekkî"),
    21: ("Enbiyâ", "الأنبياء", 112, "Mekkî"),
    22: ("Hac", "الحج", 78, "Medenî"),
    23: ("Mü'minûn", "المؤمنون", 118, "Mekkî"),
    24: ("Nûr", "النور", 64, "Medenî"),
    25: ("Furkân", "الفرقان", 77, "Mekkî"),
    26: ("Şu'arâ", "الشعراء", 227, "Mekkî"),
    27: ("Neml", "النمل", 93, "Mekkî"),
    28: ("Kasas", "القصص", 88, "Mekkî"),
    29: ("Ankebût", "العنكبوت", 69, "Mekkî"),
    30: ("Rûm", "الروم", 60, "Mekkî"),
    31: ("Lokmân", "لقمان", 34, "Mekkî"),
    32: ("Secde", "السجدة", 30, "Mekkî"),
    33: ("Ahzâb", "الأحزاب", 73, "Medenî"),
    34: ("Sebe'", "سبإ", 54, "Mekkî"),
    35: ("Fâtır", "فاطر", 45, "Mekkî"),
    36: ("Yâsîn", "يس", 83, "Mekkî"),
    37: ("Sâffât", "الصافات", 182, "Mekkî"),
    38: ("Sâd", "ص", 88, "Mekkî"),
    39: ("Zümer", "الزmer", 75, "Mekkî"),
    40: ("Mü'min (Gâfir)", "غافر", 85, "Mekkî"),
    41: ("Fussilet", "فصلت", 54, "Mekkî"),
    42: ("Şûrâ", "الشورى", 53, "Mekkî"),
    43: ("Zuhruf", "الزخرف", 89, "Mekkî"),
    44: ("Duhân", "الدخان", 59, "Mekkî"),
    45: ("Câsiye", "الجاثية", 37, "Mekkî"),
    46: ("Ahkâf", "الأحقاف", 35, "Mekkî"),
    47: ("Muhammed", "محمد", 38, "Medenî"),
    48: ("Fetih", "الفتح", 29, "Medenî"),
    49: ("Hucurât", "الحجرات", 18, "Medenî"),
    50: ("Kâf", "ق", 45, "Mekkî"),
    51: ("Zâriyât", "الذاريات", 60, "Mekkî"),
    52: ("Tûr", "الطور", 49, "Mekkî"),
    53: ("Necm", "النجم", 62, "Mekkî"),
    54: ("Kamer", "القمر", 55, "Mekkî"),
    55: ("Rahmân", "الرحمن", 78, "Medenî"),
    56: ("Vâkı'a", "الواقعة", 96, "Mekkî"),
    57: ("Hadîd", "الحديد", 29, "Medenî"),
    58: ("Mücâdele", "المجادلة", 22, "Medenî"),
    59: ("Haşr", "الحشر", 24, "Medenî"),
    60: ("Mümtehine", "الممتحنة", 13, "Medenî"),
    61: ("Saff", "الصف", 14, "Medenî"),
    62: ("Cuma", "الجمعة", 11, "Medenî"),
    63: ("Münâfikûn", "المنافقون", 11, "Medenî"),
    64: ("Tegâbün", "التغابن", 18, "Medenî"),
    65: ("Talâk", "الطلاق", 12, "Medenî"),
    66: ("Tahrîm", "التحريم", 12, "Medenî"),
    67: ("Mülk", "الملك", 30, "Mekkî"),
    68: ("Kalem", "القلم", 52, "Mekkî"),
    69: ("Hâkka", "الحاقة", 52, "Mekkî"),
    70: ("Me'âric", "المعارج", 44, "Mekkî"),
    71: ("Nûh", "نوح", 28, "Mekkî"),
    72: ("Cin", "الجن", 28, "Mekkî"),
    73: ("Müzzemmil", "المزمل", 20, "Mekkî"),
    74: ("Müddessir", "المدثر", 56, "Mekkî"),
    75: ("Kıyâme", "القيامة", 40, "Mekkî"),
    76: ("İnsân", "الإنسان", 31, "Medenî"),
    77: ("Mürselât", "المرسلات", 50, "Mekkî"),
    78: ("Nebe'", "النبأ", 40, "Mekkî"),
    79: ("Nâzi'ât", "النازعات", 46, "Mekkî"),
    80: ("Abese", "عبس", 42, "Mekkî"),
    81: ("Tekvîr", "التكوير", 29, "Mekkî"),
    82: ("İnfitâr", "الانفطار", 19, "Mekkî"),
    83: ("Mutaffifîn", "المطففين", 36, "Mekkî"),
    84: ("İnşikâk", "الانشقاق", 25, "Mekkî"),
    85: ("Bürûc", "البروج", 22, "Mekkî"),
    86: ("Târık", "الطارق", 17, "Mekkî"),
    87: ("A'lâ", "الأعلى", 19, "Mekkî"),
    88: ("Gâşiye", "الغاشية", 26, "Mekkî"),
    89: ("Fecr", "الفجر", 30, "Mekkî"),
    90: ("Beled", "البلد", 20, "Mekkî"),
    91: ("Şems", "الشمس", 15, "Mekkî"),
    92: ("Leyl", "الليل", 21, "Mekkî"),
    93: ("Duhâ", "الضحى", 11, "Mekkî"),
    94: ("İnşirâh", "الشرح", 8, "Mekkî"),
    95: ("Tîn", "التين", 8, "Mekkî"),
    96: ("Alak", "العلق", 19, "Mekkî"),
    97: ("Kadir", "القدر", 5, "Mekkî"),
    98: ("Beyyine", "البينة", 8, "Medenî"),
    99: ("Zilzâl", "الزلزلة", 8, "Medenî"),
    100: ("Âdiyât", "العاديات", 11, "Mekkî"),
    101: ("Kâri'a", "القارعة", 11, "Mekkî"),
    102: ("Tekâsür", "التكاثر", 8, "Mekkî"),
    103: ("Asr", "العصر", 3, "Mekkî"),
    104: ("Hümeze", "الهمزة", 9, "Mekkî"),
    105: ("Fîl", "الفيل", 5, "Mekkî"),
    106: ("Kureyş", "قريش", 4, "Mekkî"),
    107: ("Mâ'ûn", "الماعون", 7, "Mekkî"),
    108: ("Kevser", "الكوثر", 3, "Mekkî"),
    109: ("Kâfirûn", "الكافرون", 6, "Mekkî"),
    110: ("Nasr", "النصر", 3, "Medenî"),
    111: ("Tebbet", "المسد", 5, "Mekkî"),
    112: ("İhlâs", "الإخلاص", 4, "Mekkî"),
    113: ("Felak", "الفلق", 5, "Mekkî"),
    114: ("Nâs", "الناس", 6, "Mekkî")
}

# Standart 114 Sure İngilizce İsimleri
ENGLISH_SURAHS = {
    1: "Al-Fatihah", 2: "Al-Baqarah", 3: "Ali 'Imran", 4: "An-Nisa", 5: "Al-Ma'idah",
    6: "Al-An'am", 7: "Al-A'raf", 8: "Al-Anfal", 9: "At-Tawbah", 10: "Yunus",
    11: "Hud", 12: "Yusuf", 13: "Ar-Ra'd", 14: "Ibrahim", 15: "Al-Hijr",
    16: "An-Nahl", 17: "Al-Isra", 18: "Al-Kahf", 19: "Maryam", 20: "Taha",
    21: "Al-Anbiya", 22: "Al-Hajj", 23: "Al-Mu'minun", 24: "An-Nur", 25: "Al-Furqan",
    26: "Ash-Shu'ara", 27: "An-Naml", 28: "Al-Qasas", 29: "Al-'Ankabut", 30: "Ar-Rum",
    31: "Luqman", 32: "As-Sajdah", 33: "Al-Ahzab", 34: "Saba", 35: "Fatir",
    36: "Ya-Sin", 37: "As-Saffat", 38: "Sad", 39: "Az-Zumar", 40: "Ghafir",
    41: "Fussilat", 42: "Ash-Shura", 43: "Az-Zukhruf", 44: "Ad-Dukhan", 45: "Al-Jathiyah",
    46: "Al-Ahqaf", 47: "Muhammad", 48: "Al-Fath", 49: "Al-Hujurat", 50: "Qaf",
    51: "Adh-Dhariyat", 52: "At-Tur", 53: "An-Najm", 54: "Al-Qamar", 55: "Ar-Rahman",
    56: "Al-Waqi'ah", 57: "Al-Hadid", 58: "Al-Mujadila", 59: "Al-Hashr", 60: "Al-Mumtahanah",
    61: "As-Saff", 62: "Al-Jumu'ah", 63: "Al-Munafiqun", 64: "At-Taghabun", 65: "At-Talaq",
    66: "At-Tahrim", 67: "Al-Mulk", 68: "Al-Qalam", 69: "Al-Haqqah", 70: "Al-Ma'arij",
    71: "Nuh", 72: "Al-Jinn", 73: "Al-Muzzammil", 74: "Al-Muddaththir", 75: "Al-Qiyamah",
    76: "Al-Insan", 77: "Al-Mursalat", 78: "An-Naba", 79: "An-Nazi'at", 80: "'Abasa",
    81: "At-Takwir", 82: "Al-Infitar", 83: "Al-Mutaffifin", 84: "Al-Inshiqaq", 85: "Al-Buruj",
    86: "At-Tariq", 87: "Al-A'la", 88: "Al-Ghashiyah", 89: "Al-Fajr", 90: "Al-Balad",
    91: "Ash-Shams", 92: "Al-Layl", 93: "Ad-Duha", 94: "Ash-Sharh", 95: "At-Tin",
    96: "Al-'Alaq", 97: "Al-Qadr", 98: "Al-Bayyinah", 99: "Az-Zalzalah", 100: "Al-'Adiyat",
    101: "Al-Qari'ah", 102: "At-Takathur", 103: "Al-'Asr", 104: "Al-Humazah", 105: "Al-Fil",
    106: "Quraysh", 107: "Al-Ma'un", 108: "Al-Kawthar", 109: "Al-Kafirun", 110: "An-Nasr",
    111: "Al-Masad", 112: "Al-Ikhlas", 113: "Al-Falaq", 114: "An-Nas"
}

SURAH_AYAH_COUNTS = [
    7, 286, 200, 176, 120, 165, 206, 75, 129, 109, 123, 111, 43, 52, 99,
    128, 111, 110, 98, 135, 112, 78, 118, 64, 77, 227, 93, 88, 69, 60,
    34, 30, 73, 54, 45, 83, 182, 88, 75, 85, 54, 53, 89, 59, 37, 35,
    38, 29, 18, 45, 60, 49, 62, 55, 78, 96, 29, 22, 24, 13, 14, 11,
    11, 18, 12, 12, 30, 52, 52, 44, 28, 28, 20, 56, 40, 31, 50, 40,
    46, 42, 29, 19, 36, 25, 22, 17, 19, 26, 30, 20, 15, 21, 11, 8,
    8, 19, 5, 8, 8, 11, 11, 8, 3, 9, 5, 4, 7, 3, 6, 3, 5, 4, 5, 6,
]

def _global_ayah_index(sure_no: int, ayet_no: int) -> int:
    """1..6236 aralığında global ayet indeksi döner (CDN URL için)."""
    offset = sum(SURAH_AYAH_COUNTS[: sure_no - 1])
    return offset + ayet_no

def get_surah_display_name(surah_no: int, lang: str = 'tr') -> str:
    """Seçilen dile göre en uygun sure adını döner"""
    info = SURAHS.get(surah_no, (f"{surah_no}. Sure", "", 0, ""))
    if lang == 'ar':
        return info[1] or info[0]
    elif lang in ('en', 'ru', 'fr'):
        return ENGLISH_SURAHS.get(surah_no, info[0])
    return info[0]
# 1. KULLANICI PROFİL VE AYAR YÖNETİMİ
# ============================================================================

@telegram_bot_bp.route('/telegram/profile', methods=['POST'])
@telegram_bot_only
def get_telegram_profile():
    """Telegram botu için detaylı kullanıcı profilini döndürür"""
    try:
        data = request.get_json() or {}
        telegram_id = str(data.get('telegram_id', '')).strip()

        if not telegram_id:
            return jsonify({'success': False, 'message': 'Telegram ID gereklidir.'}), 400

        user = db.session.query(User).filter(User.telegram_id == telegram_id).first()
        if not user:
            return jsonify({'success': False, 'message': 'Bu Telegram hesabına bağlı bir kullanıcı bulunamadı.'}), 404

        user_data = user.to_dict(include_private=False)
        user_data['is_2fa_enabled'] = getattr(user, 'is_2fa_enabled', False)
        perms = dict(user.api_permissions or {})
        
        user_data['api_permissions'] = {
            'telegram_notifications': perms.get('telegram_notifications', True),
            'notify_daily_verse': perms.get('notify_daily_verse', True),
            'notify_prayer_times': perms.get('notify_prayer_times', True),
            'notify_security_alerts': perms.get('notify_security_alerts', True),
            'telegram_2fa_login': perms.get('telegram_2fa_login', user.two_fa_method == 'telegram'),
            'telegram_city': perms.get('telegram_city', 'Elazığ'),
            'telegram_country': perms.get('telegram_country', 'Türkiye'),
            'telegram_lat': perms.get('telegram_lat'),
            'telegram_lon': perms.get('telegram_lon'),
            'prayer_method': perms.get('prayer_method', 13),
            'telegram_lang': perms.get('telegram_lang', 'tr')
        }

        # İstatistikler
        user_stats = UserStats.query.filter_by(user_id=user.id).first()
        if user_stats:
            stats_dict = user_stats.to_dict()
            user_data['stats'] = {
                **stats_dict,
                'streak': user.streak_count or 0,
                'totalReads': user.total_reads or 0,
                'points': (user.total_reads * 10) + (user.streak_count * 5) if user.total_reads else 0
            }
        else:
            user_data['stats'] = {
                'streak': user.streak_count or 0,
                'totalReads': user.total_reads or 0,
                'points': 0
            }

        return jsonify({'success': True, 'user': user_data}), 200

    except Exception as e:
        logger.error(f"[TELEGRAM API] get_telegram_profile error: {e}")
        return jsonify({'success': False, 'message': 'Profil alınamadı.'}), 500


@telegram_bot_bp.route('/telegram/settings/update', methods=['POST'])
@telegram_bot_only
def update_telegram_settings():
    """Telegram kullanıcısının şehir, koordinat, dil ve bildirim tercihlerini günceller"""
    try:
        data = request.get_json() or {}
        telegram_id = str(data.get('telegram_id', '')).strip()

        if not telegram_id:
            return jsonify({'success': False, 'message': 'Telegram ID gereklidir.'}), 400

        user = User.query.filter_by(telegram_id=telegram_id).first()
        if not user:
            return jsonify({'success': False, 'message': 'Kullanıcı bulunamadı.'}), 404

        perms = dict(user.api_permissions or {})
        
        # Bildirim ayarları
        for k in ['telegram_notifications', 'notify_daily_verse', 'notify_prayer_times', 'notify_security_alerts', 'telegram_2fa_login']:
            if k in data:
                perms[k] = bool(data[k])

        # Şehir ve koordinat ayarları
        if 'telegram_city' in data:
            perms['telegram_city'] = str(data['telegram_city']).strip()[:100]
        if 'telegram_country' in data:
            perms['telegram_country'] = str(data['telegram_country']).strip()[:100]
        if 'telegram_lat' in data:
            perms['telegram_lat'] = float(data['telegram_lat']) if data['telegram_lat'] is not None else None
        if 'telegram_lon' in data:
            perms['telegram_lon'] = float(data['telegram_lon']) if data['telegram_lon'] is not None else None
        if 'prayer_method' in data:
            perms['prayer_method'] = int(data['prayer_method'])
        if 'telegram_lang' in data:
            lang_val = str(data['telegram_lang']).strip().lower()[:10]
            if lang_val in ['tr', 'ar', 'en', 'ru', 'fr']:
                perms['telegram_lang'] = lang_val

        user.api_permissions = perms
        db.session.commit()

        return jsonify({'success': True, 'message': 'Ayarlar güncellendi.', 'permissions': perms}), 200

    except Exception as e:
        logger.error(f"[TELEGRAM API] update_telegram_settings error: {e}")
        db.session.rollback()
        return jsonify({'success': False, 'message': 'Ayarlar kaydedilemedi.'}), 500


@telegram_bot_bp.route('/telegram/unlink', methods=['POST'])
@telegram_bot_only
def unlink_telegram_account():
    """Telegram hesabı bağlantısını kes"""
    try:
        data = request.get_json() or {}
        telegram_id = str(data.get('telegram_id', '')).strip()

        if not telegram_id:
            return jsonify({'success': False, 'message': 'Telegram ID gereklidir.'}), 400

        user = User.query.filter_by(telegram_id=telegram_id).first()
        if not user:
            return jsonify({'success': False, 'message': 'Kullanıcı bulunamadı.'}), 404

        user.telegram_id = None
        user.telegram_otp = None
        user.telegram_otp_expires_at = None

        perms = user.api_permissions or {}
        perms.pop('telegram_link_meta', None)
        perms.pop('telegram_link_draft', None)
        user.api_permissions = perms

        db.session.commit()
        return jsonify({'success': True, 'message': 'Bağlantı başarıyla kesildi.'}), 200

    except Exception as e:
        logger.error(f"[TELEGRAM API] unlink_telegram_account error: {e}")
        db.session.rollback()
        return jsonify({'success': False, 'message': 'Bağlantı kesilemedi.'}), 500


# ============================================================================
# 2. FİKİR ASTRONOMİK MOTORU & KÜRESEL ŞEHİR ARAMA
# ============================================================================

@telegram_bot_bp.route('/telegram/prayer/search-city', methods=['GET'])
@telegram_bot_only
def search_city():
    """
    Kullanıcının yazdığı serbest metinle küresel şehir/ilçe araması yapar.
    FİKİR Geocoding & Open-Meteo & Diyanet motorlarından sonuç döndürür.
    Örnek: GET /api/telegram/prayer/search-city?q=Berlin
    """
    try:
        q = request.args.get('q', '').strip()
        lang = request.args.get('lang', 'tr').strip()[:10]
        
        # Enterprise Sanitization (Max length & control characters removal)
        if q:
            q = re.sub(r'[\r\n\t\x00-\x1f]', '', q)[:100]

        if not q:
            # Boş aramada en popüler İslami ve küresel metropolleri dön
            curated = GeocodingService.get_curated_cities(lang=lang)[:12]
            return jsonify({'success': True, 'results': curated, 'total': len(curated)})

        # GeocodingService üzerinden küresel + yerel arama
        results = GeocodingService.search_locations(q, lang=lang, limit=12)

        return jsonify({
            'success': True,
            'query': q,
            'results': results,
            'total': len(results)
        }), 200

    except Exception as e:
        logger.error(f"[TELEGRAM API] search_city error: {e}")
        return jsonify({'success': False, 'message': 'Şehir araması gerçekleştirilemedi.', 'results': []}), 500


@telegram_bot_bp.route('/telegram/prayer/times', methods=['GET'])
@telegram_bot_only
def get_prayer_times():
    """
    Şehir adına veya koordinatlara (lat, lon, method) göre namaz vakitlerini döner.
    Türkiye şehirlerinde Diyanet takvimini, küresel konumlarda Fikir Astronomik/Aladhan motorunu işletir.
    Parametreler:
      - city: 'İstanbul' veya 'Elazığ'
      - lat, lon, method: Koordinat ve İslami hesaplama yöntemi
    """
    try:
        city = request.args.get('city', '').strip()[:100]
        lat = request.args.get('lat', type=float)
        lon = request.args.get('lon', type=float)
        method = request.args.get('method', type=int)

        # Enterprise Coordinate Boundary Validation
        if lat is not None and not (-90.0 <= lat <= 90.0):
            return jsonify({'success': False, 'message': 'Geçersiz enlem (latitude) aralığı (-90 ile +90 arası olmalıdır).'}), 400
        if lon is not None and not (-180.0 <= lon <= 180.0):
            return jsonify({'success': False, 'message': 'Geçersiz boylam (longitude) aralığı (-180 ile +180 arası olmalıdır).'}), 400
        if method is not None and not (1 <= method <= 30):
            method = 3

        today = datetime.now()
        today_str = today.strftime('%d.%m.%Y')

        # 1. Koordinat verilmişse -> FİKİR Astronomik / Aladhan hesaplama motoru
        if lat is not None and lon is not None:
            if not method:
                geo = GeocodingService.reverse_geocode(lat, lon)
                method = geo.get('recommended_method', 3)
            else:
                geo = GeocodingService.reverse_geocode(lat, lon)

            import urllib.request as u_req
            aladhan_url = f"https://api.aladhan.com/v1/calendar?latitude={lat}&longitude={lon}&method={method}&month={today.month}&year={today.year}"
            req = u_req.Request(aladhan_url, headers={'User-Agent': 'FikirIslamicApi/1.0'})
            try:
                with u_req.urlopen(req, timeout=8) as resp:
                    api_data = json.loads(resp.read().decode('utf-8'))
                    day_data = api_data['data'][today.day - 1]
                    timings = day_data.get('timings', {})
                    times = {
                        'imsak': timings.get('Fajr', '').split(' ')[0],
                        'gunes': timings.get('Sunrise', '').split(' ')[0],
                        'ogle': timings.get('Dhuhr', '').split(' ')[0],
                        'ikindi': timings.get('Asr', '').split(' ')[0],
                        'aksam': timings.get('Maghrib', '').split(' ')[0],
                        'yatsi': timings.get('Isha', '').split(' ')[0]
                    }
                    resolved_city = city or geo.get('city') or f"{lat:.2f}, {lon:.2f}"
                    return jsonify({
                        'success': True,
                        'source': 'astronomical',
                        'city': resolved_city,
                        'country': geo.get('country', ''),
                        'flag': geo.get('flag', '🌐'),
                        'date': today_str,
                        'method_id': method,
                        'method_name': GeocodingService.get_method_name(method),
                        'times': times
                    }), 200
            except Exception as ex:
                logger.warning(f"[TELEGRAM API] Aladhan prayer fetch failed for lat={lat}, lon={lon}: {ex}")

        # 2. Şehir adı verilmişse -> Önce Türkiye Diyanet takvimini dene
        if city:
            clean_city = _normalize(city)
            diyanet_times = get_or_fetch_city_prayer_times(clean_city)
            if diyanet_times and isinstance(diyanet_times, dict) and any(k.lower() in diyanet_times for k in ['imsak', 'ogle', 'yatsi']):
                times = {
                    'imsak': diyanet_times.get('imsak') or diyanet_times.get('Imsak'),
                    'gunes': diyanet_times.get('gunes') or diyanet_times.get('Gunes'),
                    'ogle': diyanet_times.get('ogle') or diyanet_times.get('Ogle'),
                    'ikindi': diyanet_times.get('ikindi') or diyanet_times.get('Ikindi'),
                    'aksam': diyanet_times.get('aksam') or diyanet_times.get('Aksam'),
                    'yatsi': diyanet_times.get('yatsi') or diyanet_times.get('Yatsi')
                }
                return jsonify({
                    'success': True,
                    'source': 'diyanet',
                    'city': city.title(),
                    'country': 'Türkiye',
                    'flag': '🇹🇷',
                    'date': today_str,
                    'method_name': 'Diyanet İşleri Başkanlığı (Türkiye)',
                    'times': times
                }), 200

            # Türkiye ili değilse, küresel arama yap ve koordinatlarından hesapla
            geo_matches = GeocodingService.search_locations(city, limit=1)
            if geo_matches:
                match = geo_matches[0]
                m_lat = match['latitude']
                m_lon = match['longitude']
                m_method = match.get('recommended_method', 3)
                import urllib.request as u_req
                aladhan_url = f"https://api.aladhan.com/v1/calendar?latitude={m_lat}&longitude={m_lon}&method={m_method}&month={today.month}&year={today.year}"
                req = u_req.Request(aladhan_url, headers={'User-Agent': 'FikirIslamicApi/1.0'})
                with u_req.urlopen(req, timeout=8) as resp:
                    api_data = json.loads(resp.read().decode('utf-8'))
                    day_data = api_data['data'][today.day - 1]
                    timings = day_data.get('timings', {})
                    times = {
                        'imsak': timings.get('Fajr', '').split(' ')[0],
                        'gunes': timings.get('Sunrise', '').split(' ')[0],
                        'ogle': timings.get('Dhuhr', '').split(' ')[0],
                        'ikindi': timings.get('Asr', '').split(' ')[0],
                        'aksam': timings.get('Maghrib', '').split(' ')[0],
                        'yatsi': timings.get('Isha', '').split(' ')[0]
                    }
                    return jsonify({
                        'success': True,
                        'source': 'astronomical',
                        'city': match.get('name', city.title()),
                        'country': match.get('country', ''),
                        'flag': match.get('flag', '🌐'),
                        'date': today_str,
                        'method_id': m_method,
                        'method_name': GeocodingService.get_method_name(m_method),
                        'times': times
                    }), 200

        return jsonify({'success': False, 'message': f'{city or "Konum"} için namaz vakitleri hesaplanamadı.'}), 404

    except Exception as e:
        logger.error(f"[TELEGRAM API] get_prayer_times error: {e}")
        return jsonify({'success': False, 'message': 'Vakitler hesaplanırken bir hata oluştu.'}), 500


# ============================================================================
# 3. KUR'AN SES SERVİSİ (TELEGRAM NATIVE SEND_AUDIO UYUMLU)
# ============================================================================

@telegram_bot_bp.route('/telegram/audio/surah/<int:surah_no>', methods=['GET'])
def serve_surah_audio(surah_no):
    """
    Belirtilen surenin tam MP3 tilavetini serve eder.
    - TR harici diller veya reciter 'ar.alafasy' için doğrudan CDN'den saf Arapça tilavet yönlendirir
      (Böylece Türkçe seslendirmeli yerel dosya yabancı kullanıcılara gitmez).
    """
    try:
        if surah_no < 1 or surah_no > 114:
            return jsonify({'error': 'Geçersiz sure numarası (1-114)'}), 400

        lang = request.args.get('lang', 'tr').strip().lower()
        reciter = request.args.get('reciter', '').strip()

        # TR harici tüm dillerde veya Arapça istendiğinde CDN Mishary Rashid Alafasy tilaveti ver
        if lang != 'tr' or reciter == 'ar.alafasy':
            cdn_url = f"https://cdn.islamic.network/quran/audio-surah/128/ar.alafasy/{surah_no}.mp3"
            return redirect(cdn_url, code=302)

        filename = f"{surah_no:03d}.mp3"
        file_path = os.path.join(AUDIO_DIR, filename)

        if not os.path.exists(file_path):
            cdn_url = f"https://cdn.islamic.network/quran/audio-surah/128/ar.alafasy/{surah_no}.mp3"
            return redirect(cdn_url, code=302)

        return send_from_directory(
            AUDIO_DIR,
            filename,
            mimetype='audio/mpeg',
            as_attachment=False
        )

    except Exception as e:
        logger.error(f"[TELEGRAM AUDIO] serve_surah_audio error for {surah_no}: {e}")
        return jsonify({'error': 'Ses dosyası sunulamadı.'}), 500


@telegram_bot_bp.route('/telegram/audio/ayah/<int:surah_no>/<int:ayah_no>', methods=['GET'])
def serve_ayah_audio(surah_no, ayah_no):
    """
    Belirli bir ayetin MP3 tilavetini veya seçilen dilde meal sesini serve eder.
    - lang: tr -> tr.vakfi-audio veya yerel
    - lang: en -> en.walk (192kbps)
    - lang: fr -> fr.leclerc (128kbps)
    - lang: ru -> ru.kuliev-audio (128kbps)
    - lang: ar -> ar.alafasy (128kbps) veya yerel timing_audio
    """
    try:
        if surah_no < 1 or surah_no > 114:
            return jsonify({'error': 'Geçersiz sure numarası'}), 400

        lang = request.args.get('lang', '').strip().lower()
        reciter = request.args.get('reciter', '').strip()

        LANG_DEFAULT_RECITERS = {
            'ar': ('ar.alafasy', 128),
            'tr': ('tr.vakfi-audio', 128),
            'en': ('en.walk', 192),
            'fr': ('fr.leclerc', 128),
            'ru': ('ru.kuliev-audio', 128),
            'az': ('az.musayev', 128),
            'bn': ('bn.bengali', 128),
            'es': ('es.garcia', 128),
            'fa': ('fa.hedayatfarfooladvand', 40),
            'id': ('id.indonesian', 128),
            'kk': ('kk.khalifahaltai-audio', 128),
            'ur': ('ur.khan', 64),
            'uz': ('uz.sodik-audio', 128),
            'zh': ('zh.chinese', 128),
        }

        # Eğer saf Arapça isteniyorsa ve yerel dosya varsa sun
        if reciter in ('local', 'ar.local') or (lang == 'ar' and not reciter):
            sure_folder = os.path.join(AYET_AUDIO_DIR, f"{surah_no:03d}")
            filename = f"{ayah_no:03d}.mp3"
            file_path = os.path.join(sure_folder, filename)
            if os.path.exists(file_path):
                return send_from_directory(sure_folder, filename, mimetype='audio/mpeg', as_attachment=False)

        # Hedef reciter ve bitrate belirle
        target_reciter = reciter
        bitrate = 128
        if not target_reciter and lang in LANG_DEFAULT_RECITERS:
            target_reciter, bitrate = LANG_DEFAULT_RECITERS[lang]
        elif target_reciter in ('en.walk',):
            bitrate = 192
        elif target_reciter in ('ru.kuliev-audio-2',):
            bitrate = 320
        elif target_reciter in ('ur.khan', 'ar.saoodshuraym', 'ar.aymanswoaid'):
            bitrate = 64
        elif target_reciter in ('fa.hedayatfarfooladvand',):
            bitrate = 40
        elif not target_reciter:
            target_reciter = 'ar.alafasy'

        global_idx = _global_ayah_index(surah_no, ayah_no)
        cdn_url = f"https://cdn.islamic.network/quran/audio/{bitrate}/{target_reciter}/{global_idx}.mp3"
        return redirect(cdn_url, code=302)

    except Exception as e:
        logger.error(f"[TELEGRAM AUDIO] serve_ayah_audio error for {surah_no}:{ayah_no}: {e}")
        return jsonify({'error': 'Ayet sesi sunulamadı.'}), 500


# ============================================================================
# 4. KUR'AN SURE & AYET VERİLERİ (TELEGRAM İÇİN HAFİF & HIZLI - 48 DİL)
# ============================================================================

DEFAULT_EDITIONS = {
    'am': 'sadiq',
    'ar': 'quran-simple',
    'az': 'musayev',
    'ba': 'mehanovic',
    'ber': 'mensur',
    'bg': 'theophanov',
    'bn': 'bengali',
    'bs': 'korkut',
    'ce': 'magomedov',
    'cs': 'hrbek',
    'de': 'bubenheim',
    'dv': 'divehi',
    'en': 'sahih',
    'es': 'cortes',
    'fa': 'fooladvand',
    'fr': 'hamidullah',
    'ha': 'gumi',
    'hi': 'farooq',
    'id': 'indonesian',
    'it': 'piccardo',
    'ja': 'japanese',
    'ko': 'korean',
    'ku': 'asan',
    'ml': 'abdulhameed',
    'ms': 'basmeih',
    'my': 'ghazi',
    'nl': 'keyzer',
    'no': 'berg',
    'pl': 'bielawskiego',
    'ps': 'abdulwali',
    'pt': 'elhayek',
    'ro': 'grigore',
    'ru': 'kuliev',
    'sd': 'amroti',
    'si': 'naseemismail',
    'so': 'abduh',
    'sq': 'ahmeti',
    'sv': 'bernstrom',
    'sw': 'barwani',
    'ta': 'tamil',
    'tg': 'ayati',
    'th': 'thai',
    'tr': 'diyanet',
    'tt': 'nugman',
    'ug': 'saleh',
    'ur': 'jalandhry',
    'uz': 'sodik',
    'zh': 'majian'
}


@telegram_bot_bp.route('/telegram/quran/surah/<int:surah_no>', methods=['GET'])
@telegram_bot_only
def get_surah_details(surah_no):
    """Surenin temel meta verilerini, ilk ayetlerini ve seçilen dildeki meallerini döner"""
    try:
        if surah_no < 1 or surah_no > 114:
            return jsonify({'success': False, 'message': 'Geçersiz sure numarası (1-114)'}), 400

        lang = request.args.get('lang', 'tr').strip().lower()
        if lang not in DEFAULT_EDITIONS:
            lang = 'tr'

        name_tr, name_ar, verse_count, place = SURAHS.get(surah_no, (f"{surah_no}. Sure", "", 0, ""))

        audio_file = os.path.join(AUDIO_DIR, f"{surah_no:03d}.mp3")
        has_audio = os.path.exists(audio_file)
        audio_size = os.path.getsize(audio_file) if has_audio else 0

        # Backend içinden ayetleri oku (Seçili dilde)
        verses = []
        try:
            try:
                from services.quran_data_service import QuranDataService
            except ImportError:
                from backend.services.quran_data_service import QuranDataService
            qds = QuranDataService(BASE_DIR)
            edition = DEFAULT_EDITIONS.get(lang, 'diyanet')
            surah_data = qds.get_surah(lang, edition, surah_no)
            if surah_data:
                for a in surah_data.get('ayahs', [])[:4]:
                    verses.append({
                        'verse_number': a.get('numberInSurah'),
                        'text': a.get('text', '')
                    })
        except Exception:
            pass

        if not verses and lang == 'tr':
            try:
                try:
                    from routes.fikir_api import _load_diyanet_surah_verses
                except ImportError:
                    from backend.routes.fikir_api import _load_diyanet_surah_verses
                v_data = _load_diyanet_surah_verses(surah_no)
                if v_data:
                    verses = v_data[:4]
            except Exception:
                pass

        return jsonify({
            'success': True,
            'surah': {
                'number': surah_no,
                'name_tr': name_tr,
                'name_ar': name_ar,
                'verse_count': verse_count,
                'place': place,
                'has_audio': has_audio,
                'audio_size_bytes': audio_size,
                'preview_verses': verses,
                'lang': lang
            }
        }), 200

    except Exception as e:
        logger.error(f"[TELEGRAM API] get_surah_details error: {e}")
        return jsonify({'success': False, 'message': 'Sure detayları alınamadı.'}), 500


INSPIRING_VERSES = [
    # (surah_no, ayah_no)
    (1, 1), (1, 2), (1, 5), (1, 6), (1, 7),  # Fâtiha
    (2, 152), (2, 153), (2, 186), (2, 255), (2, 285), (2, 286),  # Bakara
    (3, 8), (3, 26), (3, 103), (3, 139), (3, 159), (3, 173), (3, 191),  # Âl-i İmrân
    (4, 36), (4, 135),  # Nisâ
    (5, 32),  # Mâide
    (6, 59), (6, 162),  # En'âm
    (7, 180), (7, 199), (7, 204),  # A'râf
    (8, 2), (8, 46),  # Enfâl
    (9, 128), (9, 129),  # Tevbe
    (10, 57), (10, 62),  # Yûnus
    (11, 115),  # Hûd
    (12, 18), (12, 64), (12, 86),  # Yûsuf
    (13, 28),  # Ra'd
    (14, 7), (14, 40),  # İbrâhîm
    (16, 90), (16, 125),  # Nahl
    (17, 23), (17, 80), (17, 82),  # İsrâ
    (18, 10), (18, 109), (18, 110),  # Kehf
    (20, 25), (20, 114),  # Tâhâ
    (21, 87), (21, 89),  # Enbiyâ
    (23, 118),  # Mü'minûn
    (24, 35),  # Nûr
    (25, 63), (25, 74),  # Furkân
    (28, 77),  # Kasas
    (29, 45), (29, 69),  # Ankebût
    (30, 21),  # Rûm
    (31, 17), (31, 18),  # Lokmân
    (33, 41), (33, 42), (33, 56),  # Ahzâb
    (39, 53),  # Zümer
    (40, 60),  # Mü'min
    (41, 34),  # Fussilet
    (42, 19), (42, 23),  # Şûrâ
    (49, 10), (49, 13),  # Hucurât
    (50, 16),  # Kâf
    (55, 60),  # Rahmân
    (57, 4),  # Hadîd
    (59, 21), (59, 22), (59, 23), (59, 24),  # Haşr
    (65, 2), (65, 3),  # Talâk
    (67, 1), (67, 2),  # Mülk
    (89, 27), (89, 28),  # Fecr
    (93, 3), (93, 4), (93, 5),  # Duhâ
    (94, 5), (94, 6),  # İnşirâh
    (103, 1), (103, 2), (103, 3),  # Asr
    (112, 1), (112, 2), (112, 3), (112, 4),  # İhlâs
    (113, 1),  # Felak
    (114, 1),  # Nâs
]


def _fetch_verse_payload(surah_no: int, ayah_no: int, lang: str = 'tr'):
    """QuranDataService kullanarak seçilen dilde ayetin Arapça ve meal metnini dinamik çeker"""
    try:
        try:
            from services.quran_data_service import QuranDataService
        except ImportError:
            from backend.services.quran_data_service import QuranDataService
        qds = QuranDataService(BASE_DIR)
    except Exception as e:
        logger.error(f"QuranDataService init error: {e}")
        qds = None

    name_tr, name_ar, _, _ = SURAHS.get(surah_no, (f"{surah_no}. Sure", "", 0, ""))
    arabic_text = ""
    translation_text = ""
    edition = DEFAULT_EDITIONS.get(lang, 'diyanet')

    if qds:
        # 1. Seçilen dilde meal çek
        try:
            t_res = qds.get_ayah(lang, edition, surah_no, ayah_no)
            if t_res and t_res.get('ayah'):
                translation_text = t_res['ayah'].get('text', '')
        except Exception as e:
            logger.debug(f"Translation fetch error for {lang}: {e}")

        # 2. Orijinal Arapça metni çek
        try:
            ar_res = qds.get_ayah('ar', 'quran-simple', surah_no, ayah_no)
            if not ar_res or not (ar_res.get('ayah') or {}).get('text'):
                ar_res = qds.get_ayah('ar', 'uthmani', surah_no, ayah_no)
            if ar_res and ar_res.get('ayah'):
                arabic_text = ar_res['ayah'].get('text', '')
        except Exception as e:
            logger.debug(f"Arabic text fetch error: {e}")

    if not arabic_text and not translation_text:
        arabic_text = name_ar
        translation_text = f"{name_tr} Suresi, {ayah_no}. Ayet"

    sure_folder = os.path.join(AYET_AUDIO_DIR, f"{surah_no:03d}")
    has_audio = os.path.exists(os.path.join(sure_folder, f"{ayah_no:03d}.mp3"))

    return {
        'success': True,
        'surah_no': surah_no,
        'ayah_no': ayah_no,
        'surah_name': get_surah_display_name(surah_no, lang),
        'surah_name_ar': name_ar,
        'arabic_text': arabic_text,
        'translation': translation_text,
        'lang': lang,
        'edition': edition,
        'has_audio': True,
        'audio_url': f"/api/telegram/audio/ayah/{surah_no}/{ayah_no}?lang={lang}"
    }


@telegram_bot_bp.route('/telegram/quran/daily-verse', methods=['GET'])
@telegram_bot_only
def get_daily_verse():
    """
    Günün ayetini veya rastgele bir ayeti seçilen dilde (TR, AR, EN, RU, FR) tamamen dinamik döner.
    Query params:
      - lang: tr, en, ar, ru, fr (varsayılan: tr)
      - mode: 'daily' (güne özel deterministik) veya 'random' (rastgele)
      - full_random: 1/true olursa tüm Kur'an'ın 6236 ayetinden rastgele seçer
    """
    try:
        lang = request.args.get('lang', 'tr').strip().lower()
        if lang not in DEFAULT_EDITIONS:
            lang = 'tr'

        mode = request.args.get('mode', 'daily').strip().lower()
        is_random = mode in ('random', 'rand') or request.args.get('random', '').lower() in ('1', 'true')
        full_random = request.args.get('full_random', '').lower() in ('1', 'true')

        import random

        if full_random:
            s_no = random.randint(1, 114)
            verse_count = SURAHS.get(s_no, (None, None, 7, None))[2]
            a_no = random.randint(1, max(1, verse_count))
        elif is_random:
            s_no, a_no = random.choice(INSPIRING_VERSES)
        else:
            day_of_year = datetime.now().timetuple().tm_yday
            year = datetime.now().year
            idx = (day_of_year + year * 7) % len(INSPIRING_VERSES)
            s_no, a_no = INSPIRING_VERSES[idx]

        payload = _fetch_verse_payload(s_no, a_no, lang=lang)
        payload['mode'] = 'random' if is_random or full_random else 'daily'
        return jsonify(payload), 200

    except Exception as e:
        logger.error(f"[TELEGRAM API] get_daily_verse error: {e}")
        return jsonify({'success': False, 'message': 'Ayet verisi alınamadı.'}), 500


@telegram_bot_bp.route('/telegram/quran/random-verse', methods=['GET'])
@telegram_bot_only
def get_random_verse():
    """
    Seçilen dilde rastgele bir ayet döner (Günün hadisi gibi sürekli yeni ayet keşfi için).
    """
    try:
        lang = request.args.get('lang', 'tr').strip().lower()
        if lang not in DEFAULT_EDITIONS:
            lang = 'tr'

        surah_param = request.args.get('surah')
        try:
            surah = int(surah_param) if surah_param is not None else None
        except (ValueError, TypeError):
            surah = None

        full_random = str(request.args.get('full_random', '')).lower() in ('1', 'true')
        import random

        if surah and 1 <= surah <= 114:
            s_no = surah
            verse_count = SURAHS.get(s_no, (None, None, 7, None))[2]
            a_no = random.randint(1, max(1, verse_count))
        elif full_random:
            s_no = random.randint(1, 114)
            verse_count = SURAHS.get(s_no, (None, None, 7, None))[2]
            a_no = random.randint(1, max(1, verse_count))
        else:
            s_no, a_no = random.choice(INSPIRING_VERSES)

        payload = _fetch_verse_payload(s_no, a_no, lang=lang)
        payload['mode'] = 'random'
        return jsonify(payload), 200

    except Exception as e:
        logger.error(f"[TELEGRAM API] get_random_verse error: {e}")
        return jsonify({'success': False, 'message': 'Rastgele ayet alınamadı.'}), 500

