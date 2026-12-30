# -*- coding: utf-8 -*-
"""
Telegram Notification & Reminder Service
Zamanlanmış ve olay tetikli Telegram bildirim motoru.
Kullanıcıların granular bildirim tercihlerine (günlük ayet, namaz vakitleri, güvenlik uyarıları) göre gönderim yapar.
Tasarım Kuralı: Mesaj gövdesi temiz, dengeli ve emojizdir (sadece butonlarda emoji kullanılır).
"""

import os
import time
import logging
from datetime import datetime

try:
    from backend.services.telegram_service import send_telegram_message, escape_markdown
    from backend.models.user import User
    from backend.extensions import db
    from backend.utils.logger import logger
except ImportError:
    try:
        from services.telegram_service import send_telegram_message, escape_markdown
        from models.user import User
        from extensions import db
        from utils.logger import logger
    except ImportError:
        logger = logging.getLogger(__name__)


PORTAL_URL = (os.getenv('PORTAL_URL') or 'https://api.dolunaydigital.com').strip().rstrip('/')


# Örnek seçkin ayet havuzu (veritabanı fallback için)
SAMPLE_VERSES = [
    {
        "surah_name": "Bakara Suresi",
        "surah_no": 2,
        "ayah_no": 255,
        "title": "Ayet-el Kürsi",
        "arabic": "اللَّهُ لَا إِلَٰهَ إِلَّا هُوَ الْحَيُّ الْقَيُّومُ ۚ لَا تَأْخُذُهُ سِنَةٌ وَلَا نَوْمٌ",
        "translation": "Allah, O'ndan başka ilah yoktur; diridir, her şeyin varlığı O'na bağlıdır ve düzenleyicisidir. O'nu ne bir uyuklama ne de uyku tutar."
    },
    {
        "surah_name": "İnşirah Suresi",
        "surah_no": 94,
        "ayah_no": 5,
        "title": "Zorlukla Birlikte Kolaylık",
        "arabic": "فَإِنَّ مَعَ الْعُسْرِ يُسْرًا • إِنَّ مَعَ الْعُسْرِ يُسْرًا",
        "translation": "Şüphesiz her zorlukla beraber bir kolaylık vardır. Gerçekten her güçlükle beraber bir kolaylık bulunur."
    },
    {
        "surah_name": "Âl-i İmrân Suresi",
        "surah_no": 3,
        "ayah_no": 159,
        "title": "Tevekkül ve İstişare",
        "arabic": "فَإِذَا عَزَمْتَ فَتَوَكَّلْ عَلَى اللَّهِ ۚ إِنَّ اللَّهَ يُحِبُّ الْمُتَوَكِّلِينَ",
        "translation": "Bir kere de azmettin mi artık Allah'a tevekkül et. Şüphesiz Allah tevekkül edenleri sever."
    },
    {
        "surah_name": "Hucurât Suresi",
        "surah_no": 49,
        "ayah_no": 10,
        "title": "Kardeşlik",
        "arabic": "إِنَّمَا الْمُؤْمِنُونَ إِخْوَةٌ فَأَصْلِحُوا بَيْنَ أَخَوَيْكُمْ",
        "translation": "Müminler ancak kardeştirler; öyleyse kardeşlerinizin arasını düzeltin ve Allah'a itaatsizlikten sakının ki merhamet göresiniz."
    }
]


