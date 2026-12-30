#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
FIKIR Quran Portal - Next-Gen Telegram Bot Engine
Sayfa düğmeleri siteye (PORTAL_URL), veri istekleri backend'e (API_BASE_URL) gider.
Telegram WebApp (In-App Modal) desteği ile tüm web sayfaları doğrudan Telegram içinde açılır.
"""

import os
import sys
import json
import time
import hmac
import hashlib
import re
import threading
import urllib.request
import urllib.parse
import urllib.error
from datetime import datetime

# Windows terminal UTF-8 encoding desteği
if sys.platform == 'win32':
    try:
        import io
        sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding='utf-8', errors='replace', line_buffering=True)
        sys.stderr = io.TextIOWrapper(sys.stderr.buffer, encoding='utf-8', errors='replace', line_buffering=True)
    except AttributeError:
        pass

SCRIPT_DIR = os.path.dirname(os.path.abspath(__file__))
BACKEND_DIR = os.path.dirname(SCRIPT_DIR)
if SCRIPT_DIR not in sys.path:
    sys.path.insert(0, SCRIPT_DIR)
from telegram_bot_texts import LABELS, apply_profile
sys.path.insert(0, BACKEND_DIR)

ENV_FILE = os.path.join(BACKEND_DIR, '.env')
if os.path.exists(ENV_FILE):
    try:
        with open(ENV_FILE, 'r', encoding='utf-8') as f:
            for line in f:
                line = line.strip()
                if line and not line.startswith('#') and '=' in line:
                    k, v = line.split('=', 1)
                    k = k.strip()
                    v = v.split('#', 1)[0].strip()
                    if k not in os.environ:
                        os.environ[k] = v
    except Exception as e:
        print(f"[ENV] .env okuma hatası: {e}")

BOT_TOKEN = os.getenv('TELEGRAM_BOT_TOKEN')
MASTER_API_TOKEN = os.getenv('MASTER_API_TOKEN')
# Backend üçünü de kabul eder (utils/bot_auth.py); ayrı bir anahtar yoksa botun kendi anahtarı yeter
BOT_INTERNAL_SECRET = os.getenv('TELEGRAM_BOT_INTERNAL_SECRET') or MASTER_API_TOKEN or BOT_TOKEN
APP_SECRET_KEY = os.getenv('APP_SECRET_KEY', '').strip()

if not BOT_TOKEN:
    print("[ERROR] TELEGRAM_BOT_TOKEN ortam değişkeni tanımlı değil! Lütfen .env dosyasını kontrol edin.")
    raise SystemExit(1)

# Bot backend ile aynı makinede çalışır; kapı numarası gunicorn.conf.py ile aynı değişkenden gelir
API_BASE_URL = (os.getenv('BACKEND_INTERNAL_URL') or f"http://127.0.0.1:{os.getenv('PORT', '5000')}").rstrip('/')
BACKEND_PUBLIC_URL = (os.getenv('RENDER_EXTERNAL_URL') or 'https://backend-ayqe.onrender.com').rstrip('/')
PORTAL_URL = (os.getenv('PORTAL_URL') or 'https://api.dolunaydigital.com').strip().rstrip('/')
TELEGRAM_API_URL = f"https://api.telegram.org/bot{BOT_TOKEN}"
BROWSER_USER_AGENT = "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36"

# 114 Sure Bilgisi (Numara -> Türkçe Ad, Arapça Ad, Ayet Sayısı, Mekki/Medeni)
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
    23: ("Mü'minûn", "المؤmonûn", 118, "Mekkî"),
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
    64: ("Teğâbün", "التغابن", 18, "Medenî"),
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
    78: ("Nebe'", "النبإ", 40, "Mekkî"),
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
    114: ("Nâs", "الناس", 6, "Mekkî"),
}

# 114 Sure İngilizce İsimleri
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

print(f"===========================================================")
print(f"🤖 FIKIR Quran Telegram Bot - Next-Gen Engine Başlatılıyor")
print(f"🔑 Kimlik Doğrulama: Yapılandırıldı")
print(f"🌐 Portal URL: {PORTAL_URL}")
print(f"📱 WebApp Modal Desteği: Aktif")
print(f"===========================================================")


def md_escape(text):
    """Markdown v1 formatı için özel karakterleri escape eder"""
    if not text:
        return ""
    for ch in ('_', '*', '`', '['):
        text = str(text).replace(ch, f'\\{ch}')
    return text


def generate_app_token(device_id="telegram-bot"):
    if not APP_SECRET_KEY:
        return "telegram-bot:0:none"
    timestamp = str(int(time.time() * 1000))  # utils/app_token.py milisaniye bekler
    signature_input = f"{device_id}:{timestamp}:{os.getenv('APP_VERSION', '1.1.0')}"
    return f"{device_id}:{timestamp}:{hmac.new(APP_SECRET_KEY.encode('utf-8'), signature_input.encode('utf-8'), hashlib.sha256).hexdigest()}"


def tg_request(method, data=None, timeout=35):
    url = f"{TELEGRAM_API_URL}/{method}"
    headers = {"Content-Type": "application/json", "User-Agent": BROWSER_USER_AGENT}
    body = json.dumps(data).encode('utf-8') if data else None
    req = urllib.request.Request(url, data=body, headers=headers, method="POST" if body else "GET")
    try:
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            return json.loads(resp.read().decode('utf-8'))
    except urllib.error.HTTPError as e:
        err = e.read().decode('utf-8', errors='ignore')
        print(f"[TG ERROR] {method} HTTP {e.code}: {err}")
        try:
            return json.loads(err)  # "ok": false ve açıklaması; çağıranlar ok alanına bakar
        except ValueError:
            return None
    except Exception as e:
        print(f"[TG ERROR] {method} Hata: {e}")
        return None


def backend_api(endpoint, method="POST", data=None):
    urls_to_try = [
        f"{API_BASE_URL}{endpoint}",
        f"{BACKEND_PUBLIC_URL}{endpoint}"
    ]
    app_token = generate_app_token()
    headers = {
        "Content-Type": "application/json",
        "User-Agent": BROWSER_USER_AGENT,
        "X-Bot-Secret": BOT_INTERNAL_SECRET or MASTER_API_TOKEN or "",
        "X-Fikir-Token": MASTER_API_TOKEN or "",
        "X-App-Client": "FIKIR-Telegram-Bot",
        "X-App-Token": app_token,
        "Authorization": f"Bearer {MASTER_API_TOKEN or ''}"
    }
    body = json.dumps(data).encode('utf-8') if data else None

    for target_url in urls_to_try:
        try:
            req = urllib.request.Request(target_url, data=body, headers=headers, method=method)
            with urllib.request.urlopen(req, timeout=10) as resp:
                return json.loads(resp.read().decode('utf-8'))
        except urllib.error.HTTPError as e:
            err_data = e.read().decode('utf-8', errors='ignore')
            try:
                return json.loads(err_data)
            except Exception:
                return {"success": False, "message": f"HTTP {e.code}: {err_data[:120]}"}
        except Exception:
            continue

    return {"success": False, "message": "Backend sunucusuna ulaşılamadı."}



def send_msg(chat_id, text, reply_markup=None, parse_mode="Markdown"):
    payload = {
        "chat_id": chat_id,
        "text": text,
        "parse_mode": parse_mode,
        "disable_web_page_preview": True
    }
    if reply_markup:
        payload["reply_markup"] = reply_markup
    res = tg_request("sendMessage", payload, timeout=10)
    if res and not res.get("ok") and "can't parse" in (res.get("description") or ""):
        payload.pop("parse_mode")  # biçim bozuksa mesaj kaybolmasın, düz yazı gitsin
        res = tg_request("sendMessage", payload, timeout=10)
    return res


def btn(text, data=None, url=None):
    """Sade buton: data bot içi işlem, url Telegram içinde açılan site sayfası"""
    return {"text": text, "web_app": {"url": url}} if url else {"text": text, "callback_data": data}


def keyboard(*rows):
    return {"inline_keyboard": [row for row in rows if row]}


def edit_or_send_msg(chat_id, text, reply_markup=None, parse_mode="Markdown", message_id=None):
    """
    Kullanıcı arayüzünü sohbeti kirletmeden aynı mesaj üstünde günceller (in-place message editing).
    message_id verilmişse editMessageText çağırır; mesaj yoksa veya düzenlenemezse send_msg'e döner.
    """
    if message_id:
        payload = {
            "chat_id": chat_id,
            "message_id": message_id,
            "text": text,
            "parse_mode": parse_mode,
            "disable_web_page_preview": True
        }
        if reply_markup:
            payload["reply_markup"] = reply_markup
        res = tg_request("editMessageText", payload, timeout=10)
        if res and res.get("ok"):
            return res
        err_desc = ((res or {}).get("description") or "").lower()
        if "message is not modified" in err_desc:
            return res
    return send_msg(chat_id, text, reply_markup, parse_mode)


# ============================================================================
# ÇOKLU DİL (48 DİL) & KALICI KULLANICI TERCİHLERİ
# ============================================================================

SUPPORTED_LANGUAGES = {
    # 1. Popüler & Yaygın Diller
    "tr": {"label": "Türkçe 🇹🇷", "flag": "🇹🇷", "name": "Türkçe", "edition": "diyanet", "hadith_lang": "tr"},
    "ar": {"label": "العربية 🇸🇦", "flag": "🇸🇦", "name": "العربية", "edition": "quran-simple", "hadith_lang": "ar"},
    "en": {"label": "English 🇬🇧", "flag": "🇬🇧", "name": "English", "edition": "sahih", "hadith_lang": "en"},
    "de": {"label": "Deutsch 🇩🇪", "flag": "🇩🇪", "name": "Deutsch", "edition": "bubenheim", "hadith_lang": "de"},
    "es": {"label": "Español 🇪🇸", "flag": "🇪🇸", "name": "Español", "edition": "cortes", "hadith_lang": "es"},
    "fr": {"label": "Français 🇫🇷", "flag": "🇫🇷", "name": "Français", "edition": "hamidullah", "hadith_lang": "fr"},
    "ru": {"label": "Русский 🇷🇺", "flag": "🇷🇺", "name": "Русский", "edition": "kuliev", "hadith_lang": "ru"},
    "az": {"label": "Azərbaycan 🇦🇿", "flag": "🇦🇿", "name": "Azərbaycan", "edition": "musayev", "hadith_lang": "az"},
    "id": {"label": "Bahasa Indonesia 🇮🇩", "flag": "🇮🇩", "name": "Indonesia", "edition": "indonesian", "hadith_lang": "id"},
    "uz": {"label": "Oʻzbekcha 🇺🇿", "flag": "🇺🇿", "name": "Oʻzbek", "edition": "sodik", "hadith_lang": "uz"},
    "ur": {"label": "اردو 🇵🇰", "flag": "🇵🇰", "name": "Urdu", "edition": "jalandhry", "hadith_lang": "ur"},
    "fa": {"label": "فارسی 🇮🇷", "flag": "🇮🇷", "name": "Farsi", "edition": "fooladvand", "hadith_lang": "fa"},
    "bs": {"label": "Bosanski 🇧🇦", "flag": "🇧🇦", "name": "Bosanski", "edition": "korkut", "hadith_lang": "bs"},
    "it": {"label": "Italiano 🇮🇹", "flag": "🇮🇹", "name": "Italiano", "edition": "piccardo", "hadith_lang": "it"},
    "nl": {"label": "Nederlands 🇳🇱", "flag": "🇳🇱", "name": "Nederlands", "edition": "keyzer", "hadith_lang": "nl"},
    "pt": {"label": "Português 🇵🇹", "flag": "🇵🇹", "name": "Português", "edition": "elhayek", "hadith_lang": "pt"},
    "zh": {"label": "中文 🇨🇳", "flag": "🇨🇳", "name": "Chinese", "edition": "majian", "hadith_lang": "zh"},
    "hi": {"label": "हिन्दी 🇮🇳", "flag": "🇮🇳", "name": "Hindi", "edition": "farooq", "hadith_lang": "hi"},
    "bn": {"label": "বাংলা 🇧🇩", "flag": "🇧🇩", "name": "Bengali", "edition": "bengali", "hadith_lang": "bn"},
    "ms": {"label": "Bahasa Melayu 🇲🇾", "flag": "🇲🇾", "name": "Melayu", "edition": "basmeih", "hadith_lang": "ms"},
    "ku": {"label": "Kurdî 🇹🇷", "flag": "🇹🇷", "name": "Kurdî", "edition": "asan", "hadith_lang": "ku"},
    "sq": {"label": "Shqip 🇦🇱", "flag": "🇦🇱", "name": "Shqip", "edition": "ahmeti", "hadith_lang": "sq"},
    "sv": {"label": "Svenska 🇸🇪", "flag": "🇸🇪", "name": "Svenska", "edition": "bernstrom", "hadith_lang": "sv"},
    "no": {"label": "Norsk 🇳🇴", "flag": "🇳🇴", "name": "Norsk", "edition": "berg", "hadith_lang": "no"},
    "pl": {"label": "Polski 🇵🇱", "flag": "🇵🇱", "name": "Polski", "edition": "bielawskiego", "hadith_lang": "pl"},
    "ro": {"label": "Română 🇷🇴", "flag": "🇷🇴", "name": "Română", "edition": "grigore", "hadith_lang": "ro"},
    "bg": {"label": "Български 🇧🇬", "flag": "🇧🇬", "name": "Bulgarian", "edition": "theophanov", "hadith_lang": "bg"},
    "cs": {"label": "Čeština 🇨🇿", "flag": "🇨🇿", "name": "Czech", "edition": "hrbek", "hadith_lang": "cs"},
    "sw": {"label": "Kiswahili 🇹🇿", "flag": "🇹🇿", "name": "Kiswahili", "edition": "barwani", "hadith_lang": "sw"},
    "ha": {"label": "Hausa 🇳🇬", "flag": "🇳🇬", "name": "Hausa", "edition": "gumi", "hadith_lang": "ha"},
    "so": {"label": "Soomaali 🇸🇴", "flag": "🇸🇴", "name": "Somali", "edition": "abduh", "hadith_lang": "so"},
    "ja": {"label": "日本語 🇯🇵", "flag": "🇯🇵", "name": "Japanese", "edition": "japanese", "hadith_lang": "ja"},
    "ko": {"label": "한국어 🇰🇷", "flag": "🇰🇷", "name": "Korean", "edition": "korean", "hadith_lang": "ko"},
    "th": {"label": "ภาษาไทย 🇹🇭", "flag": "🇹🇭", "name": "Thai", "edition": "thai", "hadith_lang": "th"},
    "ta": {"label": "தமிழ் 🇮🇳", "flag": "🇮🇳", "name": "Tamil", "edition": "tamil", "hadith_lang": "ta"},
    "ml": {"label": "മലയാളം 🇮🇳", "flag": "🇮🇳", "name": "Malayalam", "edition": "abdulhameed", "hadith_lang": "ml"},
    "my": {"label": "မြန်မာ 🇲🇲", "flag": "🇲🇲", "name": "Burmese", "edition": "ghazi", "hadith_lang": "my"},
    "tg": {"label": "Тоҷикӣ 🇹🇯", "flag": "🇹🇯", "name": "Tajik", "edition": "ayati", "hadith_lang": "tg"},
    "ug": {"label": "ئۇيغۇرچە 🇨🇳", "flag": "🇨🇳", "name": "Uyghur", "edition": "saleh", "hadith_lang": "ug"},
    "tt": {"label": "Татар 🇷🇺", "flag": "🇷🇺", "name": "Tatar", "edition": "nugman", "hadith_lang": "tt"},
    "sd": {"label": "سنڌي 🇵🇰", "flag": "🇵🇰", "name": "Sindhi", "edition": "amroti", "hadith_lang": "sd"},
    "si": {"label": "සිංහල 🇱🇰", "flag": "🇱🇰", "name": "Sinhala", "edition": "naseemismail", "hadith_lang": "si"},
    "ps": {"label": "پښتو 🇦🇫", "flag": "🇦🇫", "name": "Pashto", "edition": "abdulwali", "hadith_lang": "ps"},
    "am": {"label": "አማርኛ 🇪🇹", "flag": "🇪🇹", "name": "Amharic", "edition": "sadiq", "hadith_lang": "am"},
    "ba": {"label": "Башҡорт 🇷🇺", "flag": "🇷🇺", "name": "Bashkir", "edition": "mehanovic", "hadith_lang": "ba"},
    "ber": {"label": "Tamazight 🇩🇿", "flag": "🇩🇿", "name": "Tamazight", "edition": "mensur", "hadith_lang": "ber"},
    "ce": {"label": "Нохчийн 🇷🇺", "flag": "🇷🇺", "name": "Chechen", "edition": "magomedov", "hadith_lang": "ce"},
    "dv": {"label": "ދިވެހި 🇲🇻", "flag": "🇲🇻", "name": "Dhivehi", "edition": "divehi", "hadith_lang": "dv"}
}

I18N = {
    "tr": {
        "bot_title": "FİKİR KURAN ASİSTANI",
        "welcome_title": "FİKİR KURAN ASİSTANI",
        "welcome_user": "Hoş Geldiniz",
        "prayers_title": "NAMAZ VAKİTLERİ",
        "location": "Konum",
        "date": "Tarih",
        "method": "Hesaplama Metodu",
        "times": {
            "imsak": "İmsak", "gunes": "Güneş", "ogle": "Öğle",
            "ikindi": "İkindi", "aksam": "Akşam", "yatsi": "Yatsı"
        },
        "astronomy_notice": "FİKİR Astronomik Hesaplama Motoru tüm dünya şehirlerini ve köylerini destekler.",
        "hadith_title": "GÜNÜN HADİSİ",
        "another_hadith": "🎲 Başka Hadis",
        "another_verse": "🎲 Başka Ayet",
        "source": "Kaynak",
        "change_city": "🏙️ Şehir Değiştir",
        "daily_verse_btn": "✨ Günün Ayeti",
        "hadith_btn": "📜 Hadis-i Şerif",
        "prayers_btn": "🕌 Namaz Vakitleri",
        "search_surah_btn": "🔍 Sure Ara / Liste",
        "all_surahs": "POPÜLER SURELER",
        "profile_btn": "Profilim ve Güvenlik",
        "my_profile_btn": "👤 Profilim",
        "settings_btn": "⚙️ Ayarlar",
        "lang_btn": "🌐 Dil / Language",
        "main_menu": "🏠 Ana Menü",
        "back_btn": "🔙 Geri",
        "back_to_prayers": "🔙 Vakitlere Dön",
        "back_to_settings": "🔙 Ayarlara Dön",
        "city_menu_title": "NAMAZ VAKTİ KONUM SEÇİMİ",
        "city_menu_desc": "Namaz ve ezan vakitlerinin hesaplanmasını istediğiniz şehri aşağıdaki popüler merkezlerden seçebilir veya dilediğiniz bir şehri/ilçeyi/köyü doğrudan arayabilirsiniz:",
        "search_city_btn": "🔍 Şehir / İlçe / Köy Ara",
        "lang_menu_title": "DİL SEÇİMİ / LANGUAGE SELECTION",
        "lang_menu_desc": "Lütfen asistanınızda, sure meallerinde ve hadislerde kullanılacak dili seçiniz:",
        "current_lang": "Mevcut Dil",
        "lang_menu_footer": "Seçilen dil Kur'an mealleri, hadisler ve arayüz bildirimleriniz için kalıcı olarak geçerli olacaktır.",
        "lang_setting_btn": "Dil Seçimi",
        "start_desc": "Resmi Kuran API Portalımızın akıllı Telegram asistanına bağlandınız.",
        "start_features_title": "Öne Çıkan Özellikler",
        "start_f1": "48 Dil Desteği: Türkçe, Arapça, İngilizce, Rusça, Almanca, İspanyolca, Fransızca, Azerbaycanca ve 48 dünya dilinde meal ve hadisler.",
        "start_f2": "Köy ve Mahalle Desteği: Tüm dünya ve Türkiye'nin en ücra köyleri için astronomik namaz vakitleri.",
        "start_f3": "Telegram İçi Modal: Tüm portal özellikleri Telegram'dan çıkmadan açılır.",
        "start_f4": "Sure, Ayet ve Hadis Okuma: Dilediğiniz dilde anında cebinizde.",
        "start_f5": "Ses Dinleme: Meşhur hafızların MP3 tilavetleri doğrudan sohbette.",
        "start_f6": "Hesap Bağlama ve 2FA: 2FA kodları ve günlük bildirimler.",
        "account_synced": "FİKİR Kuran API hesabınız bu bot ile senkronize durumdadır.",
        "account_status_title": "Hesap ve Güvenlik Durumu",
        "user_lbl": "Kullanıcı",
        "points_streak_lbl": "Puan ve Seri",
        "points_suffix": "Puan",
        "streak_suffix": "Gün Seri",
        "notifications_lbl": "Bildirimler",
        "status_on": "Açık",
        "status_off": "Kapalı",
        "status_active": "Aktif",
        "two_fa_lbl": "İki Faktörlü Doğrulama (2FA)",
        "quick_actions_lbl": "Hızlı İşlemler",
        "quick_actions_desc": "Aşağıdaki menüden tüm özelliklere doğrudan erişebilirsiniz:",
        "link_account_btn": "🔐 Hesabı Bağla",
        "quran_portal_btn": "📱 Kuran Portalı",
        "help_btn": "❓ Yardım",
        "profile_edit_btn": "👤 Profilimi Düzenle",
        "my_stats_btn": "📊 İstatistiklerim",
        "profile_title": "KULLANICI PROFİLİ",
        "personal_info_lbl": "Kişisel Bilgiler",
        "username_lbl": "Kullanıcı Adı",
        "fullname_lbl": "Ad Soyad",
        "email_lbl": "E-Posta",
        "not_specified": "Belirtilmemiş",
        "activity_stats_lbl": "Okuma ve Aktivite İstatistikleri",
        "total_points_lbl": "Toplam Puan",
        "daily_streak_lbl": "Günlük Seri",
        "sec_notify_prefs_lbl": "Güvenlik ve Bildirim Tercihleri",
        "link_date_lbl": "Bağlantı Tarihi",
        "no_linked_account_title": "BAĞLI HESAP BULUNAMADI",
        "no_linked_account_desc": "Bu Telegram hesabı henüz bir Kuran API hesabına eşleştirilmemiştir.\n\nHesabınızı bağlayarak Telegram üzerinden 2FA giriş kodları alabilir ve bildirim tercihlerinizi yönetebilirsiniz.",
        "unlink_btn": "🚪 Hesabı Ayır",
        "unlink_confirm_title": "HESAP BAĞLANTISINI KES",
        "unlink_confirm_desc": "Hesabınızın bot bağlantısını kesmek üzeresiniz. Bu işlem sonrasında bot üzerinden 2FA kodu veya bildirim alamayacaksınız.\n\nOnaylıyor musunuz?",
        "unlink_yes_btn": "❌ Evet, Bağlantıyı Kes",
        "unlink_cancel_btn": "🔙 Vazgeç",
        "unlink_success_title": "HESAP BAĞLANTISI KESİLDİ",
        "unlink_success_desc": "Telegram hesabınızın FİKİR Kuran API portalı bağlantısı başarıyla sonlandırılmıştır.",
        "notify_mgmt_title": "BİLDİRİM VE HATIRLATMA YÖNETİMİ",
        "notify_mgmt_desc": "Aşağıdaki butonlara tıklayarak istediğiniz bildirim kanalını anında açıp kapatabilirsiniz:",
        "notify_general_btn": "Genel Bildirimler",
        "notify_verse_btn": "Günlük Ayet",
        "notify_prayer_btn": "Namaz Hatırlatıcı",
        "notify_security_btn": "Güvenlik Uyarıları",
        "notify_test_btn": "🔔 Test Bildirimi Gönder",
        "settings_sec_title": "GÜVENLİK VE GİRİŞ AYARLARI",
        "settings_2fa_telegram": "Telegram ile 2FA Kodu Alma",
        "settings_sec_alerts": "Yeni Oturum Güvenlik Uyarıları",
        "settings_manage_notify": "🔔 Bildirim Tercihlerini Yönet",
        "settings_rule_note": "2FA aktivasyonu ve kapatılması hesap güvenliğiniz için web portalı üzerinden şifre ile gerçekleştirilir.",
        "prayer_daily_times_lbl": "Günlük Vakitler",
        "prayer_failed_msg": "Belirtilen konum için namaz vakitleri alınamadı.\nLütfen /sehir komutunu kullanarak geçerli bir il, ilçe veya köy seçiniz.",
        "searching_location": "konumu FİKİR Astronomik ve Coğrafi veritabanında taranıyor...",
        "city_search_results_title": "KÜRESEL ARAMA SONUÇLARI",
        "city_search_query_lbl": "Aranan Terim",
        "city_search_select_prompt": "Lütfen namaz vakitlerini almak istediğiniz konumu aşağıdan seçiniz:",
        "city_search_no_results": "konumu için sonuç bulunamadı.\n\nLütfen farklı bir yazım deneyiniz (Örn: Ağrı Taşlıçay Samanyolu, Samsun Bafra, Berlin, Mekke).",
        "city_search_min_len": "⚠️ Lütfen en az 2 karakterden oluşan bir şehir, ilçe veya köy adı giriniz.",
        "surah_info_lbl": "Sure Bilgileri",
        "revelation_place_lbl": "Nüzul Yeri",
        "verse_count_lbl": "Ayet Sayısı",
        "translation_lang_lbl": "Meal Dili",
        "first_verses_lbl": "İlk Ayetler",
        "listen_surah_mp3": "🎧 Sureyi Dinle (MP3)",
        "read_surah_modal": "📖 Sureyi Oku (Modal)",
        "listen_ayah_mp3": "🎧 Ayeti Dinle (MP3)",
        "view_in_surah": "📖 Surede Gör (Modal)",
        "search_results_title": "KURAN MEALİ ARAMA SONUÇLARI",
        "search_word_lbl": "Aranan Kelime",
        "search_total_found": "Toplam Bulunan",
        "search_no_results_title": "SONUÇ BULUNAMADI",
        "search_no_results_desc": "ifadesi için meallerde eşleşen bir ayet bulunamadı. Lütfen farklı bir kelime ile tekrar deneyiniz.",
        "search_searching_msg": "kelimesi meallerde taranıyor, lütfen bekleyiniz...",
        "help_cmd_guide": "KOMUT REHBERİ",
        "help_basic_cmds": "Temel Komutlar",
        "help_audio_note": "Telegram Müzik Çalar: Tüm sure ve ayet sesleri doğrudan Telegram sohbetine atılır, arka planda dinleyebilirsiniz.",
        "audio_preparing": "⏳ *{surah} tilaveti hazırlanıyor ve Telegram'a aktarılıyor...*",
        "audio_failed": "⚠️ *Ses İletilemedi*\n\n`{title}` tilaveti şu anda gönderilemedi. Lütfen biraz sonra tekrar deneyiniz.",
        "listen_translation_btn": "🎧 Türkçe Meal Sesi",
        "listen_arabic_btn": "🕋 Arapça Tilavet",
        "audio_caption_surah": "📖 *{s_no}. {s_name} SURESİ* ({ar_name})\n• Nüzul: {place} • Ayet: {count}\n🎧 _{reciter}_",
        "audio_caption_ayah": "📖 *{s_name} Suresi, {a_no}. Ayet*\n🎧 _{reciter}_"
    },
    "en": {
        "bot_title": "FIKIR QURAN ASSISTANT",
        "welcome_title": "FIKIR QURAN ASSISTANT",
        "welcome_user": "Welcome",
        "prayers_title": "PRAYER TIMES",
        "location": "Location",
        "date": "Date",
        "method": "Calculation Method",
        "times": {
            "imsak": "Fajr", "gunes": "Sunrise", "ogle": "Dhuhr",
            "ikindi": "Asr", "aksam": "Maghrib", "yatsi": "Isha"
        },
        "astronomy_notice": "FIKIR Astronomical Calculation Engine supports all world cities and villages.",
        "hadith_title": "HADITH OF THE DAY",
        "another_hadith": "🎲 Another Hadith",
        "another_verse": "🎲 Another Verse",
        "source": "Source",
        "change_city": "🏙️ Change City",
        "daily_verse_btn": "✨ Daily Verse",
        "hadith_btn": "📜 Hadith",
        "prayers_btn": "🕌 Prayer Times",
        "search_surah_btn": "🔍 Search Surah",
        "all_surahs": "POPULAR SURAHS",
        "profile_btn": "Profile & Security",
        "my_profile_btn": "👤 My Profile",
        "settings_btn": "⚙️ Settings",
        "lang_btn": "🌐 Language / Dil",
        "main_menu": "🏠 Main Menu",
        "back_btn": "🔙 Back",
        "back_to_prayers": "🔙 Back to Prayers",
        "back_to_settings": "🔙 Back to Settings",
        "city_menu_title": "PRAYER TIME LOCATION",
        "city_menu_desc": "Select your location from the popular centers below or search for any city, district, or village worldwide:",
        "search_city_btn": "🔍 Search City / District / Village",
        "lang_menu_title": "LANGUAGE SELECTION",
        "lang_menu_desc": "Please select the language to be used for the assistant, Quran translations, and Hadiths:",
        "current_lang": "Current Language",
        "lang_menu_footer": "The selected language will be permanently saved for all your future Quran, Hadith, and bot interactions.",
        "lang_setting_btn": "Language",
        "start_desc": "You are connected to the smart Telegram assistant of the official Quran API Portal.",
        "start_features_title": "Key Features",
        "start_f1": "48 Languages: Translations and hadiths in 48 languages (Turkish, Arabic, English, German, Spanish, French, Russian, etc.).",
        "start_f2": "Global & Village Precision: Astronomical prayer times for every village and metropolis worldwide.",
        "start_f3": "In-Telegram Modals: Browse portal features without leaving Telegram.",
        "start_f4": "Surahs, Verses & Hadiths: Instant access in your chosen language.",
        "start_f5": "Audio Recitations: High-quality MP3 recitations from renowned Qaris.",
        "start_f6": "Account Linking & 2FA: Secure 2FA login codes and daily notifications.",
        "account_synced": "Your FIKIR Quran API account is synced with this bot.",
        "account_status_title": "Account & Security Status",
        "user_lbl": "User",
        "points_streak_lbl": "Points & Streak",
        "points_suffix": "Pts",
        "streak_suffix": "Days",
        "notifications_lbl": "Notifications",
        "status_on": "On",
        "status_off": "Off",
        "status_active": "Active",
        "two_fa_lbl": "Two-Factor Authentication (2FA)",
        "quick_actions_lbl": "Quick Actions",
        "quick_actions_desc": "Access all features directly using the interactive menu below:",
        "link_account_btn": "🔐 Link Account",
        "quran_portal_btn": "📱 Quran Portal",
        "help_btn": "❓ Help",
        "profile_edit_btn": "👤 Edit Profile",
        "my_stats_btn": "📊 My Stats",
        "profile_title": "USER PROFILE",
        "personal_info_lbl": "Personal Information",
        "username_lbl": "Username",
        "fullname_lbl": "Full Name",
        "email_lbl": "Email",
        "not_specified": "Not specified",
        "activity_stats_lbl": "Reading & Activity Statistics",
        "total_points_lbl": "Total Points",
        "daily_streak_lbl": "Daily Streak",
        "sec_notify_prefs_lbl": "Security & Notification Preferences",
        "link_date_lbl": "Link Date",
        "no_linked_account_title": "NO LINKED ACCOUNT FOUND",
        "no_linked_account_desc": "This Telegram account is not yet linked to a Quran API account. Link your account to receive 2FA codes and customize notification settings.",
        "unlink_btn": "🚪 Unlink Account",
        "unlink_confirm_title": "UNLINK ACCOUNT",
        "unlink_confirm_desc": "You are about to unlink your bot connection. You will no longer receive 2FA codes or notifications.\n\nDo you confirm?",
        "unlink_yes_btn": "❌ Yes, Unlink",
        "unlink_cancel_btn": "🔙 Cancel",
        "unlink_success_title": "ACCOUNT UNLINKED",
        "unlink_success_desc": "Your Telegram account has been disconnected from the FIKIR Quran API portal.",
        "notify_mgmt_title": "NOTIFICATION MANAGEMENT",
        "notify_mgmt_desc": "Use the toggle buttons below to customize your real-time notifications:",
        "notify_general_btn": "General Notifications",
        "notify_verse_btn": "Daily Verse",
        "notify_prayer_btn": "Prayer Times",
        "notify_security_btn": "Security Alerts",
        "notify_test_btn": "🔔 Send Test Notification",
        "settings_sec_title": "SECURITY & LOGIN SETTINGS",
        "settings_2fa_telegram": "Telegram 2FA Codes",
        "settings_sec_alerts": "Login Alerts",
        "settings_manage_notify": "🔔 Manage Notifications",
        "settings_rule_note": "2FA activation and deactivation must be performed with your password on the web portal for security.",
        "prayer_daily_times_lbl": "Daily Times",
        "prayer_failed_msg": "Prayer times could not be retrieved for this location.\nPlease use /city to select a valid location.",
        "searching_location": "location is being queried in FIKIR Astronomical & Geocoding database...",
        "city_search_results_title": "GLOBAL SEARCH RESULTS",
        "city_search_query_lbl": "Searched Query",
        "city_search_select_prompt": "Please select your location from the list below:",
        "city_search_no_results": "No results found for this location.\n\nPlease try a different spelling (e.g., London, Berlin, Mecca, Tokyo).",
        "city_search_min_len": "⚠️ Please enter at least 2 characters for city or village search.",
        "surah_info_lbl": "Surah Information",
        "revelation_place_lbl": "Revelation Place",
        "verse_count_lbl": "Total Verses",
        "translation_lang_lbl": "Translation Language",
        "first_verses_lbl": "First Verses",
        "listen_surah_mp3": "🎧 Listen to Surah (MP3)",
        "read_surah_modal": "📖 Read Surah (Modal)",
        "listen_ayah_mp3": "🎧 Listen to Ayah (MP3)",
        "view_in_surah": "📖 View in Surah (Modal)",
        "search_results_title": "QURAN SEARCH RESULTS",
        "search_word_lbl": "Keyword",
        "search_total_found": "Total Found",
        "search_no_results_title": "NO RESULTS FOUND",
        "search_no_results_desc": "No matching verses found for this query. Please try different keywords.",
        "search_searching_msg": "Searching in translations, please wait...",
        "help_cmd_guide": "COMMAND GUIDE",
        "help_basic_cmds": "Basic Commands",
        "help_audio_note": "Telegram Audio Player: All Surah and Ayah audio recitations stream directly in chat for background playback.",
        "audio_preparing": "⏳ *Preparing audio for {surah} and transferring to Telegram...*",
        "audio_failed": "⚠️ *Audio Not Delivered*\n\n`{title}` could not be sent at this time. Please try again later.",
        "listen_translation_btn": "🎧 English Audio",
        "listen_arabic_btn": "🕋 Arabic Recitation",
        "audio_caption_surah": "📖 *{s_no}. SURAH {s_name}* ({ar_name})\n• Revelation: {place} • Verses: {count}\n🎧 _{reciter}_",
        "audio_caption_ayah": "📖 *Surah {s_name}, Verse {a_no}*\n🎧 _{reciter}_"
    },
    "ar": {
        "bot_title": "مساعد فكر للقرآن الكريم",
        "welcome_title": "مساعد فكر للقرآن الكريم",
        "welcome_user": "مرحباً بك",
        "prayers_title": "مواقيت الصلاة",
        "location": "الموقع",
        "date": "التاريخ",
        "method": "طريقة الحساب",
        "times": {
            "imsak": "الفجر", "gunes": "الشروق", "ogle": "الظهر",
            "ikindi": "العصر", "aksam": "المغرب", "yatsi": "العشاء"
        },
        "astronomy_notice": "محرك فكر الفلكي يدعم جميع مدن وقرى العالم بدقة عالية.",
        "hadith_title": "حديث شريف",
        "another_hadith": "🎲 حديث آخر",
        "another_verse": "🎲 آية أخرى",
        "source": "المصدر",
        "change_city": "🏙️ تغيير المدينة",
        "daily_verse_btn": "✨ آية اليوم",
        "hadith_btn": "📜 حديث شريف",
        "prayers_btn": "🕌 مواقيت الصلاة",
        "search_surah_btn": "🔍 قائمة السور",
        "all_surahs": "السور الكريمة",
        "profile_btn": "الملف الشخصي والأمان",
        "my_profile_btn": "👤 ملفي الشخصي",
        "settings_btn": "⚙️ الإعدادات",
        "lang_btn": "🌐 اللغة / Language",
        "main_menu": "🏠 القائمة الرئيسية",
        "back_btn": "🔙 رجوع",
        "back_to_prayers": "🔙 العودة للمواقيت",
        "back_to_settings": "🔙 العودة للإعدادات",
        "city_menu_title": "تحديد موقع الصلاة",
        "city_menu_desc": "اختر مدينتك من القائمة أدناه أو ابحث عن أي مدينة أو قرية في العالم:",
        "search_city_btn": "🔍 بحث عن مدينة أو قرية",
        "lang_menu_title": "اختيار اللغة",
        "lang_menu_desc": "يرجى اختيار اللغة المفضلة للقرآن الكريم والأحاديث وواجهة البوت:",
        "current_lang": "اللغة الحالية",
        "lang_menu_footer": "سيتم تطبيق اللغة المختارة تلقائياً وحفظها لجميع العمليات.",
        "lang_setting_btn": "اللغة",
        "start_desc": "أهلاً بك في المساعد الذكي لبوابة القرآن الكريم الرسمية.",
        "start_features_title": "الميزات البارزة",
        "start_f1": "دعم 5 لغات: الترجمة والأحاديث بالتركية، العربية، الإنجليزية، الروسية، الفرنسية.",
        "start_f2": "دقة فلكية للمدن والقرى: مواقيت صلاة دقيقة لجميع المدن والقرى حول العالم.",
        "start_f3": "نوافذ منبثقة داخل تيليجرام: تصفح ميزات البوابة بدون مغادرة تيليجرام.",
        "start_f4": "قراءة السور والآيات والأحاديث: وصول فوري بلغتك المفضلة.",
        "start_f5": "استماع صوتي: تلاوات قرآنية عذبة بأصوات كبار القراء مباشرة في المحادثة.",
        "start_f6": "ربط الحساب والمصادقة الثنائية: رموز 2FA وإشعارات يومية.",
        "account_synced": "حسابك في بوابة القرآن متزامن مع هذا البوت.",
        "account_status_title": "حالة الحساب والأمان",
        "user_lbl": "المستخدم",
        "points_streak_lbl": "النقاط والسلسلة",
        "points_suffix": "نقطة",
        "streak_suffix": "يوم",
        "notifications_lbl": "الإشعارات",
        "status_on": "مفعل",
        "status_off": "معطل",
        "status_active": "نشط",
        "two_fa_lbl": "المصادقة الثنائية (2FA)",
        "quick_actions_lbl": "إجراءات سريعة",
        "quick_actions_desc": "يمكنك الوصول لجميع الخدمات من القائمة التفاعلية أدناه:",
        "link_account_btn": "🔐 ربط الحساب",
        "quran_portal_btn": "📱 بوابة القرآن",
        "help_btn": "❓ مساعدة",
        "profile_edit_btn": "👤 تعديل الملف الشخصي",
        "my_stats_btn": "📊 إحصائياتي",
        "profile_title": "الملف الشخصي للمستخدم",
        "personal_info_lbl": "المعلومات الشخصية",
        "username_lbl": "اسم المستخدم",
        "fullname_lbl": "الاسم الكامل",
        "email_lbl": "البريد الإلكتروني",
        "not_specified": "غير محدد",
        "activity_stats_lbl": "إحصائيات القراءة والنشاط",
        "total_points_lbl": "إجمالي النقاط",
        "daily_streak_lbl": "السلسلة اليومية",
        "sec_notify_prefs_lbl": "تفضيلات الأمان والإشعارات",
        "link_date_lbl": "تاريخ الربط",
        "no_linked_account_title": "لم يتم العثور على حساب مرتبط",
        "no_linked_account_desc": "هذا الحساب في تيليجرام غير مرتبط بعد بحساب بوابة القرآن. اربط حسابك لتلقي رموز التحقق 2FA وإدارة الإشعارات.",
        "unlink_btn": "🚪 إلغاء ربط الحساب",
        "unlink_confirm_title": "تأكيد إلغاء الربط",
        "unlink_confirm_desc": "أنت على وشك إلغاء ربط حسابك بالبوت. لن تتمكن بعد ذلك من استلام رموز 2FA أو الإشعارات.\n\nهل أنت متأكد؟",
        "unlink_yes_btn": "❌ نعم، إلغاء الربط",
        "unlink_cancel_btn": "🔙 تراجع",
        "unlink_success_title": "تم إلغاء ربط الحساب",
        "unlink_success_desc": "تم إنهاء اتصال حسابك في تيليجرام ببوابة فكر للقرآن بنجاح.",
        "notify_mgmt_title": "إدارة الإشعارات والتذكيرات",
        "notify_mgmt_desc": "استخدم الأزرار أدناه لتفعيل أو تعطيل التنبيهات الفورية:",
        "notify_general_btn": "الإشعارات العامة",
        "notify_verse_btn": "آية اليوم",
        "notify_prayer_btn": "تذكير مواقيت الصلاة",
        "notify_security_btn": "تنبيهات الأمان",
        "notify_test_btn": "🔔 إرسال إشعار تجريبي",
        "settings_sec_title": "إعدادات الأمان وتسجيل الدخول",
        "settings_2fa_telegram": "رموز 2FA عبر تيليجرام",
        "settings_sec_alerts": "تنبيهات تسجيل الدخول",
        "settings_manage_notify": "🔔 إدارة الإشعارات",
        "settings_rule_note": "تفعيل وإلغاء المصادقة الثنائية يتم عبر الموقع بكلمة المرور حفاظاً على أمان حسابك.",
        "prayer_daily_times_lbl": "المواقيت اليومية",
        "prayer_failed_msg": "تعذر الحصول على مواقيت الصلاة لهذا الموقع.\nيرجى استخدام أمر /sehir لاختيار موقع صالح.",
        "searching_location": "جاري البحث في قاعدة البيانات الفلكية والجغرافية...",
        "city_search_results_title": "نتائج البحث العالمية",
        "city_search_query_lbl": "كلمة البحث",
        "city_search_select_prompt": "يرجى اختيار الموقع من القائمة أدناه:",
        "city_search_no_results": "لم يتم العثور على نتائج لهذا الموقع.\n\nيرجى تجربة كتابة مختلفة (مثال: مكة، المدينة، إسطنبول، باريس).",
        "city_search_min_len": "⚠️ يرجى إدخال حرفين على الأقل للبحث عن مدينة أو قرية.",
        "surah_info_lbl": "معلومات السورة",
        "revelation_place_lbl": "مكان النزول",
        "verse_count_lbl": "عدد الآيات",
        "translation_lang_lbl": "لغة الترجمة",
        "first_verses_lbl": "الآيات الأولى",
        "listen_surah_mp3": "🎧 استماع للسورة (MP3)",
        "read_surah_modal": "📖 قراءة السورة (نافذة)",
        "listen_ayah_mp3": "🎧 استماع للآية (MP3)",
        "view_in_surah": "📖 عرض في السورة",
        "search_results_title": "نتائج البحث في القرآن الكريم",
        "search_word_lbl": "الكلمة المبحوث عنها",
        "search_total_found": "إجمالي النتائج",
        "search_no_results_title": "لا توجد نتائج",
        "search_no_results_desc": "لم يتم العثور على آيات مطابقة لهذه الكلمة. يرجى تجربة كلمات أخرى.",
        "search_searching_msg": "جاري البحث في المعاني، يرجى الانتظار...",
        "help_cmd_guide": "دليل الأوامر",
        "help_basic_cmds": "الأوامر الأساسية",
        "help_audio_note": "مشغل صوتيات تيليجرام: يتم إرسال التلاوات مباشرة للمحادثة لتعمل في الخلفية.",
        "audio_preparing": "⏳ *جاري تحضير صوت {surah} ونقله إلى تيليجرام...*",
        "audio_failed": "⚠️ *تعذر إرسال الصوت*\n\nتعذر إرسال `{title}` حالياً. يرجى المحاولة لاحقاً.",
        "listen_translation_btn": "🎧 تلاوة صوتية",
        "listen_arabic_btn": "🕋 تلاوة عربية",
        "audio_caption_surah": "📖 *{s_no}. سورة {s_name}* ({ar_name})\n• مكان النزول: {place} • عدد الآيات: {count}\n🎧 _{reciter}_",
        "audio_caption_ayah": "📖 *سورة {s_name}، الآية {a_no}*\n🎧 _{reciter}_"
    },
    "ru": {
        "bot_title": "ПОМОЩНИК ПО КОРАНУ FIKIR",
        "welcome_title": "ПОМОЩНИК ПО КОРАНУ FIKIR",
        "welcome_user": "Добро пожаловать",
        "prayers_title": "ВРЕМЯ НАМАЗА",
        "location": "Местоположение",
        "date": "Дата",
        "method": "Метод расчета",
        "times": {
            "imsak": "Фаджр", "gunes": "Восход", "ogle": "Зухр",
            "ikindi": "Аср", "aksam": "Магриб", "yatsi": "Иша"
        },
        "astronomy_notice": "Астрономический двигатель FIKIR поддерживает все города и села мира.",
        "hadith_title": "ХАДИС ДНЯ",
        "another_hadith": "🎲 Другой хадис",
        "another_verse": "🎲 Другой аят",
        "source": "Источник",
        "change_city": "🏙️ Изменить город",
        "daily_verse_btn": "✨ Аят дня",
        "hadith_btn": "📜 Хадис",
        "prayers_btn": "🕌 Время намаза",
        "search_surah_btn": "🔍 Поиск суры",
        "all_surahs": "ПОПУЛЯРНЫЕ СУРЫ",
        "profile_btn": "Профиль и Безопасность",
        "my_profile_btn": "👤 Мой профиль",
        "settings_btn": "⚙️ Настройки",
        "lang_btn": "🌐 Язык / Language",
        "main_menu": "🏠 Главное меню",
        "back_btn": "🔙 Назад",
        "back_to_prayers": "🔙 Назад к намазу",
        "back_to_settings": "🔙 Назад в настройки",
        "city_menu_title": "ВЫБОР МЕСТОПОЛОЖЕНИЯ",
        "city_menu_desc": "Выберите ваш город из популярных центров или найдите любой город/село:",
        "search_city_btn": "🔍 Поиск города / села",
        "lang_menu_title": "ВЫБОР ЯЗЫКА",
        "lang_menu_desc": "Пожалуйста, выберите язык для переводов Корана, хадисов и интерфейса:",
        "current_lang": "Текущий язык",
        "lang_menu_footer": "Выбранный язык будет автоматически сохранен для всех запросов.",
        "lang_setting_btn": "Язык",
        "start_desc": "Вы подключились к умному Telegram-ассистенту официального Портала Корана.",
        "start_features_title": "Основные возможности",
        "start_f1": "5 языков: переводы и хадисы на турецком, арабском, английском, русском и французском.",
        "start_f2": "Точность для сел и городов: астрономическое время намаза для любого населенного пункта мира.",
        "start_f3": "Окна внутри Telegram: используйте портал, не выходя из мессенджера.",
        "start_f4": "Суры, аяты и хадисы: мгновенный доступ на выбранном вами языке.",
        "start_f5": "Аудиочтение: красивые MP3-записи известных чтецов прямо в чате.",
        "start_f6": "Привязка аккаунта и 2FA: коды подтверждения и ежедневные уведомления.",
        "account_synced": "Ваш аккаунт Портала Корана синхронизирован с этим ботом.",
        "account_status_title": "Статус аккаунта и безопасность",
        "user_lbl": "Пользователь",
        "points_streak_lbl": "Баллы и Серия",
        "points_suffix": "баллов",
        "streak_suffix": "дней",
        "notifications_lbl": "Уведомления",
        "status_on": "Вкл",
        "status_off": "Выкл",
        "status_active": "Активен",
        "two_fa_lbl": "Двухфакторная аутентификация (2FA)",
        "quick_actions_lbl": "Быстрые действия",
        "quick_actions_desc": "Используйте интерактивное меню ниже для быстрого доступа ко всем функциям:",
        "link_account_btn": "🔐 Привязать аккаунт",
        "quran_portal_btn": "📱 Портал Корана",
        "help_btn": "❓ Помощь",
        "profile_edit_btn": "👤 Редактировать профиль",
        "my_stats_btn": "📊 Моя статистика",
        "profile_title": "ПРОФИЛЬ ПОЛЬЗОВАТЕЛЯ",
        "personal_info_lbl": "Личные данные",
        "username_lbl": "Имя пользователя",
        "fullname_lbl": "ФИО",
        "email_lbl": "Эл. почта",
        "not_specified": "Не указано",
        "activity_stats_lbl": "Статистика чтения и активности",
        "total_points_lbl": "Всего баллов",
        "daily_streak_lbl": "Дней подряд",
        "sec_notify_prefs_lbl": "Безопасность и уведомления",
        "link_date_lbl": "Дата привязки",
        "no_linked_account_title": "АККАУНТ НЕ НАЙДЕН",
        "no_linked_account_desc": "Этот Telegram-аккаунт еще не привязан к профилю Портала Корана. Привяжите его для получения кодов 2FA и настройки уведомлений.",
        "unlink_btn": "🚪 Отвязать аккаунт",
        "unlink_confirm_title": "ОТВЯЗКА АККАУНТА",
        "unlink_confirm_desc": "Вы собираетесь отвязать бота. Вы больше не сможете получать коды 2FA и уведомления.\n\nПодтверждаете?",
        "unlink_yes_btn": "❌ Да, отвязать",
        "unlink_cancel_btn": "🔙 Отмена",
        "unlink_success_title": "АККАУНТ ОТВЯЗАН",
        "unlink_success_desc": "Связь вашего Telegram-аккаунта с порталом Корана успешно прекращена.",
        "notify_mgmt_title": "УПРАВЛЕНИЕ УВЕДОМЛЕНИЯМИ",
        "notify_mgmt_desc": "Используйте кнопки ниже для переключения каналов уведомлений:",
        "notify_general_btn": "Общие уведомления",
        "notify_verse_btn": "Аят дня",
        "notify_prayer_btn": "Напоминание о намазе",
        "notify_security_btn": "Оповещения безопасности",
        "notify_test_btn": "🔔 Отправить тестовое уведомление",
        "settings_sec_title": "НАСТРОЙКИ БЕЗОПАСНОСТИ И ВХОДА",
        "settings_2fa_telegram": "Коды 2FA в Telegram",
        "settings_sec_alerts": "Оповещения о входе",
        "settings_manage_notify": "🔔 Настройка уведомлений",
        "settings_rule_note": "Включение и отключение 2FA выполняется на сайте с паролем ради безопасности вашего аккаунта.",
        "prayer_daily_times_lbl": "Расписание на сегодня",
        "prayer_failed_msg": "Не удалось получить время намаза для этой локации.\nПожалуйста, используйте /city для выбора города.",
        "searching_location": "поиск в астрономической и географической базе данных FIKIR...",
        "city_search_results_title": "РЕЗУЛЬТАТЫ ПОИСКА",
        "city_search_query_lbl": "Запрос",
        "city_search_select_prompt": "Пожалуйста, выберите нужную локацию из списка ниже:",
        "city_search_no_results": "Ничего не найдено.\n\nПопробуйте написать иначе (например: Москва, Казань, Берлин, Мекка).",
        "city_search_min_len": "⚠️ Введите не менее 2 символов для поиска города или села.",
        "surah_info_lbl": "Информация о суре",
        "revelation_place_lbl": "Место ниспослания",
        "verse_count_lbl": "Количество аятов",
        "translation_lang_lbl": "Язык перевода",
        "first_verses_lbl": "Первые аяты",
        "listen_surah_mp3": "🎧 Слушать суру (MP3)",
        "read_surah_modal": "📖 Читать суру (Окно)",
        "listen_ayah_mp3": "🎧 Слушать аят (MP3)",
        "view_in_surah": "📖 Смотреть в суре",
        "search_results_title": "РЕЗУЛЬТАТЫ ПОИСКА ПО КОРАНУ",
        "search_word_lbl": "Искомое слово",
        "search_total_found": "Всего найдено",
        "search_no_results_title": "НИЧЕГО НЕ НАЙДЕНО",
        "search_no_results_desc": "По вашему запросу аятов не найдено. Попробуйте использовать другие слова.",
        "search_searching_msg": "Идет поиск по переводам, пожалуйста, подождите...",
        "help_cmd_guide": "СПРАВОЧНИК КОМАНД",
        "help_basic_cmds": "Основные команды",
        "help_audio_note": "Аудиоплеер Telegram: все записи воспроизводятся прямо в чате и работают в фоновом режиме.",
        "audio_preparing": "⏳ *Подготовка аудио {surah} и отправка в Telegram...*",
        "audio_failed": "⚠️ *Аудио не доставлено*\n\nНе удалось отправить `{title}`. Попробуйте еще раз позже.",
        "listen_translation_btn": "🎧 Аудио перевод",
        "listen_arabic_btn": "🕋 Арабское чтение",
        "audio_caption_surah": "📖 *{s_no}. СУРА {s_name}* ({ar_name})\n• Ниспослание: {place} • Аятов: {count}\n🎧 _{reciter}_",
        "audio_caption_ayah": "📖 *Сура {s_name}, Аят {a_no}*\n🎧 _{reciter}_"
    },
    "fr": {
        "bot_title": "ASSISTANT CORAN FIKIR",
        "welcome_title": "ASSISTANT DU CORAN FIKIR",
        "welcome_user": "Bienvenue",
        "prayers_title": "HEURES DE PRIÈRE",
        "location": "Emplacement",
        "date": "Date",
        "method": "Méthode de calcul",
        "times": {
            "imsak": "Fajr", "gunes": "Lever", "ogle": "Dhuhr",
            "ikindi": "Asr", "aksam": "Maghrib", "yatsi": "Isha"
        },
        "astronomy_notice": "Le moteur astronomique FIKIR prend en charge toutes les villes et villages du monde.",
        "hadith_title": "HADITH DU JOUR",
        "another_hadith": "🎲 Autre Hadith",
        "another_verse": "🎲 Autre verset",
        "source": "Source",
        "change_city": "🏙️ Changer de ville",
        "daily_verse_btn": "✨ Verset du jour",
        "hadith_btn": "📜 Hadith",
        "prayers_btn": "🕌 Heures de prière",
        "search_surah_btn": "🔍 Liste des sourates",
        "all_surahs": "SOURATES POPULAIRES",
        "profile_btn": "Mon Profil & Sécurité",
        "my_profile_btn": "👤 Mon profil",
        "settings_btn": "⚙️ Paramètres",
        "lang_btn": "🌐 Langue / Language",
        "main_menu": "🏠 Menu principal",
        "back_btn": "🔙 Retour",
        "back_to_prayers": "🔙 Retour aux prières",
        "back_to_settings": "🔙 Retour aux paramètres",
        "city_menu_title": "CHOIX DU LIEU DE PRIÈRE",
        "city_menu_desc": "Sélectionnez votre ville ci-dessous ou recherchez n'importe quelle localité dans le monde :",
        "search_city_btn": "🔍 Rechercher ville / village",
        "lang_menu_title": "CHOIX DE LA LANGUE",
        "lang_menu_desc": "Veuillez choisir la langue pour le Coran, les hadiths et le bot :",
        "current_lang": "Langue actuelle",
        "lang_menu_footer": "La langue choisie sera automatiquement conservée pour vos futures recherches.",
        "lang_setting_btn": "Langue",
        "start_desc": "Vous êtes connecté à l'assistant intelligent du portail officiel du Coran.",
        "start_features_title": "Fonctionnalités principales",
        "start_f1": "5 langues : traductions et hadiths en turc, arabe, anglais, russe et français.",
        "start_f2": "Précision mondiale : horaires astronomiques pour chaque ville et village du monde.",
        "start_f3": "Modales dans Telegram : accédez au portail sans quitter Telegram.",
        "start_f4": "Lecture de sourates, versets et hadiths : accès immédiat dans votre langue.",
        "start_f5": "Écoute audio : récitations MP3 de grands récitateurs directement dans le chat.",
        "start_f6": "Liaison de compte & 2FA : codes 2FA et notifications quotidiennes.",
        "account_synced": "Votre compte portail Coran est synchronisé avec ce bot.",
        "account_status_title": "Statut du compte et sécurité",
        "user_lbl": "Utilisateur",
        "points_streak_lbl": "Points et Série",
        "points_suffix": "Pts",
        "streak_suffix": "Jours",
        "notifications_lbl": "Notifications",
        "status_on": "Actif",
        "status_off": "Désactivé",
        "status_active": "Actif",
        "two_fa_lbl": "Authentification à deux facteurs (2FA)",
        "quick_actions_lbl": "Actions rapides",
        "quick_actions_desc": "Accédez directement à toutes les fonctionnalités via le menu interactif ci-dessous :",
        "link_account_btn": "🔐 Lier mon compte",
        "quran_portal_btn": "📱 Portail du Coran",
        "help_btn": "❓ Aide",
        "profile_edit_btn": "👤 Modifier mon profil",
        "my_stats_btn": "📊 Mes statistiques",
        "profile_title": "PROFIL UTILISATEUR",
        "personal_info_lbl": "Informations personnelles",
        "username_lbl": "Nom d'utilisateur",
        "fullname_lbl": "Nom complet",
        "email_lbl": "E-mail",
        "not_specified": "Non spécifié",
        "activity_stats_lbl": "Statistiques de lecture et d'activité",
        "total_points_lbl": "Points totaux",
        "daily_streak_lbl": "Série quotidienne",
        "sec_notify_prefs_lbl": "Préférences de sécurité et notifications",
        "link_date_lbl": "Date de liaison",
        "no_linked_account_title": "AUCUN COMPTE LIÉ TROUVÉ",
        "no_linked_account_desc": "Ce compte Telegram n'est pas encore associé à un compte du Portail Coran. Liez votre compte pour recevoir les codes 2FA et gérer vos notifications.",
        "unlink_btn": "🚪 Déconnecter le compte",
        "unlink_confirm_title": "DÉCONNEXION DU COMPTE",
        "unlink_confirm_desc": "Vous êtes sur le point de dissocier votre compte du bot. Vous ne recevrez plus de codes 2FA ni d'alertes.\n\nConfirmez-vous ?",
        "unlink_yes_btn": "❌ Oui, déconnecter",
        "unlink_cancel_btn": "🔙 Annuler",
        "unlink_success_title": "COMPTE DISSOCIÉ",
        "unlink_success_desc": "Votre compte Telegram a été déconnecté avec succès du portail Coran.",
        "notify_mgmt_title": "GESTION DES NOTIFICATIONS",
        "notify_mgmt_desc": "Utilisez les boutons ci-dessous pour activer ou désactiver vos notifications :",
        "notify_general_btn": "Notifications générales",
        "notify_verse_btn": "Verset du jour",
        "notify_prayer_btn": "Rappel des prières",
        "notify_security_btn": "Alertes de sécurité",
        "notify_test_btn": "🔔 Envoyer une notification test",
        "settings_sec_title": "SÉCURITÉ ET CONNEXION",
        "settings_2fa_telegram": "Codes 2FA via Telegram",
        "settings_sec_alerts": "Alertes de connexion",
        "settings_manage_notify": "🔔 Gérer les notifications",
        "settings_rule_note": "L'activation et la désactivation du 2FA s'effectuent sur le portail web avec mot de passe pour des raisons de sécurité.",
        "prayer_daily_times_lbl": "Horaires du jour",
        "prayer_failed_msg": "Impossible d'obtenir les horaires de prière pour ce lieu.\nVeuillez utiliser /sehir pour choisir une ville valide.",
        "searching_location": "recherche dans la base astronomique et géographique FIKIR...",
        "city_search_results_title": "RÉSULTATS DE RECHERCHE MONDIALE",
        "city_search_query_lbl": "Recherche",
        "city_search_select_prompt": "Veuillez sélectionner votre emplacement dans la liste ci-dessous :",
        "city_search_no_results": "Aucun résultat trouvé pour ce lieu.\n\nEssayez une autre orthographe (ex. Paris, Londres, Berlin, La Mecque).",
        "city_search_min_len": "⚠️ Veuillez entrer au moins 2 caractères pour rechercher une ville ou un village.",
        "surah_info_lbl": "Informations sur la sourate",
        "revelation_place_lbl": "Lieu de révélation",
        "verse_count_lbl": "Nombre de versets",
        "translation_lang_lbl": "Langue de traduction",
        "first_verses_lbl": "Premiers versets",
        "listen_surah_mp3": "🎧 Écouter la sourate (MP3)",
        "read_surah_modal": "📖 Lire la sourate (Modale)",
        "listen_ayah_mp3": "🎧 Écouter le verset (MP3)",
        "view_in_surah": "📖 Voir dans la sourate",
        "search_results_title": "RÉSULTATS DE RECHERCHE DANS LE CORAN",
        "search_word_lbl": "Mot recherché",
        "search_total_found": "Total trouvé",
        "search_no_results_title": "AUCUN RÉSULTAT TROUVÉ",
        "search_no_results_desc": "Aucun verset correspondant trouvé. Veuillez essayer d'autres mots-clés.",
        "search_searching_msg": "Recherche dans les traductions en cours, veuillez patienter...",
        "help_cmd_guide": "GUIDE DES COMMANDES",
        "help_basic_cmds": "Commandes de base",
        "help_audio_note": "Lecteur audio Telegram : tous les fichiers audio sont envoyés directement dans le chat pour une lecture en arrière-plan.",
        "audio_preparing": "⏳ *Préparation de l'audio pour {surah} et envoi sur Telegram...*",
        "audio_failed": "⚠️ *Audio non transmis*\n\n`{title}` n'a pas pu être envoyé. Veuillez réessayer plus tard.",
        "listen_translation_btn": "🎧 Traduction audio",
        "listen_arabic_btn": "🕋 Récitation arabe",
        "audio_caption_surah": "📖 *{s_no}. SOURATE {s_name}* ({ar_name})\n• Révélation: {place} • Versets: {count}\n🎧 _{reciter}_",
        "audio_caption_ayah": "📖 *Sourate {s_name}, Verset {a_no}*\n🎧 _{reciter}_"
    }
}


class I18nManager(dict):
    """
    Tüm 48 dil için güvenli ve dinamik I18N yöneticisi.
    Bir dil tam tanımlanmamışsa önce 'en' (İngilizce), sonra 'tr' (Türkçe) fallback uygular.
    Hiçbir zaman KeyError fırlatmaz.
    """
    def __init__(self, data):
        super().__init__(data)
        self._data = data

    def get(self, lang, default=None):
        base_tr = self._data.get("tr", {})
        fallback_en = self._data.get("en", base_tr)
        if not lang or lang not in self._data:
            res = dict(base_tr)
            res.update(fallback_en)
            return res
        res = dict(base_tr)
        res.update(fallback_en)
        res.update(self._data[lang])
        return res

    def __getitem__(self, lang):
        return self.get(lang)


for _lang, _labels in LABELS.items():
    I18N[_lang].update(_labels)

I18N = I18nManager(I18N)


def texts(chat_id):
    return I18N.get(get_user_lang(chat_id), I18N["tr"])

# Yerel kalıcı kullanıcı tercihleri (bot restart olsa bile kaybolmaz)
SETTINGS_FILE = os.path.join(BACKEND_DIR, 'data', 'telegram_user_settings.json')
USER_SETTINGS_CACHE = {}

def _load_user_settings():
    global USER_SETTINGS_CACHE
    try:
        if os.path.exists(SETTINGS_FILE):
            with open(SETTINGS_FILE, 'r', encoding='utf-8') as f:
                USER_SETTINGS_CACHE = json.load(f)
    except Exception as e:
        print(f"[SETTINGS] Load error: {e}")

def _save_user_settings():
    try:
        os.makedirs(os.path.dirname(SETTINGS_FILE), exist_ok=True)
        with open(SETTINGS_FILE, 'w', encoding='utf-8') as f:
            json.dump(USER_SETTINGS_CACHE, f, ensure_ascii=False, indent=2)
    except Exception as e:
        print(f"[SETTINGS] Save error: {e}")

_load_user_settings()

def get_user_lang(chat_id):
    c_str = str(chat_id)
    cached = USER_SETTINGS_CACHE.get(c_str, {}).get("lang")
    if cached and cached in SUPPORTED_LANGUAGES:
        return cached
    p = backend_api("/api/telegram/profile", "POST", {"telegram_id": c_str})
    if p.get("success"):
        backend_lang = (p.get("user") or {}).get("api_permissions", {}).get("telegram_lang")
        if backend_lang and backend_lang in SUPPORTED_LANGUAGES:
            USER_SETTINGS_CACHE.setdefault(c_str, {})["lang"] = backend_lang
            _save_user_settings()
            return backend_lang
    return "tr"

def set_user_lang(chat_id, lang):
    if lang not in SUPPORTED_LANGUAGES:
        lang = "tr"
    c_str = str(chat_id)
    USER_SETTINGS_CACHE.setdefault(c_str, {})["lang"] = lang
    _save_user_settings()
    backend_api("/api/telegram/settings/update", "POST", {
        "telegram_id": c_str,
        "telegram_lang": lang
    })
    return lang

def set_user_city(chat_id, city_name, country_name="", lat=None, lon=None, method_id=13):
    c_str = str(chat_id)
    USER_SETTINGS_CACHE.setdefault(c_str, {})
    USER_SETTINGS_CACHE[c_str].update({
        "city": city_name,
        "country": country_name,
        "lat": lat,
        "lon": lon,
        "method": method_id
    })
    _save_user_settings()
    backend_api("/api/telegram/settings/update", "POST", {
        "telegram_id": c_str,
        "telegram_city": city_name,
        "telegram_country": country_name,
        "telegram_lat": lat,
        "telegram_lon": lon,
        "prayer_method": method_id
    })


# ============================================================================
# NATIVE SES (SEND_AUDIO) VE KÜRESEL ARAMA YARDIMCILARI
# ============================================================================

AUDIO_CACHE = {}          # cache_key -> Telegram file_id
USER_STATE = {}           # chat_id -> state ("WAITING_CITY_SEARCH" vb.)
CITY_SEARCH_CACHE = {}    # chat_id -> list of searched locations


def send_chat_action(chat_id, action="upload_document"):
    """Kullanıcıya sohbet durumu bildirimi gönderir ('typing', 'upload_document' vb.)"""
    return tg_request("sendChatAction", {"chat_id": chat_id, "action": action}, timeout=5)


def upload_file_to_telegram(method, file_path, field_name, extra_params=None, timeout=120, content_type="audio/mpeg"):
    """
    Standart kütüphane ile Telegram Bot API'ye multipart/form-data dosya yükler.
    Ek kütüphane bağımlılığı olmadan temiz ve hızlı çalışır.
    """
    import uuid
    boundary = f"----WebKitFormBoundary{uuid.uuid4().hex}"
    body = bytearray()

    if extra_params:
        for k, v in extra_params.items():
            if v is not None:
                body.extend(f"--{boundary}\r\n".encode('utf-8'))
                body.extend(f'Content-Disposition: form-data; name="{k}"\r\n\r\n'.encode('utf-8'))
                body.extend(f"{v}\r\n".encode('utf-8'))

    filename = os.path.basename(file_path)
    body.extend(f"--{boundary}\r\n".encode('utf-8'))
    body.extend(f'Content-Disposition: form-data; name="{field_name}"; filename="{filename}"\r\n'.encode('utf-8'))
    body.extend(f"Content-Type: {content_type}\r\n\r\n".encode('utf-8'))

    try:
        with open(file_path, "rb") as f:
            body.extend(f.read())
        body.extend(b"\r\n")
        body.extend(f"--{boundary}--\r\n".encode('utf-8'))

        url = f"{TELEGRAM_API_URL}/{method}"
        headers = {
            "Content-Type": f"multipart/form-data; boundary={boundary}",
            "User-Agent": BROWSER_USER_AGENT
        }
        req = urllib.request.Request(url, data=bytes(body), headers=headers, method="POST")
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            return json.loads(resp.read().decode('utf-8'))
    except Exception as e:
        print(f"[TG UPLOAD ERROR] {method} {file_path}: {e}")
        return None


def play_audio(chat_id, cache_key, file_path_local, stream_url_fallback, title, performer, caption):
    """
    Telegram kullanıcısına doğrudan sohbet penceresinde çalınabilir MP3 ses dosyası gönderir.
    1. Önce AUDIO_CACHE'de file_id var mı bakar (anlık gönderim, 0 MB bant genişliği).
    2. Yerel dosya varsa ve boyutu 50MB altındaysa multipart upload yapar.
    3. 50MB üzerindeyse veya dosya yoksa streaming URL ile Telegram'a çektirir.
    """
    # 1. file_id önbellek kontrolü (Süper hızlı iletim)
    cached_id = AUDIO_CACHE.get(cache_key)
    if cached_id:
        send_chat_action(chat_id, "upload_document")
        res = tg_request("sendAudio", {
            "chat_id": chat_id,
            "audio": cached_id,
            "title": title,
            "performer": performer,
            "caption": caption
        })
        if res and res.get("ok"):
            return True

    send_chat_action(chat_id, "upload_document")

    # 2. Yerel dosya upload kontrolü (Telegram Bot API limiti: 50MB)
    if file_path_local and os.path.exists(file_path_local):
        file_size = os.path.getsize(file_path_local)
        if file_size < 49 * 1024 * 1024:
            res = upload_file_to_telegram(
                "sendAudio",
                file_path_local,
                "audio",
                extra_params={
                    "chat_id": str(chat_id),
                    "title": title,
                    "performer": performer,
                    "caption": caption
                },
                timeout=120
            )
            if res and res.get("ok"):
                result_audio = res.get("result", {}).get("audio", {})
                file_id = result_audio.get("file_id")
                if file_id:
                    AUDIO_CACHE[cache_key] = file_id
                return True

    # 3. URL ile Telegram'a çektirme (50MB+ veya uzaktan akış)
    res = tg_request("sendAudio", {
        "chat_id": chat_id,
        "audio": stream_url_fallback,
        "title": title,
        "performer": performer,
        "caption": caption
    }, timeout=45)
    if res and res.get("ok"):
        file_id = res.get("result", {}).get("audio", {}).get("file_id")
        if file_id:
            AUDIO_CACHE[cache_key] = file_id
        return True

    user_lang = get_user_lang(chat_id)
    t = I18N.get(user_lang, I18N["tr"])
    failed_msg = t.get('audio_failed', "⚠️ *Ses İletilemedi*\n\n`{title}` tilaveti şu anda gönderilemedi.").format(title=title)
    send_msg(chat_id, failed_msg)
    return False


def play_surah(chat_id, sure_no):
    """Kullanıcıya surenin tam MP3 tilavetini gönderir (Seçili dile duyarlı)"""
    try:
        s_no = int(sure_no)
    except Exception:
        s_no = find_surah_by_name_or_no(str(sure_no)) or 1

    if s_no < 1 or s_no > 114:
        send_msg(chat_id, "⚠️ Geçersiz sure numarası. 1 ile 114 arasında bir sure numarası giriniz.")
        return

    user_lang = get_user_lang(chat_id)
    t = I18N.get(user_lang, I18N["tr"])
    _, ar_name, verse_count, place = SURAHS.get(s_no, (f"{s_no}. Sure", "", 0, ""))
    s_name = get_surah_display_name(s_no, user_lang)

    # TR harici tüm dillerde doğrudan CDN'den saf Arapça tilavet (Mishary Alafasy) ver
    # (Böylece Hayri Küçükdeniz Türkçe seslendirmesi yabancı kullanıcılara gitmez)
    if user_lang != 'tr':
        local_path = ""
        stream_url = f"https://cdn.islamic.network/quran/audio-surah/128/ar.alafasy/{s_no}.mp3"
        performer = "Mishary Rashid Alafasy"
        if user_lang == 'en':
            title = f"{s_no}. Surah {s_name}"
        elif user_lang == 'ar':
            title = f"{s_no}. سورة {s_name}"
        elif user_lang == 'ru':
            title = f"{s_no}. Сура {s_name}"
        elif user_lang == 'fr':
            title = f"{s_no}. Sourate {s_name}"
        else:
            title = f"{s_no}. {s_name}"
    else:
        local_path = os.path.join(BACKEND_DIR, 'uploads', 'quran-audio', 'full_audio', f"{s_no:03d}.mp3")
        # Mealli dosya sunucuda yoksa Telegram'ın indirebileceği açık adres verilir
        stream_url = f"https://cdn.islamic.network/quran/audio-surah/128/ar.alafasy/{s_no}.mp3"
        title = f"{s_no}. {s_name} Suresi"
        if os.path.exists(local_path):
            performer = "Saad Al-Ghamdi & Hayri Küçükdeniz"
        else:
            performer = "Mishary Rashid Alafasy"

    caption = t['audio_caption_surah'].format(
        s_no=s_no,
        s_name=s_name,
        ar_name=ar_name,
        place=place,
        count=verse_count,
        reciter=performer
    )

    send_msg(chat_id, t['audio_preparing'].format(surah=s_name))
    play_audio(chat_id, f"surah_{s_no}_{user_lang}", local_path, stream_url, title, performer, caption)


def play_ayah(chat_id, sure_no, ayah_no, audio_mode=None):
    """Kullanıcıya belirli bir ayetin MP3 tilavetini veya seçilen dilde meal sesini gönderir"""
    try:
        s_no = int(sure_no)
        a_no = int(ayah_no)
    except Exception:
        send_msg(chat_id, "⚠️ Geçersiz sure veya ayet formatı. Örnek: `/dinle 1 1`")
        return

    if s_no < 1 or s_no > 114:
        send_msg(chat_id, "⚠️ Geçersiz sure numarası. 1 ile 114 arasında bir sure numarası giriniz.")
        return

    user_lang = get_user_lang(chat_id)
    t = I18N.get(user_lang, I18N["tr"])
    _, ar_name, count, _ = SURAHS.get(s_no, ("", "", 0, ""))
    s_name = get_surah_display_name(s_no, user_lang)
    global_idx = _global_ayah_index(s_no, a_no)

    # Saf Arapça tilavet istendiğinde veya kullanıcı dili Arapça ise:
    if audio_mode == 'ar' or user_lang == 'ar':
        reciter_id = 'ar.alafasy'
        bitrate = 128
        reciter_label = "Mishari Raşid el-Afasi" if user_lang == 'tr' else "Mishary Rashid Alafasy"
        local_path = os.path.join(BACKEND_DIR, 'uploads', 'quran-audio', 'timing_audio', f"{s_no:03d}", f"{a_no:03d}.mp3")
        stream_url = f"https://cdn.islamic.network/quran/audio/128/ar.alafasy/{global_idx}.mp3"
    else:
        # Seçili dilde meal sesi
        if user_lang == 'en' or audio_mode == 'en':
            reciter_id = 'en.walk'
            bitrate = 192
            reciter_label = "Ibrahim Walk (English Audio Translation)"
            local_path = ""
            stream_url = f"https://cdn.islamic.network/quran/audio/192/en.walk/{global_idx}.mp3"
        elif user_lang == 'fr' or audio_mode == 'fr':
            reciter_id = 'fr.leclerc'
            bitrate = 128
            reciter_label = "Yacine Leclerc (Traduction Française)"
            local_path = ""
            stream_url = f"https://cdn.islamic.network/quran/audio/128/fr.leclerc/{global_idx}.mp3"
        elif user_lang == 'ru' or audio_mode == 'ru':
            reciter_id = 'ru.kuliev-audio'
            bitrate = 128
            reciter_label = "Эльмир Кулиев (Русский Аудио Перевод)"
            local_path = ""
            stream_url = f"https://cdn.islamic.network/quran/audio/128/ru.kuliev-audio/{global_idx}.mp3"
        else:
            reciter_id = 'tr.vakfi-audio'
            bitrate = 128
            reciter_label = "Diyanet Vakfı (Türkçe Meal)"
            local_path = ""
            stream_url = f"https://cdn.islamic.network/quran/audio/128/tr.vakfi-audio/{global_idx}.mp3"

    if user_lang == 'en':
        title = f"{s_name}, Verse {a_no}"
    elif user_lang == 'ar':
        title = f"سورة {s_name}، آية {a_no}"
    elif user_lang == 'ru':
        title = f"Сура {s_name}, Аят {a_no}"
    elif user_lang == 'fr':
        title = f"Sourate {s_name}, Verset {a_no}"
    else:
        title = f"{s_name} Suresi, {a_no}. Ayet"

    caption = t['audio_caption_ayah'].format(
        s_name=s_name,
        a_no=a_no,
        reciter=reciter_label
    )

    send_chat_action(chat_id, "upload_document")
    play_audio(chat_id, f"ayah_{s_no}_{a_no}_{reciter_id}", local_path, stream_url, title, performer=reciter_label, caption=caption)


def execute_city_search(chat_id, query):
    """
    Kullanıcının yazdığı serbest metinle FİKİR Geocoding & Astronomik motorundan arama yapar.
    Köy, mahalle, ilçe ve dünya metropollerini destekler.
    """
    clean_q = query.strip()
    user_lang = get_user_lang(chat_id)
    t = I18N.get(user_lang, I18N["tr"])

    if not clean_q or len(clean_q) < 2:
        send_msg(chat_id, t['city_search_min_len'])
        return

    send_chat_action(chat_id, "typing")
    res = backend_api(f"/api/telegram/prayer/search-city?q={urllib.parse.quote(clean_q)}&lang={user_lang}", "GET")
    results = res.get("results") or []

    if not results:
        send_msg(chat_id, f"*{md_escape(clean_q)}* {t['city_search_no_results']}", keyboard([btn(t['b_city_search'], "cmd_search_city_prompt")], [btn(t['b_home'], "cmd_start")]))
        return

    CITY_SEARCH_CACHE[chat_id] = results

    buttons = []
    for idx, item in enumerate(results[:8]):
        name = item.get("name") or "Şehir"
        country = item.get("country") or ""
        label = f"{name}, {country}" if country else name
        buttons.append([btn(label[:40], f"select_city_{idx}")])

    buttons.append([btn(t['b_back'], "cmd_city_menu")])
    send_msg(chat_id, f"*{md_escape(clean_q)}*\n\n{t['city_search_select_prompt']}", keyboard(*buttons))


def handle_select_city(chat_id, idx, message_id=None):
    """Kullanıcının arama sonuçlarından seçtiği şehri/köyü kaydeder ve vakitleri mesajı güncelleyerek sunar"""
    results = CITY_SEARCH_CACHE.get(chat_id) or []
    if idx < 0 or idx >= len(results):
        handle_city_menu(chat_id, message_id=message_id)
        return

    selected = results[idx]
    city_name = selected.get("name") or ""
    country_name = selected.get("country") or ""
    lat = selected.get("latitude")
    lon = selected.get("longitude")
    method_id = selected.get("recommended_method", 13)

    set_user_city(chat_id, city_name, country_name, lat, lon, method_id)
    handle_namaz_vakitleri(chat_id, city=city_name, lat=lat, lon=lon, method=method_id, message_id=message_id)


def extract_otp_from_text(text):
    clean = text.strip()
    if "start=auth_" in clean:
        parts = clean.split("start=auth_")
        return parts[1].split("&")[0].split()[0].strip()
    elif clean.startswith("/start auth_"):
        return clean.replace("/start auth_", "").strip()
    elif clean.startswith("/start"):
        parts = clean.split(maxsplit=1)
        if len(parts) > 1 and parts[1].startswith("auth_"):
            return parts[1].replace("auth_", "").strip()
    return None


def handle_start(chat_id, user_first_name="Kullanıcı", text="/start", message_id=None):
    otp = extract_otp_from_text(text)

    if otp:
        send_chat_action(chat_id, "typing")
        res = backend_api("/api/auth/link-telegram-bot", "POST", {
            "otp": otp,
            "telegram_id": str(chat_id)
        })

        if res.get("success"):
            verify_url = res.get("verification_url", "")

            display_name = res.get("full_name") or res.get("username") or user_first_name
            if not display_name or display_name.strip() in [".", ",", "-"]:
                display_name = "Değerli Kullanıcımız"
            safe_display_name = md_escape(display_name)

            msg = (
                f"*Hesabı bağla*\n\n"
                f"{safe_display_name}, son adım: bağlantıyı onaylayın.\n"
                f"Onayı, bağlantıyı başlattığınız cihazda yapın."
            )
            send_msg(chat_id, msg, keyboard([btn("Cihazı onayla", url=verify_url)], [{"text": "Tarayıcıda aç", "url": verify_url}]))
        else:
            err_msg = res.get("message", "Geçersiz veya süresi dolmuş bağlantı kodu.")
            send_msg(chat_id, f"*Hesap bağlanamadı*\n\n{md_escape(err_msg)}\n\nSitedeki profil sayfanızdan yeni bir bağlantı oluşturun.", keyboard([btn("Profilimi aç", url=f"{PORTAL_URL}/profile")], [btn("Ana menü", "cmd_start")]))
        return

    handle_menu(chat_id, user_first_name, message_id)


def home_row(t):
    return [btn(t['b_home'], "cmd_start")]


def on_off(t, label, value):
    return f"{t[label]}: {t['status_on'] if value else t['status_off']}"


def get_profile(chat_id):
    """Bota bağlı hesabı döner; bağlı değilse boş sözlük"""
    res = backend_api("/api/auth/telegram-profile", "POST", {"telegram_id": str(chat_id)})
    return (res.get("user") or {}) if res.get("success") else {}


def ask(chat_id, state, prompt_key, message_id=None, back="cmd_start"):
    """Kullanıcıdan yazı ister; sıradaki mesajı process_update bu duruma göre işler"""
    t = texts(chat_id)
    USER_STATE[chat_id] = state
    edit_or_send_msg(chat_id, t[prompt_key], keyboard([btn(t['b_cancel'], back)]), message_id=message_id)


def handle_menu(chat_id, first_name="", message_id=None):
    t = texts(chat_id)
    greeting = f"{t['hello']}, {md_escape(first_name)}!\n\n" if first_name else ""
    edit_or_send_msg(chat_id, f"*{t['bot_title']}*\n\n{greeting}{t['menu_text']}", keyboard(
        [btn(t['b_verse'], "cmd_gunun_ayeti"), btn(t['b_hadith'], "cmd_hadis")],
        [btn(t['b_prayer'], "cmd_namaz_vakitleri"), btn(t['b_surahs'], "sureler_menu")],
        [btn(t['b_search'], "cmd_ara"), btn(t['b_settings'], "cmd_ayarlar")],
        [btn(t['b_site'], url=PORTAL_URL)],
    ), message_id=message_id)


def handle_profile(chat_id, message_id=None):
    t = texts(chat_id)
    u = get_profile(chat_id)
    if not u:
        edit_or_send_msg(chat_id, f"*{t['b_account']}*\n\n{t['no_linked_account_desc']}", keyboard(
            [btn(t['b_link'], url=f"{PORTAL_URL}/profile")],
            [btn(t['b_back'], "cmd_ayarlar"), btn(t['b_home'], "cmd_start")],
        ), message_id=message_id)
        return

    name = md_escape(u.get('full_name') or u.get('username') or '')
    msg = (
        f"*{t['b_account']}*\n\n"
        f"{name}\n{t['account_synced']}\n\n"
        f"{t['total_points_lbl']}: {u.get('points', 0)}\n"
        f"{t['daily_streak_lbl']}: {u.get('streak_count', 0)}\n"
        f"{on_off(t, 'two_fa_lbl', u.get('is_2fa_enabled'))}"
    )
    edit_or_send_msg(chat_id, msg, keyboard(
        [btn(t['b_site'], url=f"{PORTAL_URL}/profile"), btn(t['b_unlink'], "cmd_unlink_confirm")],
        [btn(t['b_back'], "cmd_ayarlar"), btn(t['b_home'], "cmd_start")],
    ), message_id=message_id)


def verse_audio_row(t, user_lang, s_no, a_no):
    if user_lang == 'ar':
        return [btn(t['b_listen'], f"play_ayet_{s_no}_{a_no}_ar")]
    row = [btn(t['b_listen_ar'], f"play_ayet_{s_no}_{a_no}_ar")]
    if user_lang in ('tr', 'en', 'fr', 'ru'):  # diğer dillerde meal sesi yok
        row.insert(0, btn(t['b_listen_meal'], f"play_ayet_{s_no}_{a_no}_trans"))
    return row


def verse_message(title, ar_text, trans_text):
    parts = [f"*{md_escape(title)}*", md_escape(ar_text), md_escape(trans_text)]
    return "\n\n".join(p for p in parts if p)


def handle_gunun_ayeti(chat_id, mode="daily", message_id=None):
    user_lang = get_user_lang(chat_id)
    t = texts(chat_id)
    send_chat_action(chat_id, "typing")
    endpoint = f"/api/telegram/quran/daily-verse?lang={user_lang}"
    if mode == "random":
        endpoint += "&mode=random"
    res = backend_api(endpoint, "GET")
    s_no, a_no = res.get("surah_no"), res.get("ayah_no")
    if not res.get("success") or not s_no or not a_no:
        edit_or_send_msg(chat_id, t['load_error'], keyboard(home_row(t)), message_id=message_id)
        return

    name = res.get("surah_name") or get_surah_display_name(s_no, user_lang)
    ar_text = res.get("arabic_text") or ""
    trans_text = "" if user_lang == 'ar' else (res.get("translation") or "")
    edit_or_send_msg(chat_id, verse_message(f"{name}, {a_no}", ar_text, trans_text), keyboard(
        verse_audio_row(t, user_lang, s_no, a_no),
        [btn(t['b_more_verse'], "cmd_baska_ayet"), btn(t['b_read'], url=f"{PORTAL_URL}/?sure={s_no}&ayet={a_no}")],
        home_row(t),
    ), message_id=message_id)


def handle_namaz_vakitleri(chat_id, city=None, lat=None, lon=None, method=None, message_id=None):
    """
    Kayıtlı konuma veya parametreye göre namaz vakitlerini gösterir.
    Konum hiç seçilmemişse bir şehir varsaymak yerine şehir seçtirir.
    """
    t = texts(chat_id)
    if not city and lat is None:
        c_str = str(chat_id)
        local_s = USER_SETTINGS_CACHE.get(c_str, {})
        city, lat, lon, method = (local_s.get(k) for k in ("city", "lat", "lon", "method"))
        if not city and lat is None:
            p = backend_api("/api/telegram/profile", "POST", {"telegram_id": c_str})
            perms = (p.get("user") or {}).get("api_permissions") or {}
            city, lat, lon = (perms.get(k) for k in ("telegram_city", "telegram_lat", "telegram_lon"))
            method = perms.get("prayer_method", 13)
        if not city and lat is None:
            handle_city_menu(chat_id, message_id=message_id)
            return

    send_chat_action(chat_id, "typing")
    if lat is not None and lon is not None:
        endpoint = f"/api/telegram/prayer/times?lat={lat}&lon={lon}"
        if method:
            endpoint += f"&method={method}"
        if city:
            endpoint += f"&city={urllib.parse.quote(city)}"
    else:
        endpoint = f"/api/telegram/prayer/times?city={urllib.parse.quote(city.strip())}"

    res = backend_api(endpoint, "GET")
    times = {str(k).lower(): v for k, v in (res.get("times") or {}).items()}
    place = ", ".join(md_escape(x) for x in (res.get("city") or city, res.get("country")) if x)
    head = f"*{t['b_prayer']}*\n{place}\n{datetime.now().strftime('%d.%m.%Y')}\n\n"
    names = ("imsak", "gunes", "ogle", "ikindi", "aksam", "yatsi")
    if all(times.get(n) for n in names):
        msg = head + "\n".join(f"{t['times'][n]}: *{times[n]}*" for n in names)
        method_name = re.sub(r'^\d+\s*\W\s*', '', res.get("method_name") or "")
        if method_name:
            msg += f"\n\n{md_escape(method_name)}"
    else:
        msg = head + t['load_error']

    edit_or_send_msg(chat_id, msg, keyboard(
        [btn(t['b_change_city'], "cmd_city_menu")],
        home_row(t),
    ), message_id=message_id)


# Buton -> (backend'deki ayar adı, ardından açılacak ekran)
TOGGLES = {
    "toggle_notify_general": "telegram_notifications",
    "toggle_notify_verse": "notify_daily_verse",
    "toggle_notify_prayer": "notify_prayer_times",
    "toggle_notify_security": "notify_security_alerts",
    "toggle_2fa_login": "telegram_2fa_login",
}


def handle_toggle(chat_id, data, message_id=None):
    key = TOGGLES[data]
    p = backend_api("/api/telegram/profile", "POST", {"telegram_id": str(chat_id)})
    current = ((p.get("user") or {}).get("api_permissions") or {}).get(key, True)
    if p.get("user"):
        backend_api("/api/telegram/settings/update", "POST", {"telegram_id": str(chat_id), key: not current})
    if data == "toggle_2fa_login":
        handle_ayarlar(chat_id, message_id=message_id)
    else:
        handle_notifications_menu(chat_id, message_id=message_id)


def handle_notifications_menu(chat_id, message_id=None):
    t = texts(chat_id)
    p = backend_api("/api/telegram/profile", "POST", {"telegram_id": str(chat_id)})
    if not p.get("user"):
        handle_profile(chat_id, message_id=message_id)
        return
    perms = p["user"].get("api_permissions") or {}
    all_on = perms.get("telegram_notifications", True)
    rows = [[btn(on_off(t, 'b_notify', all_on), "toggle_notify_general")]]
    if all_on:
        rows += [
            [btn(on_off(t, 'notify_verse_btn', perms.get("notify_daily_verse", True)), "toggle_notify_verse")],
            [btn(on_off(t, 'notify_prayer_btn', perms.get("notify_prayer_times", True)), "toggle_notify_prayer")],
            [btn(on_off(t, 'notify_security_btn', perms.get("notify_security_alerts", True)), "toggle_notify_security")],
            [btn(t['b_test'], "notify_test")],
        ]
    rows.append([btn(t['b_back'], "cmd_ayarlar"), btn(t['b_home'], "cmd_start")])
    edit_or_send_msg(chat_id, f"*{t['b_notify']}*\n\n{t['notify_mgmt_desc']}", keyboard(*rows), message_id=message_id)


def handle_ayarlar(chat_id, message_id=None):
    user_lang = get_user_lang(chat_id)
    t = texts(chat_id)
    p = backend_api("/api/telegram/profile", "POST", {"telegram_id": str(chat_id)})
    linked = bool(p.get("user"))
    perms = (p.get("user") or {}).get("api_permissions") or {}
    city = USER_SETTINGS_CACHE.get(str(chat_id), {}).get("city") or perms.get("telegram_city")
    lang_name = SUPPORTED_LANGUAGES.get(user_lang, {}).get("name", user_lang)

    rows = [
        [btn(f"{t['b_lang']}: {lang_name}", "cmd_dil_settings")],
        [btn(f"{t['b_city']}: {city}" if city else t['b_city'], "cmd_city_menu")],
    ]
    if linked:
        rows += [
            [btn(t['b_notify'], "cmd_bildirimler")],
            [btn(on_off(t, 'b_code', perms.get("telegram_2fa_login")), "toggle_2fa_login")],
            [btn(t['b_account'], "cmd_profil")],
        ]
    else:
        rows.append([btn(t['b_link'], "cmd_profil")])
    rows.append(home_row(t))
    edit_or_send_msg(chat_id, f"*{t['b_settings']}*", keyboard(*rows), message_id=message_id)


def normalize_surah_name(text):
    """Şapkalı (â, î, û), noktalı ve özel karakterleri düzleştirerek akıllı eşleşme sağlar"""
    if not text:
        return ""
    t = str(text).replace('İ', 'i').replace('I', 'i').lower().strip()
    replacements = {
        'â': 'a', 'î': 'i', 'û': 'u',
        'ı': 'i', 'ğ': 'g', 'ü': 'u',
        'ş': 's', 'ö': 'o', 'ç': 'c',
        '\u0307': '',
        "'": "", "’": "", "`": "", "-": "", " ": ""
    }
    for old, new in replacements.items():
        t = t.replace(old, new)
    return t


def find_surah_by_name_or_no(arg):
    if not arg:
        return None
    val = str(arg).strip().lower()
    if val.isdigit():
        no = int(val)
        if 1 <= no <= 114:
            return no

    norm_val = normalize_surah_name(val)
    if not norm_val:
        return None

    for s_no, (name_tr, _, _, _) in SURAHS.items():
        norm_name = normalize_surah_name(name_tr)
        if norm_val in norm_name or norm_name in norm_val:
            return s_no
    return None


SURAHS_PER_PAGE = 12


def pager(t, page, pages, make_data):
    row = []
    if page > 0:
        row.append(btn(t['b_prev'], make_data(page - 1)))
    if page < pages - 1:
        row.append(btn(t['b_next'], make_data(page + 1)))
    return row


def handle_surah_list(chat_id, page=0, message_id=None):
    user_lang = get_user_lang(chat_id)
    t = texts(chat_id)
    pages = (114 + SURAHS_PER_PAGE - 1) // SURAHS_PER_PAGE
    page = max(0, min(page, pages - 1))
    first = page * SURAHS_PER_PAGE + 1
    numbers = range(first, min(first + SURAHS_PER_PAGE, 115))
    buttons = [btn(f"{n}. {get_surah_display_name(n, user_lang)}", f"sure_{n}") for n in numbers]
    rows = [buttons[i:i + 2] for i in range(0, len(buttons), 2)]
    rows += [pager(t, page, pages, lambda p: f"list_sure:{p}"), home_row(t)]
    edit_or_send_msg(chat_id, f"*{t['b_surahs']}*  {page + 1}/{pages}\n\n{t['surah_list_text']}",
                     keyboard(*rows), message_id=message_id)


def handle_sure(chat_id, arg="1", message_id=None):
    user_lang = get_user_lang(chat_id)
    t = texts(chat_id)
    sure_no = find_surah_by_name_or_no(arg)
    if not sure_no:
        handle_surah_list(chat_id, message_id=message_id)
        return
    _, ar_name, verse_count, _ = SURAHS[sure_no]
    s_name = get_surah_display_name(sure_no, user_lang)

    res = backend_api(f"/api/telegram/quran/surah/{sure_no}?lang={user_lang}", "GET")
    verses = (res.get("surah") or {}).get("preview_verses") or []
    lines = []
    for v in verses[:3]:
        text = v.get("text") or v.get("translation") or ""
        if text:
            lines.append(f"{v.get('verse_number') or v.get('ayah', '')}. {md_escape(text)}")
    ar_part = f" ({ar_name})" if ar_name and user_lang != 'ar' else ""
    msg = f"*{sure_no}. {md_escape(s_name)}*{ar_part}\n{verse_count} {t['verse']}\n\n" + ("\n\n".join(lines) or t['load_error'])

    nav = []
    if sure_no > 1:
        nav.append(btn(f"{sure_no - 1}. {get_surah_display_name(sure_no - 1, user_lang)}", f"sure_{sure_no - 1}"))
    if sure_no < 114:
        nav.append(btn(f"{sure_no + 1}. {get_surah_display_name(sure_no + 1, user_lang)}", f"sure_{sure_no + 1}"))
    edit_or_send_msg(chat_id, msg, keyboard(
        [btn(t['b_listen'], f"play_sure_{sure_no}"), btn(t['b_read'], url=f"{PORTAL_URL}/?sure={sure_no}")],
        nav,
        [btn(t['b_all_surahs'], f"list_sure:{(sure_no - 1) // SURAHS_PER_PAGE}"), btn(t['b_home'], "cmd_start")],
    ), message_id=message_id)


AYAH_REF = re.compile(r'^\s*(\d{1,3})\s*[:.,/\s]\s*(\d{1,3})\s*$')


def handle_ayet(chat_id, text, message_id=None):
    """'/ayet 2 255', '2 255' veya '2:255' yazısından ayeti gösterir"""
    ref = AYAH_REF.match(re.sub(r'^/\S+', '', text))
    if not ref or not 1 <= int(ref[1]) <= 114:
        ask(chat_id, "WAITING_AYAH", 'ayah_prompt', message_id)
        return
    show_ayah(chat_id, int(ref[1]), int(ref[2]), message_id)


def show_ayah(chat_id, s_no, a_no, message_id=None):
    user_lang = get_user_lang(chat_id)
    t = texts(chat_id)
    edition = SUPPORTED_LANGUAGES[user_lang]["edition"]
    count = SURAHS[s_no][2]
    if not 1 <= a_no <= count:
        send_msg(chat_id, t['bad_ayah'].format(count=count), keyboard(home_row(t)))
        return

    def ayah_text(lang_code, lang_edition):
        res = backend_api(f"/api/fikir/quran/v2/{lang_code}/{lang_edition}/surah/{s_no}/{a_no}", "GET")
        return ((res.get("data") or {}).get("ayah") or {}).get("text") or ""

    ar_text = ayah_text("ar", SUPPORTED_LANGUAGES["ar"]["edition"])
    trans_text = "" if user_lang == "ar" else ayah_text(user_lang, edition)
    if not (ar_text if user_lang == "ar" else trans_text):
        edit_or_send_msg(chat_id, t['load_error'], keyboard(home_row(t)), message_id=message_id)
        return

    nav = []
    if a_no > 1:
        nav.append(btn(t['b_prev'], f"ayet_{s_no}_{a_no - 1}"))
    if a_no < count:
        nav.append(btn(t['b_next'], f"ayet_{s_no}_{a_no + 1}"))
    title = f"{get_surah_display_name(s_no, user_lang)}, {a_no}"
    edit_or_send_msg(chat_id, verse_message(title, ar_text, trans_text), keyboard(
        verse_audio_row(t, user_lang, s_no, a_no),
        nav,
        [btn(t['b_read'], url=f"{PORTAL_URL}/?sure={s_no}&ayet={a_no}"), btn(t['b_home'], "cmd_start")],
    ), message_id=message_id)


def handle_search(chat_id, query):
    user_lang = get_user_lang(chat_id)
    t = texts(chat_id)
    query = query.strip()[:80]
    if not query:
        ask(chat_id, "WAITING_SEARCH", 'search_prompt')
        return

    send_chat_action(chat_id, "typing")
    edition = SUPPORTED_LANGUAGES[user_lang]["edition"]
    res = backend_api(f"/api/fikir/quran/v2/{user_lang}/{edition}/search?q={urllib.parse.quote(query)}", "GET")
    data = res.get("data")
    # Yeri bilinmeyen ayete varsayılan sure/ayet yazma: yanlış kaynak göstermekten iyidir
    found = [x for x in data if x.get("surah_number") and x.get("numberInSurah")] if isinstance(data, list) else []
    again = [btn(t['b_search'], "cmd_ara"), btn(t['b_home'], "cmd_start")]
    if not found:
        msg = f"\"{md_escape(query)}\" {t['search_no_results_desc']}" if res.get("success") else t['load_error']
        send_msg(chat_id, msg, keyboard(again))
        return

    lines, buttons = [], []
    for item in found[:4]:
        s_num, a_num = int(item["surah_number"]), int(item["numberInSurah"])
        text = item.get("text") or item.get("translation") or ""
        short = text if len(text) <= 130 else text[:130].rsplit(" ", 1)[0] + "..."
        name = get_surah_display_name(s_num, user_lang)
        lines.append(f"*{md_escape(name)}, {s_num}:{a_num}*\n{md_escape(short)}")
        buttons.append(btn(f"{name} {s_num}:{a_num}", f"ayet_{s_num}_{a_num}"))
    send_msg(chat_id, f"*{md_escape(query)}*\n{t['results_text']}\n\n" + "\n\n".join(lines),
             keyboard(buttons[:2], buttons[2:], again))


def handle_unlink_confirm(chat_id, message_id=None):
    t = texts(chat_id)
    edit_or_send_msg(chat_id, f"*{t['b_unlink']}*\n\n{t['unlink_confirm_desc']}", keyboard(
        [btn(t['b_unlink_yes'], "cmd_unlink_do"), btn(t['b_cancel'], "cmd_profil")],
    ), message_id=message_id)


def handle_unlink(chat_id, message_id=None):
    t = texts(chat_id)
    res = backend_api("/api/auth/unlink-telegram-bot", "POST", {"telegram_id": str(chat_id)})
    msg = t['unlink_success_desc'] if res.get("success") else md_escape(res.get('message') or t['load_error'])
    edit_or_send_msg(chat_id, msg, keyboard(home_row(t)), message_id=message_id)


def fetch_random_hadith(lang="tr"):
    """Backend /api/hadith/random veya yerel hadis JSON dosyalarından seçilen dilde hadis çeker"""
    try:
        res = backend_api(f"/api/hadith/random?lang={lang}&count=1", "GET")
        if res and res.get("hadiths"):
            return res["hadiths"][0]
    except Exception as e:
        print(f"[HADITH API] error: {e}")

    # Fallback to local files in uploads/hadith_data/<lang>
    try:
        import random
        base_dir = BACKEND_DIR
        hadith_path = os.path.join(base_dir, "uploads", "hadith_data", lang)
        if os.path.exists(hadith_path):
            files = [f for f in os.listdir(hadith_path) if f.endswith(".json")]
            if files:
                chosen_file = random.choice(files)
                with open(os.path.join(hadith_path, chosen_file), "r", encoding="utf-8") as f:
                    data = json.load(f)
                    h_list = data if isinstance(data, list) else data.get("hadiths", [])
                    if isinstance(h_list, dict):
                        h_list = list(h_list.values())
                    if h_list:
                        h = random.choice(h_list)
                        return {
                            "collectionName": chosen_file.replace(".json", "").title(),
                            "text": h.get("text") or h.get("hadeeth") or h.get("body", ""),
                            "arabic": h.get("arabic") or "",
                            "attribution": h.get("attribution") or "",
                            "reference": str(h.get("reference") or h.get("hadithnumber") or "")
                        }
    except Exception as ex:
        print(f"[HADITH LOCAL] error: {ex}")
    return None


def handle_hadis(chat_id, message_id=None):
    """Kullanıcının seçili dilinde rastgele hadis-i şerif sunar"""
    user_lang = get_user_lang(chat_id)
    t = texts(chat_id)
    send_chat_action(chat_id, "typing")

    msg = None
    for _ in range(4):  # Telegram'a sığmayan uzun hadis kesilmez, başkası seçilir
        hadith = fetch_random_hadith(user_lang) or fetch_random_hadith("tr")
        if not hadith:
            break
        arabic = "" if user_lang == "ar" else (hadith.get("arabic") or "").strip()
        source = " ".join(str(x) for x in (hadith.get("collectionName"), hadith.get("reference")) if x)
        tail = [x for x in ((hadith.get("attribution") or "").strip(), f"{t['source']}: {source}" if source else "") if x]
        body = [f"*{t['b_hadith']}*", md_escape(arabic), md_escape((hadith.get("text") or "").strip()), md_escape("\n".join(tail))]
        candidate = "\n\n".join(x for x in body if x)
        if hadith.get("text") and len(candidate) <= 4000:
            msg = candidate
            break

    edit_or_send_msg(chat_id, msg or t['load_error'], keyboard(
        [btn(t['b_more_hadith'], "cmd_hadis"), btn(t['b_home'], "cmd_start")],
    ), message_id=message_id)


def handle_language_menu(chat_id, message_id=None, return_to="cmd_start", page=0):
    """Sayfalı dil seçim menüsü"""
    current = get_user_lang(chat_id)
    t = texts(chat_id)
    items = list(SUPPORTED_LANGUAGES.items())
    pages = (len(items) + 9) // 10
    page = max(0, min(page, pages - 1))
    buttons = [btn(f"✓ {info['name']}" if code == current else info['name'], f"set_lang:{code}:{return_to}")
               for code, info in items[page * 10:page * 10 + 10]]
    rows = [buttons[i:i + 2] for i in range(0, len(buttons), 2)]
    rows += [pager(t, page, pages, lambda p: f"lang_page:{p}:{return_to}"), [btn(t['b_back'], return_to)]]
    edit_or_send_msg(chat_id, f"*{t['b_lang']}*  {page + 1}/{pages}\n\n{t['lang_menu_desc']}",
                     keyboard(*rows), message_id=message_id)


# ad, ülke, enlem, boylam, hesaplama yöntemi
QUICK_CITIES = {
    "istanbul": ("İstanbul", "Türkiye", 41.0082, 28.9784, 13),
    "ankara": ("Ankara", "Türkiye", 39.9334, 32.8597, 13),
    "elazig": ("Elazığ", "Türkiye", 38.6748, 39.2226, 13),
    "mekke": ("Mekke", "Suudi Arabistan", 21.4225, 39.8262, 4),
    "medine": ("Medine", "Suudi Arabistan", 24.4672, 39.6111, 4),
    "kudus": ("Kudüs", "Filistin", 31.7767, 35.2345, 4),
    "berlin": ("Berlin", "Almanya", 52.5200, 13.4050, 3),
    "londra": ("Londra", "Birleşik Krallık", 51.5074, -0.1278, 3),
    "paris": ("Paris", "Fransa", 48.8566, 2.3522, 12),
}


def handle_city_menu(chat_id, message_id=None):
    t = texts(chat_id)
    buttons = [btn(info[0], f"quick_city_{key}") for key, info in QUICK_CITIES.items()]
    edit_or_send_msg(chat_id, f"*{t['b_city']}*\n\n{t['city_text']}", keyboard(
        buttons[:3], buttons[3:6], buttons[6:],
        [btn(t['b_city_search'], "cmd_search_city_prompt")],
        home_row(t),
    ), message_id=message_id)


def handle_callback(chat_id, data, message_id, first_name=""):
    screens = {
        "cmd_start": lambda: handle_menu(chat_id, first_name, message_id),
        "cmd_profil": lambda: handle_profile(chat_id, message_id),
        "cmd_gunun_ayeti": lambda: handle_gunun_ayeti(chat_id, "daily", message_id),
        "cmd_baska_ayet": lambda: handle_gunun_ayeti(chat_id, "random", message_id),
        "cmd_namaz_vakitleri": lambda: handle_namaz_vakitleri(chat_id, message_id=message_id),
        "cmd_bildirimler": lambda: handle_notifications_menu(chat_id, message_id),
        "cmd_ayarlar": lambda: handle_ayarlar(chat_id, message_id),
        "cmd_city_menu": lambda: handle_city_menu(chat_id, message_id),
        "cmd_search_city_prompt": lambda: ask(chat_id, "WAITING_CITY_SEARCH", 'city_prompt', message_id, "cmd_city_menu"),
        "cmd_hadis": lambda: handle_hadis(chat_id, message_id),
        "cmd_ara": lambda: ask(chat_id, "WAITING_SEARCH", 'search_prompt', message_id),
        "cmd_yardim": lambda: send_help(chat_id, message_id),
        "sureler_menu": lambda: handle_surah_list(chat_id, 0, message_id),
        "cmd_unlink_confirm": lambda: handle_unlink_confirm(chat_id, message_id),
        "cmd_unlink_do": lambda: handle_unlink(chat_id, message_id),
        "cmd_dil": lambda: handle_language_menu(chat_id, message_id, "cmd_start"),
        "cmd_dil_settings": lambda: handle_language_menu(chat_id, message_id, "cmd_ayarlar"),
        "cmd_dil_hadis": lambda: handle_language_menu(chat_id, message_id, "cmd_hadis"),
        "cmd_dil_ayet": lambda: handle_language_menu(chat_id, message_id, "cmd_gunun_ayeti"),
    }
    if data in screens:
        screens[data]()
    elif data in TOGGLES:
        handle_toggle(chat_id, data, message_id)
    elif data in ("notify_enable", "notify_disable"):
        backend_api("/api/telegram/settings/update", "POST", {
            "telegram_id": str(chat_id), "telegram_notifications": data == "notify_enable"})
        handle_notifications_menu(chat_id, message_id)
    elif data == "notify_test":
        t = texts(chat_id)
        send_msg(chat_id, f"*{t['b_test']}*\n\n{t['b_notify']}: {t['status_on']}", keyboard(home_row(t)))
    elif data.startswith("list_sure:"):
        handle_surah_list(chat_id, int(data.split(":")[1]), message_id)
    elif data.startswith("lang_page:"):
        _, page, return_to = data.split(":")
        handle_language_menu(chat_id, message_id, return_to, int(page))
    elif data.startswith("set_lang:"):
        _, lang, return_to = data.split(":")
        set_user_lang(chat_id, lang)
        screens.get(return_to, screens["cmd_start"])()
    elif data.startswith("play_sure_"):
        play_surah(chat_id, data.replace("play_sure_", ""))
    elif data.startswith("play_ayet_"):
        s_no, a_no, *mode = data.replace("play_ayet_", "").split("_")
        play_ayah(chat_id, s_no, a_no, audio_mode=mode[0] if mode else None)
    elif data.startswith("quick_city_"):
        city = QUICK_CITIES.get(data.replace("quick_city_", ""))
        if city:
            name, country, lat, lon, method = city
            set_user_city(chat_id, name, country, lat, lon, method)
            handle_namaz_vakitleri(chat_id, name, lat, lon, method, message_id)
    elif data.startswith("select_city_"):
        handle_select_city(chat_id, int(data.replace("select_city_", "")), message_id=message_id)
    elif data.startswith("ayet_"):
        _, s_no, a_no = data.split("_")
        show_ayah(chat_id, int(s_no), int(a_no), message_id)
    elif data.startswith("sure_"):
        handle_sure(chat_id, data.replace("sure_", ""), message_id=message_id)


def process_update(update):
    callback_query = update.get("callback_query")
    if callback_query:
        tg_request("answerCallbackQuery", {"callback_query_id": callback_query["id"]})
        message = callback_query.get("message")
        if not message:
            return
        chat_id = message["chat"]["id"]
        USER_STATE.pop(chat_id, None)  # başka butona basan kullanıcı artık yazı beklemiyordur
        handle_callback(chat_id, callback_query.get("data", ""), message["message_id"],
                        callback_query.get("from", {}).get("first_name", ""))
        return

    message = update.get("message")
    text = ((message or {}).get("text") or "").strip()
    if not text:
        return

    chat_id = message["chat"]["id"]
    first_name = message.get("from", {}).get("first_name", "")
    state = USER_STATE.pop(chat_id, None)

    if "start=auth_" in text:
        handle_start(chat_id, first_name, text)
        return
    if not text.startswith("/"):
        if state == "WAITING_CITY_SEARCH":
            execute_city_search(chat_id, text)
        elif state == "WAITING_SEARCH":
            handle_search(chat_id, text)
        elif state == "WAITING_AYAH" or AYAH_REF.match(text):
            handle_ayet(chat_id, text)
        elif find_surah_by_name_or_no(text):
            handle_sure(chat_id, text)
        else:
            send_help(chat_id)
        return

    command, _, rest = text[1:].partition(" ")
    command, rest = command.split("@")[0].lower(), rest.strip()

    if command == "start":
        handle_start(chat_id, first_name, text)
    elif command.startswith("profil"):
        handle_profile(chat_id)
    elif command.startswith(("bildirim", "notifications")):
        handle_notifications_menu(chat_id)
    elif command.startswith(("vakit", "namaz")):
        handle_namaz_vakitleri(chat_id, city=rest or None)
    elif command.startswith(("oynat", "dinle", "ses")):
        ref = AYAH_REF.match(rest)
        if ref:
            play_ayah(chat_id, ref[1], ref[2])
        elif find_surah_by_name_or_no(rest):
            play_surah(chat_id, find_surah_by_name_or_no(rest))
        else:
            handle_surah_list(chat_id)
    elif command.startswith(("gununayeti", "ayetgunun")):
        handle_gunun_ayeti(chat_id)
    elif command.startswith(("ayar", "settings")):
        handle_ayarlar(chat_id)
    elif command.startswith(("dil", "lang")):
        handle_language_menu(chat_id)
    elif command.startswith(("hadis", "hadith")):
        handle_hadis(chat_id)
    elif command.startswith("sure"):
        handle_sure(chat_id, rest)
    elif command.startswith("ayet"):
        handle_ayet(chat_id, text)
    elif command == "ara":
        handle_search(chat_id, rest)
    elif command.startswith(("sehir", "city")):
        if rest:
            execute_city_search(chat_id, rest)
        else:
            handle_city_menu(chat_id)
    elif command.startswith(("ayir", "unlink")):
        handle_unlink_confirm(chat_id)
    else:
        send_help(chat_id)


def send_help(chat_id, message_id=None):
    t = texts(chat_id)
    edit_or_send_msg(chat_id, t['help_text'], keyboard(
        [btn(t['b_surahs'], "sureler_menu"), btn(t['b_search'], "cmd_ara")],
        home_row(t),
    ), message_id=message_id)


def setup_profile():
    try:
        if apply_profile(tg_request, upload_file_to_telegram):
            print("[PROFIL] Ad, açıklama, komutlar ve logo güncel.")
    except Exception as e:
        print(f"[PROFIL ERROR] {e}")


def main():
    print("Bot dinliyor...")
    threading.Thread(target=setup_profile, daemon=True).start()
    offset = 0

    while True:
        try:
            updates = tg_request("getUpdates", {"offset": offset, "timeout": 25, "allowed_updates": ["message", "callback_query"]}, timeout=35)
            if updates and updates.get("ok"):
                for item in updates.get("result", []):
                    offset = item["update_id"] + 1
                    try:
                        process_update(item)
                    except Exception as ex:
                        print(f"[PROCESS ERROR] {ex}")
            else:
                time.sleep(1)
        except KeyboardInterrupt:
            print("\n🛑 Bot durduruldu.")
            break
        except Exception as e:
            print(f"[POLL ERROR] {e}")
            time.sleep(3)


if __name__ == "__main__":
    main()