def send_daily_verse_broadcast(verse_dict=None) -> int:
    """
    Günlük ayet bildirimi açık olan tüm Telegram kullanıcılarına günün ayetini gönderir.
    Gönderilen başarılı mesaj adedini döndürür.
    """
    if not verse_dict:
        import random
        verse_dict = random.choice(SAMPLE_VERSES)

    surah_name = escape_markdown(verse_dict.get("surah_name", "Kuran-ı Kerim"))
    surah_no = verse_dict.get("surah_no", 1)
    ayah_no = verse_dict.get("ayah_no", 1)
    arabic = verse_dict.get("arabic", "")
    translation = escape_markdown(verse_dict.get("translation", ""))

    message_text = (
        f"*GÜNÜN AYETİ VE MEALİ*\n\n"
        f"*Ayet Bilgisi:* {surah_name}, {ayah_no}. Ayet\n\n"
        f"• *Arapça Metin:*\n"
        f"{arabic}\n\n"
        f"• *Türkçe Meali:*\n"
        f"{translation}\n\n"
        f"*FİKİR Kuran Asistanı*"
    )

    keyboard = {
        "inline_keyboard": [
            [
                {"text": "📖 Portaldan Oku (Modal)", "web_app": {"url": f"{PORTAL_URL}"}},
                {"text": "✨ Yeni Ayet İste", "callback_data": "cmd_gunun_ayeti"}
            ],
            [
                {"text": "⚙️ Bildirim Ayarları", "callback_data": "cmd_bildirimler"},
                {"text": "🏠 Ana Menü", "callback_data": "cmd_start"}
            ]
        ]
    }

    sent_count = 0
    try:
        users = User.query.filter(User.telegram_id.isnot(None)).all()
        for u in users:
            perms = u.api_permissions or {}
            # Genel bildirimler ve günlük ayet bildirim kontrolü
            if perms.get("telegram_notifications", True) and perms.get("notify_daily_verse", True):
                ok, _ = send_telegram_message(u.telegram_id, message_text, reply_markup=keyboard)
                if ok:
                    sent_count += 1
                # Flood limitine takılmamak için 50ms bekle
                time.sleep(0.05)
    except Exception as e:
        logger.error(f"[TELEGRAM NOTIFIER] Günlük ayet gönderim hatası: {e}")

    logger.info(f"[TELEGRAM NOTIFIER] Günlük ayet {sent_count} kullanıcıya ulaştırıldı.")
    return sent_count


def send_prayer_reminder_broadcast(city: str, prayer_name: str, prayer_time: str) -> int:
    """
    Belirli bir şehirdeki kullanıcılara namaz/ezan vakti hatırlatması gönderir.
    """
    safe_city = escape_markdown(city)
    safe_prayer = escape_markdown(prayer_name)
    safe_time = escape_markdown(prayer_time)

    message_text = (
        f"*EZAN VE NAMAZ VAKTİ HATIRLATMASI*\n\n"
        f"*{safe_city} İçin {safe_prayer} Vakti Yaklaştı*\n\n"
        f"• *Şehir:* {safe_city}\n"
        f"• *Vakit:* {safe_prayer}\n"
        f"• *Ezan Saati:* `{safe_time}`\n\n"
        f"*Hatırlatma Notu:*\n"
        f"Vaktin bereketinden istifade etmek için namaz hazırlığınızı tamamlayabilirsiniz.\n\n"
        f"*FİKİR Kuran Asistanı*"
    )

    keyboard = {
        "inline_keyboard": [
            [
                {"text": "🕌 Tüm Vakitleri Gör", "callback_data": "cmd_namaz_vakitleri"}
            ],
            [
                {"text": "⚙️ Hatırlatıcı Ayarları", "callback_data": "cmd_bildirimler"},
                {"text": "🏠 Ana Menü", "callback_data": "cmd_start"}
            ]
        ]
    }

    sent_count = 0
    try:
        users = User.query.filter(User.telegram_id.isnot(None)).all()
        for u in users:
            perms = u.api_permissions or {}
            user_city = perms.get("telegram_city", "Elazığ")
            if (perms.get("telegram_notifications", True) and
                perms.get("notify_prayer_times", True) and
                user_city.lower() == city.lower()):
                ok, _ = send_telegram_message(u.telegram_id, message_text, reply_markup=keyboard)
                if ok:
                    sent_count += 1
                time.sleep(0.05)
    except Exception as e:
        logger.error(f"[TELEGRAM NOTIFIER] Namaz bildirimi hatası ({city}): {e}")

    return sent_count


def send_login_security_alert(user, ip_address: str, user_agent: str, location: str = None) -> bool:
    """
    Kullanıcının hesabına yeni bir giriş yapıldığında Telegram güvenlik uyarısı gönderir.
    """
    if not user or not getattr(user, 'telegram_id', None):
        return False

    perms = getattr(user, 'api_permissions', None) or {}
    if not perms.get("telegram_notifications", True) or not perms.get("notify_security_alerts", True):
        return False

    now_str = datetime.now().strftime("%d.%m.%Y %H:%M")
    safe_user = escape_markdown(user.username)
    safe_ip = escape_markdown(ip_address or "Bilinmiyor")
    safe_device = escape_markdown(user_agent[:60] if user_agent else "Bilinmeyen Tarayıcı")
    safe_loc = escape_markdown(location) if location else None

    lines = [
        f"*GÜVENLİK VE OTURUM BİLDİRİMİ*\n",
        f"*Hesabınıza Yeni Bir Oturum Girişi Yapıldı*\n",
        f"Kuran API portal hesabınıza yeni bir cihaz veya ağ üzerinden erişim sağlandı.\n",
        f"• *Kullanıcı Adı:* `{safe_user}`",
        f"• *Zaman:* `{now_str}`",
        f"• *IP Adresi:* `{safe_ip}`",
        f"• *Cihaz / Tarayıcı:* {safe_device}"
    ]
    if safe_loc:
        lines.append(f"• *Tahmini Konum:* {safe_loc}")

    lines.append(
        f"\n*Güvenlik Uyarısı:*\n"
        f"Bu giriş denemesini siz yapmadıysanız lütfen derhal portal üzerinden şifrenizi yenileyiniz "
        f"veya bot ayarlarından hesabınızı ayırınız."
    )

    message_text = "\n".join(lines)

    keyboard = {
        "inline_keyboard": [
            [
                {"text": "👤 Güvenlik Profili (Modal)", "web_app": {"url": f"{PORTAL_URL}/profile"}}
            ],
            [
                {"text": "🚪 Hesabı Ayır (Bağlantıyı Kes)", "callback_data": "cmd_unlink_confirm"},
                {"text": "🏠 Ana Menü", "callback_data": "cmd_start"}
            ]
        ]
    }

    ok, res = send_telegram_message(user.telegram_id, message_text, reply_markup=keyboard)
    return ok


def send_test_notification(telegram_id: str) -> bool:
    """
    Kullanıcıya bot üzerinden test bildirimi gönderir.
    """
    message_text = (
        f"*BİLDİRİM VE GÜVENLİK TESTİ*\n\n"
        f"*Bağlantı ve Bildirim Kanalınız Aktiftir*\n\n"
        f"FİKİR Kuran API bildirim ve güvenlik servisi Telegram asistanınız ile eksiksiz ve güvenli şekilde haberleşmektedir.\n\n"
        f"• *İletişim Kanalı:* Telegram Doğrudan Mesajlaşma\n"
        f"• *Kanal Durumu:* Aktif ve Korunuyor\n"
        f"• *Şifreleme:* HMAC / SHA-256 Korumalı\n\n"
        f"*Yönetim:*\n"
        f"Bildirim tercihlerinizi ve giriş güvenlik seçeneklerinizi dilediğiniz an Ayarlar menüsünden değiştirebilirsiniz."
    )

    keyboard = {
        "inline_keyboard": [
            [
                {"text": "⚙️ Ayarları Yönet", "callback_data": "cmd_ayarlar"},
                {"text": "🔔 Bildirim Tercihleri", "callback_data": "cmd_bildirimler"}
            ],
            [
                {"text": "🏠 Ana Menü", "callback_data": "cmd_start"}
            ]
        ]
    }

    ok, res = send_telegram_message(telegram_id, message_text, reply_markup=keyboard)
    return ok
