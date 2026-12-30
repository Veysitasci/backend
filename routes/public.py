# -*- coding: utf-8 -*-
"""Public Blueprint"""

import json
import logging
import os
import re
from datetime import date, datetime, timedelta, timezone

from backend.utils.decorators import super_admin_required
from backend.utils.formatters import clean_translation_response
try:
    from googletrans import Translator
    GOOGLE_TRANS_AVAILABLE = True
except ImportError:
    GOOGLE_TRANS_AVAILABLE = False
    Translator = None
from flask_cors import cross_origin
import jwt
from flask import Blueprint, jsonify, request, send_from_directory, abort
import requests
from backend.extensions import db, limiter
from backend.models.content import WeeklyTopic, SpecialDay
from backend.models.user import User
from backend.config import Config
from backend.utils.helpers import template_folder
logger = logging.getLogger(__name__)
SECRET_KEY = Config.SECRET_KEY

public_bp = Blueprint('public', __name__)

HADIS_KAYNAKLAR = [
    "sahih-bukhari",
    "sahih-muslim",
    "tirmizi",
    "ebu-davud",
    "nesai",
    "ibn-maje",
]

# Mock hadis verisi
HADIS_MOCK_DATA = {
    "sahih-bukhari": {
        "1": {
            "no": 1,
            "arabic": "بسم الله الرحمن الرحيم. عَنْ عُمَرَ بْنِ الْخَطَّابِ رَضِيَ اللَّهُ عَنْهُ قَالَ: سَمِعْتُ رَسُولَ اللَّهِ ﷺ يَقُولُ: الْأَعْمَالُ بِالنِّيَّاتِ.",
            "english": {
                "narrator": "Umar ibn Al-Khattab (may Allah be pleased with him) said:",
                "text": "I heard the Messenger of Allah (peace be upon him) saying: 'Indeed, actions are by their intentions, and indeed, every person will have only that which they intended.'",
            },
            "turkish": {
                "narrator": "Ömer ibn el-Hattab (Allah ondan razı olsun) dedi:",
                "text": "Allah'ın Rasülü'nü (sallallahu aleyhi ve sellem) şöyle söylediğini işittim: 'İnsanlar yalnızca niyetleri ile (yargılanırlar) ve her kişi ancak niyetlediği şeyyi bulur.'",
            },
        },
        "2": {
            "no": 2,
            "arabic": "وَعَنْ أَبِي عَبْدِ اللَّهِ النُّعْمَانِ بْنِ بَشِيرٍ قَالَ: سَمِعْتُ رَسُولَ اللَّهِ ﷺ يَقُولُ: الْحَلَالُ بَيِّنٌ وَالْحَرَامُ بَيِّنٌ.",
            "english": {
                "narrator": "Al-Numan ibn Bashir (may Allah be pleased with him) said:",
                "text": "I heard the Messenger of Allah (peace be upon him) saying: 'That which is lawful is evident and that which is forbidden is evident.'",
            },
            "turkish": {
                "narrator": "En-Nu'man ibn Beşir (Allah ondan razı olsun) dedi:",
                "text": "Allah'ın Rasülü'nü (sallallahu aleyhi ve sellem) şöyle söylediğini işittim: 'Helal açık, haram da açıktır.'",
            },
        },
    },
    "sahih-muslim": {
        "1": {
            "no": 1,
            "arabic": "عَنْ أَبِي هُرَيْرَةَ رَضِيَ اللَّهُ عَنْهُ، عَنِ النَّبِيِّ ﷺ قَالَ: كُلُّ أَعْمَالِ ابْنِ آدَمَ لَهُ إِلَّا الصَّوْمَ.",
            "english": {
                "narrator": "Abu Hurairah (may Allah be pleased with him) narrated:",
                "text": "The Prophet (peace be upon him) said: 'Every deed of the son of Adam is for him, except the fast.'",
            },
            "turkish": {
                "narrator": "Ebu Hurayra (Allah ondan razı olsun) anlatıyor:",
                "text": "Nebi (sallallahu aleyhi ve sellem) şöyle buyurdu: 'Âdem'in oğlunun her ameli kendisi içindir; fakat oruç benim içindir.'",
            },
        }
    },
}

# --- NAMAZ VAKİTLERİ (BASİT MOCK) ---

PRAYER_NAMES_TR = [
    ("fajr", "İmsak"),
    ("sunrise", "Güneş"),
    ("dhuhr", "Öğle"),
    ("asr", "İkindi"),
    ("maghrib", "Akşam"),
    ("isha", "Yatsı"),
]
@public_bp.route('/mobile-app/privacy-policy', methods=['GET'])
def privacy_policy():
    """Google Play için gizlilik politikası HTML sayfası - Modern UI"""
    from flask import render_template_string

    html = '''<!DOCTYPE html>
<html lang="tr">
<head>
    <meta charset="UTF-8">
    <meta name="viewport" content="width=device-width, initial-scale=1.0">
    <meta name="description" content="FİKİR Uygulaması Gizlilik Politikası - Verileriniz güvende">
    <title>Gizlilik Politikası | FİKİR</title>
    <link rel="preconnect" href="https://fonts.googleapis.com">
    <link rel="preconnect" href="https://fonts.gstatic.com" crossorigin>
    <link href="https://fonts.googleapis.com/css2?family=Inter:wght@300;400;500;600;700&display=swap" rel="stylesheet">
    <style>
        :root {
            --primary: #4AC8A7;
            --primary-dark: #3DB892;
            --bg-dark: #021317;
            --bg-card: rgba(255, 255, 255, 0.95);
            --text-primary: #1a1a1a;
            --text-secondary: #666;
            --border: rgba(74, 200, 167, 0.2);
            --shadow: rgba(2, 19, 23, 0.08);
        }

        * {
            margin: 0;
            padding: 0;
            box-sizing: border-box;
        }

        body {
            font-family: 'Inter', -apple-system, BlinkMacSystemFont, sans-serif;
            background: linear-gradient(135deg, #021317 0%, #0a2a30 50%, #021317 100%);
            min-height: 100vh;
            color: var(--text-primary);
            line-height: 1.6;
        }

        .container {
            max-width: 800px;
            margin: 0 auto;
            padding: 40px 20px;
        }

        .header {
            text-align: center;
            margin-bottom: 40px;
            padding: 40px 20px;
            background: rgba(255, 255, 255, 0.05);
            backdrop-filter: blur(20px);
            border-radius: 24px;
            border: 1px solid rgba(255, 255, 255, 0.1);
        }

        .logo {
            width: 80px;
            height: 80px;
            background: linear-gradient(135deg, var(--primary) 0%, var(--primary-dark) 100%);
            border-radius: 20px;
            display: flex;
            align-items: center;
            justify-content: center;
            margin: 0 auto 20px;
            font-size: 32px;
            font-weight: 700;
            color: white;
            box-shadow: 0 8px 32px rgba(74, 200, 167, 0.3);
        }

        .header h1 {
            color: white;
            font-size: 2.2rem;
            font-weight: 700;
            margin-bottom: 12px;
        }

        .header p {
            color: rgba(255, 255, 255, 0.7);
            font-size: 1rem;
        }

        .updated-badge {
            display: inline-flex;
            align-items: center;
            gap: 8px;
            background: rgba(74, 200, 167, 0.15);
            color: var(--primary);
            padding: 8px 16px;
            border-radius: 100px;
            font-size: 0.85rem;
            font-weight: 500;
            margin-top: 16px;
        }

        .content {
            background: var(--bg-card);
            border-radius: 24px;
            padding: 40px;
            box-shadow: 0 25px 50px -12px var(--shadow);
            backdrop-filter: blur(10px);
        }

        .intro {
            background: linear-gradient(135deg, rgba(74, 200, 167, 0.1) 0%, rgba(74, 200, 167, 0.05) 100%);
            border-left: 4px solid var(--primary);
            padding: 20px 24px;
            border-radius: 12px;
            margin-bottom: 32px;
            font-size: 1.05rem;
            color: var(--text-primary);
        }

        .section {
            margin-bottom: 32px;
            padding-bottom: 24px;
            border-bottom: 1px solid var(--border);
        }

        .section:last-child {
            border-bottom: none;
            margin-bottom: 0;
            padding-bottom: 0;
        }

        .section-header {
            display: flex;
            align-items: center;
            gap: 12px;
            margin-bottom: 20px;
        }

        .section-number {
            width: 36px;
            height: 36px;
            background: linear-gradient(135deg, var(--primary) 0%, var(--primary-dark) 100%);
            color: white;
            border-radius: 10px;
            display: flex;
            align-items: center;
            justify-content: center;
            font-weight: 600;
            font-size: 0.9rem;
            flex-shrink: 0;
        }

        h2 {
            color: var(--bg-dark);
            font-size: 1.4rem;
            font-weight: 600;
        }

        ul {
            list-style: none;
            padding-left: 0;
        }

        li {
            position: relative;
            padding-left: 28px;
            margin-bottom: 12px;
            color: var(--text-secondary);
        }

        li::before {
            content: "";
            position: absolute;
            left: 0;
            top: 10px;
            width: 8px;
            height: 8px;
            background: var(--primary);
            border-radius: 50%;
        }

        li strong {
            color: var(--text-primary);
            font-weight: 600;
        }

        .contact-card {
            background: linear-gradient(135deg, var(--bg-dark) 0%, #0a2a30 100%);
            color: white;
            padding: 32px;
            border-radius: 20px;
            margin-top: 32px;
        }

        .contact-card h2 {
            color: white;
            margin-bottom: 16px;
            display: flex;
            align-items: center;
            gap: 10px;
        }

        .contact-card p {
            color: rgba(255, 255, 255, 0.8);
            margin-bottom: 12px;
        }

        .contact-card a {
            color: var(--primary);
            text-decoration: none;
            font-weight: 500;
            transition: opacity 0.2s;
        }

        .contact-card a:hover {
            opacity: 0.8;
        }

        .footer {
            text-align: center;
            margin-top: 40px;
            color: rgba(255, 255, 255, 0.5);
            font-size: 0.9rem;
        }

        @media (max-width: 640px) {
            .container {
                padding: 20px 16px;
            }

            .header {
                padding: 30px 16px;
            }

            .header h1 {
                font-size: 1.6rem;
            }

            .content {
                padding: 24px;
                border-radius: 20px;
            }

            h2 {
                font-size: 1.2rem;
            }

            .logo {
                width: 60px;
                height: 60px;
                font-size: 24px;
            }
        }
    </style>
</head>
<body>
    <div class="container">
        <header class="header">
            <div class="logo">F</div>
            <h1>Gizlilik Politikası</h1>
            <p>FİKİR - İslam Rehberim</p>
            <span class="updated-badge">Son güncelleme: Nisan 2026</span>
        </header>

        <main class="content">
            <div class="intro">
                FİKİR olarak gizliliğinizi önemsiyoruz. Bu politika, hangi bilgilerinizi topladığımızı, nasıl kullandığımızı ve koruduğumuzu açıklar.
            </div>

            <section class="section">
                <div class="section-header">
                    <span class="section-number">1</span>
                    <h2>Topladığımız Bilgiler</h2>
                </div>
                <ul>
                    <li><strong>Hesap bilgileri:</strong> E-posta adresi, kullanıcı adı (hesap oluşturmak için)</li>
                    <li><strong>Konum bilgisi:</strong> 
                        <ul style="margin-top: 8px; margin-left: 20px;">
                            <li><strong>Hassas konum (Fine Location):</strong> Cihazınızın GPS koordinatlarını kullanarak namaz vakitlerini ve kıble yönünü doğru hesaplamak için</li>
                            <li><strong>Yaklaşık konum (Coarse Location):</strong> Şehir bazında namaz vakitleri için alternatif</li>
                            <li><strong>Arka plan konumu (Background Location - isteğe bağlı):</strong> Namaz vakti bildirimleri için, uygulama arka plandayken konum değişikliklerini takip etmek için</li>
                            <li>Konum verileriniz <strong>sadece cihazınızda işlenir</strong> ve sunucularımıza gönderilmez</li>
                            <li>Konum iznini istediğiniz zaman Ayarlar > Uygulama İzinleri üzerinden değiştirebilir veya iptal edebilirsiniz</li>
                        </ul>
                    </li>
                    <li><strong>Cihaz bilgisi:</strong> Bildirim göndermek için gereken teknik bilgi</li>
                    <li><strong>İbadet verileri:</strong> Namaz, tespih ve hatim kayıtlarınız</li>
                    <li><strong>Kullanım verileri:</strong> Uygulamayı iyileştirmek için anonim istatistikler</li>
                </ul>
            </section>

            <section class="section">
                <div class="section-header">
                    <span class="section-number">2</span>
                    <h2>Bilgilerinizi Nasıl Kullanıyoruz</h2>
                </div>
                <ul>
                    <li>Uygulama hizmetlerini size sunmak</li>
                    <li>Namaz vakitlerini konumunuza göre hesaplamak</li>
                    <li>Bildirim ve hatırlatmalar göndermek</li>
                    <li>Verilerinizi cihazlar arası senkronize etmek</li>
                    <li>Uygulama performansını analiz etmek (anonim)</li>
                </ul>
            </section>

            <section class="section">
                <div class="section-header">
                    <span class="section-number">3</span>
                    <h2>Veri Güvenliği</h2>
                </div>
                <ul>
                    <li>Veri iletimi TLS/SSL şifrelemesi ile yapılır (HTTPS)</li>
                    <li>Şifreler güvenli bir şekilde hashlenerek saklanır</li>
                    <li>Sunucularımızda düzenli güvenlik taramaları yapılır</li>
                    <li>Veriler PostgreSQL veritabanında güvenli şekilde saklanır</li>
                </ul>
            </section>

            <section class="section">
                <div class="section-header">
                    <span class="section-number">4</span>
                    <h2>Üçüncü Taraflar</h2>
                </div>
                <p style="color: var(--text-secondary); margin-bottom: 12px;">Kişisel bilgileriniz satılmaz veya paylaşılmaz. Sadece şunlarla sınırlı paylaşım olabilir:</p>
                <ul>
                    <li>Firebase (bildirim altyapısı)</li>
                    <li>Google Gemini / Anthropic Claude (sadece anonim içerik üretimi)</li>
                    <li>Yasal zorunluluk durumlarında yetkili merciler</li>
                </ul>
            </section>

            <section class="section">
                <div class="section-header">
                    <span class="section-number">5</span>
                    <h2>Haklarınız (KVKK)</h2>
                </div>
                <ul>
                    <li>Verilerinize erişim hakkı</li>
                    <li>Yanlış verileri düzeltme hakkı</li>
                    <li>Verilerinizi silme hakkı (Ayarlar > Hesabı Sil)</li>
                    <li>Veri taşınabilirliği hakkı</li>
                </ul>
            </section>

            <section class="section">
                <div class="section-header">
                    <span class="section-number">6</span>
                    <h2>Uygulama İzinleri (App Permissions)</h2>
                </div>
                <p style="color: var(--text-secondary); margin-bottom: 16px;">Uygulamamız, işlevlerini güvenli şekilde yerine getirebilmek amacı ile aşağıda listelenen Android izinlerini kullanmaktadır. Her bir izin, sadece ilgili özellik etkinleştirildiğinde ve aşağıdaki gerekçelerle kullanılır:</p>
                <ul>
                    <li><strong>Konum (ACCESS_FINE_LOCATION, ACCESS_COARSE_LOCATION, ACCESS_BACKGROUND_LOCATION):</strong> GPS kullanarak namaz vakitlerini ve kıble yönünü doğru hesaplayabilmek içindir. Arka plan konum izni, siz seyahat ederken ezan vakitleri tahmini bildirimlerinin kaçırılmaması için kullanılır. Konum verileriniz tamamen yerel olarak kendi cihazınızda işlenir, sunucularımıza yüklenmez ve geçmişiniz saklanmaz.</li>
                    <li><strong>Fotoğraflar ve Videolar (READ_MEDIA_IMAGES, READ_MEDIA_VIDEO):</strong> Kullanıcıların profil fotoğrafı seçebilmesi, gönderilere/duyurulara resim veya video ekleyebilmesi ve seçilen bu medyaları önizleyebilmesi için cihaz fotoğraflarına/videolarına erişiriz. Bu erişim arka planda otomatik gerçekleşmez; sadece kullanıcı kendi isteğiyle bir eylem başlatıp manuel olarak medya seçtiğinde devreye girer.</li>
                    <li><strong>Ses (READ_MEDIA_AUDIO):</strong> Duyuru ve zikir sesleri gibi cihazdaki materyallerin okunabilmesi veya ilgili özelliklerde kullanıma dahil edilmesi için istenir. Eylemler kullanıcının açık rızası altındadır.</li>
                    <li><strong>Depolama (READ_EXTERNAL_STORAGE, WRITE_EXTERNAL_STORAGE):</strong> Uygulama içi indirilen PDF İslami kitapları cihazınızda okuyabilmeniz ve etkinliklerimize ait afiş/resimleri yerel galerinize kaydedebilmeniz için kullanılır.</li>
                    <li><strong>Takvim (READ_CALENDAR, WRITE_CALENDAR):</strong> Dinî açıdan önemli günlerin ve topluluk etkinliklerinin cihazınızın kendi güvenli takvimine hatırlatıcı olarak eklenebilmesi, okunabilmesi için istenir.</li>
                    <li><strong>Alarm ve Tam Ekran (WAKE_LOCK, USE_FULL_SCREEN_INTENT, RECEIVE_BOOT_COMPLETED):</strong> Namaz saati geldiğinde uygulamanın kilitli telefonu/ekranı uyandırıp o saniyede tam ekran Ezan alarmı görseliyle çalabilmesi ve cihaz kapatılıp açıldığında dahi (Boot) alarmların sistem tarafından sıfırlanmayarak tekrar kusursuz kurulmasını sağlamak içindir.</li>
                    <li><strong>Arka Plan Servisleri (FOREGROUND_SERVICE, FOREGROUND_SERVICE_MEDIA_PLAYBACK):</strong> Kuran-ı Kerim dinletileri veya Ezan sesleri çalarken, uygulamadan çıksanız bile sesin arka planda kesilmeden çalıştırılabilmesi için gereklidir.</li>
                    <li><strong>Pil Optimizasyonu ve Ağ (REQUEST_IGNORE_BATTERY_OPTIMIZATIONS, INTERNET, ACCESS_NETWORK_STATE, VIBRATE):</strong> Cihaz derin uyku modundayken batarya koruma önlemlerinin ezan hatırlatıcılarına engel olmasını önlemek içindir. Sunucularımızdan veri çekmek ve bildirimler geldiğinde cihaz titreşimini yönetmek gibi temel işlemleri yürütür.</li>
                    <li><strong>Kamera:</strong> Sadece kullanıcı kendi isteğiyle kamera butonuna tıkladığında profil resmini çekip yükleyebilmesi veya etkinlik fotoğrafı oluşturabilmesi için istenir.</li>
                </ul>
            </section>

            <div class="contact-card">
                <h2>📧 İletişim</h2>
                <p>Gizlilik politikamız hakkında sorularınız için bize ulaşabilirsiniz:</p>
                <p><strong>E-posta:</strong> <a href="mailto:iletisim@fikirogrencitoplulugu.org.tr">iletisim@fikirogrencitoplulugu.org.tr</a></p>
                <p><strong>Web:</strong> <a href="https://fikirogrencitoplulugu.org.tr" target="_blank">fikirogrencitoplulugu.org.tr</a></p>
            </div>
        </main>

        <footer class="footer">
            © 2026 FİKİR. Tüm hakları saklıdır.
        </footer>
    </div>
</body>
</html>'''
    return render_template_string(html)


@public_bp.route('/app-ads.txt', methods=['GET'])
def app_ads_txt():
    """Google AdMob app-ads.txt doğrulama dosyası"""
    from flask import Response
    content = "google.com, pub-3099199108164408, DIRECT, f08c47fec0942fa0\n"
    return Response(content, mimetype='text/plain')


@public_bp.route('/llms.txt', methods=['GET'])
def serve_llms_txt():
    """Serve the llms.txt configuration file for AI Coding Assistants"""
    root_dir = os.path.abspath(os.path.join(os.path.dirname(os.path.abspath(__file__)), '..'))
    portal_dir = os.path.join(root_dir, 'quran_portal')
    
    # 1. Try to serve from quran_portal (where frontend build is copied)
    if os.path.exists(os.path.join(portal_dir, 'llms.txt')):
        return send_from_directory(portal_dir, 'llms.txt', mimetype='text/plain')
        
    # 2. Try to serve from backend root directory
    if os.path.exists(os.path.join(root_dir, 'llms.txt')):
        return send_from_directory(root_dir, 'llms.txt', mimetype='text/plain')
        
    # 3. If neither exists, raise 404
    abort(404)


@public_bp.route('/llms-full.txt', methods=['GET'])
def serve_llms_full_txt():
    """Serve the complete llms-full.txt for deep AI agent ingestion.
    This file contains the full API documentation concatenated into a single
    plain-text document, enabling AI coding assistants to understand the entire
    API surface in one request."""
    root_dir = os.path.abspath(os.path.join(os.path.dirname(os.path.abspath(__file__)), '..'))
    portal_dir = os.path.join(root_dir, 'quran_portal')

    # 1. Try to serve from quran_portal (where frontend build is copied)
    if os.path.exists(os.path.join(portal_dir, 'llms-full.txt')):
        return send_from_directory(portal_dir, 'llms-full.txt', mimetype='text/plain')

    # 2. Try to serve from backend root directory
    if os.path.exists(os.path.join(root_dir, 'llms-full.txt')):
        return send_from_directory(root_dir, 'llms-full.txt', mimetype='text/plain')

    # 3. If neither exists, raise 404
    abort(404)


@public_bp.route('/static/<path:filename>')
def serve_static(filename):
    # public/static klasöründen dosya sun
    static_dir = os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'public', 'static')
    return send_from_directory(static_dir, filename)

@public_bp.route("/api/debug/db-check", methods=["GET"])
def debug_db_check():
    try:
        from sqlalchemy import text

        result = db.session.execute(text("SELECT 1"))
        return (
            jsonify(
                {
                    "status": "connected",
                    "database": "SQLite",
                    "database_url": "SQLite Local",
                }
            ),
            200,
        )
    except Exception as e:
        return jsonify({"status": "error", "error": " Hata oluştu"}), 500

@public_bp.route("/health", methods=["GET"])
@public_bp.route("/api/health", methods=["GET"])
@limiter.exempt
def health_check():
    """Health check endpoint (prefix olmadan - /health)"""
    try:
        from sqlalchemy import text
        db.session.execute(text("SELECT 1"))
        return jsonify({
            "status": "ok",
            "message": "Server is healthy"
        }), 200
    except Exception as e:
        logger.error(f"Health check error: {e}")
        return jsonify({
            "status": "error",
            "message": "Database connection failed"
        }), 503

@public_bp.route("/api/system/keep-alive", methods=["GET", "POST"])
@limiter.exempt
def system_keep_alive():
    """
    Güvenli Supabase & Backend Keep-Alive Endpoint'i
    GitHub Actions tarafından 4-5 günde bir çağrılır.
    Veritabanında sorgu çalıştırarak Supabase projesinin uykuya (inactivity pause) geçmesini engeller.
    """
    import hmac
    
    expected_secret = os.getenv("KEEP_ALIVE_SECRET")
    provided_key = request.headers.get("X-Keep-Alive-Key")
    
    if not provided_key:
        auth_header = request.headers.get("Authorization", "")
        if auth_header.startswith("Bearer "):
            provided_key = auth_header.replace("Bearer ", "").strip()
            
    if not expected_secret or not provided_key or not hmac.compare_digest(str(provided_key), str(expected_secret)):
        logger.warning(f"🚫 [KEEP-ALIVE] Yetkisiz keep-alive isteği reddedildi - IP: {request.remote_addr}")
        return jsonify({"error": "Unauthorized", "message": "Geçersiz veya eksik keep-alive anahtarı"}), 401

    try:
        from sqlalchemy import text
        db.session.execute(text("SELECT 1"))
        logger.info(f"⚡ [KEEP-ALIVE] Başarılı keep-alive DB ping - IP: {request.remote_addr}")
        return jsonify({
            "status": "alive",
            "message": "Database and backend are active",
            "timestamp": datetime.now(timezone.utc).isoformat()
        }), 200
    except Exception as e:
        logger.error(f"❌ [KEEP-ALIVE] Database ping hatası: {e}")
        return jsonify({
            "status": "error",
            "message": f"Database ping failed: {str(e)}"
        }), 500

@public_bp.route("/api/statistics", methods=["GET"])
def get_statistics():
    """Public istatistikleri getir (kullanıcı sayısı, etkinlik sayısı vb.)"""
    try:
        from backend.models.event import Event
        from sqlalchemy import func
        
        total_users = db.session.query(func.count(User.id)).filter(User.is_active == True).scalar() or 0
        total_events = db.session.query(func.count(Event.id)).scalar() or 0
        
        return jsonify({
            "success": True,
            "statistics": {
                "totalUsers": total_users,
                "totalEvents": total_events,
                "foundedYear": 2025
            }
        }), 200
    except Exception as e:
        logger.error(f"Statistics error: {e}")
        return jsonify({
            "success": False,
            "statistics": {
                "totalUsers": 0,
                "totalEvents": 0,
                "foundedYear": 2025
            }
        }), 200


@public_bp.route("/api/unsubscribe", methods=["GET", "POST"])
def unsubscribe_email():
    """Email bildirimlerinden çıkma endpoint'i"""
    try:
        # Token'ı al (query param veya body'den)
        token = None
        if request.method == "GET":
            token = request.args.get("token")
        else:
            data = request.get_json()
            token = data.get("token") if data else None
        
        if not token:
            return jsonify({"message": "Token gerekli."}), 400
        
        # Token'ı decode et
        payload = jwt.decode(token, SECRET_KEY, algorithms=["HS256"])
        # Adres anahtarsız açık: yalnızca bu iş için üretilen kod geçsin (oturum kodu vb. geçmesin)
        if payload.get("type") != "unsubscribe":
            return jsonify({"message": "Geçersiz token."}), 400
        user_id = int(payload["sub"])
        
        # Kullanıcıyı bul
        user = db.session.get(User, user_id)
        if not user:
            return jsonify({"message": "Kullanıcı bulunamadı."}), 404
        
        # Email bildirimlerini kapat
        user.email_notifications_enabled = False
        db.session.commit()
        
        return jsonify({
            "message": "Email bildirimlerinden başarıyla çıktınız.",
            "success": True
        }), 200
        
    except jwt.ExpiredSignatureError:
        return jsonify({"message": "Token süresi dolmuş."}), 400
    except jwt.InvalidTokenError:
        return jsonify({"message": "Geçersiz token."}), 400
    except Exception as e:
        logger.error(f"❌ Unsubscribe hatası: {str(e)}")
        return jsonify({"message": "Bir hata oluştu."}), 500

@public_bp.route("/api/hadis/kaynaklar", methods=["GET"])
def get_hadis_kaynaklar():
    """Mevcut hadis kaynakları listesini döndür"""
    try:
        return jsonify(
            {
                "success": True,
                "kaynaklar": HADIS_KAYNAKLAR,
                "count": len(HADIS_KAYNAKLAR),
            }
        )
    except Exception as e:
        return jsonify({"error": " Hata oluştu"}), 500

@public_bp.route("/api/hadis/get", methods=["GET"])
def get_hadis():
    """Belirli bir hadis getir veya rastgele hadis dön"""
    try:
        kaynak = request.args.get("kaynak", "sahih-bukhari")
        no = request.args.get("no", None)

        if kaynak not in HADIS_MOCK_DATA:
            return jsonify({"error": "Hadis kaynağı bulunamadı"}), 404

        kaynaklar_list = HADIS_MOCK_DATA[kaynak]

        if no:
            hadis_data = kaynaklar_list.get(str(no))
            if not hadis_data:
                return jsonify({"error": "Hadis bulunamadı"}), 404
        else:
            import random

            hadis_data = random.choice(list(kaynaklar_list.values()))

        return jsonify(
            {
                "success": True,
                "data": {
                    "source": kaynak,
                    "source_tr": kaynak.replace("-", " ").title(),
                    "hadis_no": hadis_data.get("no", "?"),
                    "arabic": hadis_data.get("arabic", ""),
                    "english": hadis_data.get("english", {}),
                    #  Turkish alanını ekle
                    "turkish": hadis_data.get("turkish", {"narrator": "", "text": ""}),
                },
            }
        )
    except Exception as e:
        return jsonify({"error": " Hata oluştu"}), 500


@public_bp.route("/api/prayer-times", methods=["GET"])
def get_prayer_times():
    """
    Basit namaz vakitleri endpoint'i.
    Şimdilik sabit/mock veri döner; ileride gerçek API ile entegre edilebilir.
    """
    try:
        city = request.args.get("city", "Istanbul")
        country = request.args.get("country", "Turkey")

        today = date.today()

        # Basit örnek saatler (24h format)
        base_times = {
            "fajr": "06:10",
            "sunrise": "07:40",
            "dhuhr": "13:15",
            "asr": "16:30",
            "maghrib": "19:05",
            "isha": "20:30",
        }

        # Şu anki saate göre "mevcut" ve "sonraki" namazı belirle
        now = datetime.now()
        today_dt = datetime.combine(today, datetime.min.time())

        prayers_ordered = []
        for key, label in PRAYER_NAMES_TR:
            t_str = base_times[key]
            hour, minute = map(int, t_str.split(":"))
            dt = today_dt.replace(hour=hour, minute=minute)
            prayers_ordered.append((key, label, t_str, dt))

        current_prayer = None
        next_prayer = None
        for idx, (key, label, t_str, dt) in enumerate(prayers_ordered):
            if now >= dt:
                current_prayer = (key, label, t_str, dt)
            elif now < dt and next_prayer is None:
                next_prayer = (key, label, t_str, dt)

        # Eğer günün tüm vakitleri geçtiyse: son vakti current olarak al, ertesi günün imsakını next say
        if current_prayer is None:
            current_prayer = prayers_ordered[0]
        if next_prayer is None:
            next_prayer = prayers_ordered[0]

        # Kalan süre (dakika) hesabı
        _, next_label, next_time, next_dt = next_prayer
        delta = next_dt - now
        if delta.total_seconds() < 0:
            delta = timedelta(0)
        hours, remainder = divmod(int(delta.total_seconds()), 3600)
        minutes = remainder // 60
        time_until_next = f"{hours}s {minutes}d" if hours else f"{minutes}d"

        # Basit ilerleme: 5 farz üzerinden, şu ana kadar geçen vakit sayısı
        # (sabah, öğle, ikindi, akşam, yatsı) -> 5
        farz_order = ["fajr", "dhuhr", "asr", "maghrib", "isha"]
        farz_passed = 0
        for key, _, _, dt in prayers_ordered:
            if key in farz_order and now >= dt:
                farz_passed += 1

        current_key, current_label, current_time, _ = current_prayer

        response = {
            "success": True,
            "date": today.isoformat(),
            "city": city,
            "country": country,
            "currentPrayer": {
                "key": current_key,
                "label": current_label,
                "time": current_time,
            },
            "nextPrayer": {
                "label": next_label,
                "time": next_time,
                "timeUntil": time_until_next,
            },
            "progress": {
                "prayedCount": farz_passed,
                "totalPrayers": len(farz_order),
            },
            "times": [
                {
                    "key": key,
                    "label": label,
                    "time": base_times[key],
                    # Şimdilik hepsini false işaretliyoruz; frontend isterse state tutabilir
                    "prayed": False,
                }
                for key, label in PRAYER_NAMES_TR
            ],
        }

        return jsonify(response), 200

    except Exception as e:
        logger.error(f"❌ get_prayer_times error: {e}")
        return jsonify({"success": False, "message": "Namaz vakitleri alınamadı."}), 500

@public_bp.route("/api/translate", methods=["POST"])
def translate_route():
    data = request.json
    text = data.get("text", "")

    if not text:
        return jsonify({"error": "Metin yok."}), 400

    # 1. OpenRouter Denemesi
    OPENROUTER_KEY = os.environ.get("REACT_APP_OPENROUTER_KEY")
    ai_translation = None

    if OPENROUTER_KEY:
        try:
            # logger.info(f"🔧 OpenRouter deneniyor...") # Log kirliliği yapmaması için kapalı
            response = requests.post(
                "https://openrouter.ai/api/v1/chat/completions",
                headers={
                    "Authorization": f"Bearer {OPENROUTER_KEY}",
                    "Content-Type": "application/json",
                    "HTTP-Referer": "https://fikirogrencitoplulugu.org.tr",
                    "X-Title": "Fikir Ogrenci Toplulugu",
                },
                json={
                    "model": "mistralai/mistral-7b-instruct:free",  # Free model bazen doludur
                    "messages": [
                        {
                            "role": "system",
                            "content": "Translate to Turkish. Only output the translation.",
                        },
                        {"role": "user", "content": text},
                    ],
                },
                timeout=5,  # Timeout'u düşürdük, hızlı fallback için
            )

            if response.status_code == 200:
                ai_translation = response.json()["choices"][0]["message"][
                    "content"
                ].strip()
                ai_translation = clean_translation_response(ai_translation)
                if ai_translation:
                    return jsonify({"translation": ai_translation})
                else:
                    logger.info(
                        " OpenRouter boş cevap döndü, Google Fallback'e geçiliyor..."
                    )

            else:
                logger.info(f" OpenRouter Hatası: {response.status_code}")

        except Exception as e:
            logger.info(f" OpenRouter Bağlantı Hatası: {e}")

    # 2. Fallback: Google Translate
    if GOOGLE_TRANS_AVAILABLE:
        try:
            translator = Translator()
            # Googletrans bazen timeout yiyebilir, onu yakalayalım
            result = translator.translate(text, src="en", dest="tr")
            cleaned_result = clean_translation_response(result.text)
            return jsonify({"translation": cleaned_result})
        except Exception as e:
            logger.info(f" Google Translate Hatası: {e}")

    # 3. Son Çare: Hata döndürme, ORİJİNAL metni döndür (Frontend çökmesin)
    logger.info(" Tüm çeviri servisleri başarısız, orijinal metin dönülüyor.")
    return jsonify({"translation": text, "source": "original"}), 200

@public_bp.route('/api/dashboard-summary', methods=['GET'])
def dashboard_summary():
    try:
        user_count = User.query.count() if db and hasattr(db, 'session') else 0
    except Exception:
        user_count = 0

    data = {
        "serverTime": datetime.now(timezone.utc).replace(tzinfo=timezone.utc).isoformat(),
        "userCount": user_count,
        "today": {
            "newUsers": 0,
            "activeUsers": 0,
            "messages": 0
        }
    }
    return jsonify(data), 200

@public_bp.route('/api/users', methods=['GET'])
@super_admin_required
def get_all_users():
    """Tüm kullanıcıları listele (super_admin only)"""
    try:
        users = User.query.all()
        
        return jsonify({
            'users': [
                {
                    'id': user.id,
                    'username': user.username,
                    'email': user.email,
                    'role': user.role,
                    'is_admin': user.role in ['admin', 'super_admin']
                }
                for user in users
            ]
        }), 200
    except Exception as e:
        logger.info(f"HATA (get_all_users): {e}")
        return jsonify({'message': 'Kullanıcı listesi alınamadı'}), 500

@public_bp.route('/uploads/activities/<filename>')
def download_activity_photo(filename):
    """Etkinlik fotoğraflarını serve et"""
    try:
        from werkzeug.utils import secure_filename
        
        # Filename'i güvenli hale getir
        filename = secure_filename(filename)
        
        upload_folder = os.path.join(os.path.dirname(__file__), 'uploads', 'activities')
        logger.info(f"[SERVE_PHOTO] Filename: {filename}")
        logger.info(f"[SERVE_PHOTO] Upload folder: {upload_folder}")
        
        # Dosyanın varlığını kontrol et
        filepath = os.path.join(upload_folder, filename)
        logger.info(f"[SERVE_PHOTO] Full path: {filepath}")
        logger.info(f"[SERVE_PHOTO] File exists: {os.path.exists(filepath)}")
        
        if not os.path.exists(filepath):
            logger.info(f"[SERVE_PHOTO] File not found!")
            return jsonify({'message': 'Fotoğraf bulunamadı'}), 404
        
        logger.info(f"[SERVE_PHOTO] Serving file...")
        return send_from_directory(upload_folder, filename, mimetype='image/jpeg')
    except FileNotFoundError as e:
        logger.info(f"[SERVE_PHOTO] FileNotFoundError: {e}")
        logger.error(f"Fotoğraf bulunamadı: {filename}")
        return jsonify({'message': 'Fotoğraf bulunamadı'}), 404
    except Exception as e:
        logger.info(f"[SERVE_PHOTO] Exception: {e}")
        import traceback
        logger.error(traceback.format_exc())
        logger.error(f"Fotoğraf sunumu hatası: {e}")
        return jsonify({'message': 'Fotoğraf sunumu hatası'}), 500


# routes/public.py dosyasında get_dashboard_content fonksiyonunu şununla değiştirin:

@public_bp.route("/api/rss/responses", methods=["GET"])
@cross_origin()
def get_rss_responses():
    """
    RSS feed for admin responses to feedback and bug reports
    Query params: user_id (optional - filter by user), email (optional - filter by email)
    """
    try:
        from backend.models.feedback import Feedback, BugReport
        from backend.models.user import User
        
        user_id = request.args.get('user_id', type=int)
        email = request.args.get('email', type=str)
        
        responses = []
        
        # Feedbacks with responses
        feedback_query = Feedback.query.filter(Feedback.admin_response.isnot(None))
        if user_id:
            feedback_query = feedback_query.filter_by(user_id=user_id)
        if email:
            feedback_query = feedback_query.filter_by(email=email)
        
        feedbacks = feedback_query.order_by(Feedback.responded_at.desc()).limit(20).all()
        for fb in feedbacks:
            responses.append({
                'title': f'Geri Bildirim Cevabı: {fb.subject or "Geri Bildirim"}',
                'description': fb.admin_response,
                'date': fb.responded_at.isoformat() if fb.responded_at else fb.created_at.isoformat(),
                'link': f'https://fikir.org/feedback/{fb.id}',
                'category': 'feedback_response',
                'message_id': fb.id,
                'message_type': 'feedback',
            })
        
        # Bug reports with responses
        bug_query = BugReport.query.filter(BugReport.admin_response.isnot(None))
        if user_id:
            bug_query = bug_query.filter_by(user_id=user_id)
        if email:
            bug_query = bug_query.filter_by(email=email)
        
        bugs = bug_query.order_by(BugReport.responded_at.desc()).limit(20).all()
        for br in bugs:
            responses.append({
                'title': f'Hata Raporu Cevabı: {br.title}',
                'description': br.admin_response,
                'date': br.responded_at.isoformat() if br.responded_at else br.created_at.isoformat(),
                'link': f'https://fikir.org/bug-report/{br.id}',
                'category': 'bug_response',
                'message_id': br.id,
                'message_type': 'bug',
            })
        
        # Sort by date
        responses.sort(key=lambda x: x['date'], reverse=True)
        
        return jsonify({
            'success': True,
            'feed': {
                'title': 'FİKİR Mobil - Admin Cevapları',
                'description': 'Geri bildirim ve hata raporlarına verilen admin cevapları',
                'link': 'https://fikir.org',
                'lastBuildDate': datetime.now(timezone.utc).isoformat(),
                'items': responses[:20]  # Son 20 cevap
            }
        }), 200
        
    except Exception as e:
        logger.error(f"RSS responses error: {e}")
        return jsonify({'success': False, 'message': 'RSS feed yüklenemedi'}), 500


@public_bp.route("/api/rss/updates", methods=["GET"])
@cross_origin()
def get_rss_updates():
    """
    RSS feed for app updates and announcements
    Returns: JSON format RSS feed data
    """
    try:
        # RSS feed verileri (şimdilik mock, sonra veritabanından çekilebilir)
        updates = [
            {
                'title': 'Yeni Özellik: Veri İndirme',
                'description': 'Artık verilerinizi XML, HTML, PDF ve TXT formatlarında indirebilirsiniz',
                'date': datetime.now(timezone.utc).isoformat(),
                'link': 'https://fikir.org/updates/data-export',
                'category': 'feature'
            },
            {
                'title': 'Güncelleme: RSS Desteği',
                'description': 'Uygulama güncellemelerini RSS feed üzerinden takip edebilirsiniz',
                'date': (datetime.now(timezone.utc) - timedelta(days=1)).isoformat(),
                'link': 'https://fikir.org/updates/rss-support',
                'category': 'update'
            },
            {
                'title': 'Yeni Özellik: Başarılar ve Rozetler',
                'description': 'Artık başarılarınızı ve rozetlerinizi görüntüleyebilirsiniz',
                'date': (datetime.now(timezone.utc) - timedelta(days=2)).isoformat(),
                'link': 'https://fikir.org/updates/achievements',
                'category': 'feature'
            },
        ]
        
        return jsonify({
            'success': True,
            'feed': {
                'title': 'FİKİR Mobil - Güncellemeler',
                'description': 'FİKİR Mobil uygulaması güncellemeleri ve duyuruları',
                'link': 'https://fikir.org',
                'lastBuildDate': datetime.now(timezone.utc).isoformat(),
                'items': updates
            }
        }), 200
        
    except Exception as e:
        logger.error(f"RSS feed error: {e}")
        return jsonify({'success': False, 'message': 'RSS feed yüklenemedi'}), 500


@public_bp.route("/api/rss/updates.xml", methods=["GET"])
@cross_origin()
def get_rss_updates_xml():
    """
    RSS feed in XML format (standard RSS 2.0)
    """
    try:
        updates = [
            {
                'title': 'Yeni Özellik: Veri İndirme',
                'description': 'Artık verilerinizi XML, HTML, PDF ve TXT formatlarında indirebilirsiniz',
                'date': datetime.now(timezone.utc),
                'link': 'https://fikir.org/updates/data-export',
            },
            {
                'title': 'Güncelleme: RSS Desteği',
                'description': 'Uygulama güncellemelerini RSS feed üzerinden takip edebilirsiniz',
                'date': datetime.now(timezone.utc) - timedelta(days=1),
                'link': 'https://fikir.org/updates/rss-support',
            },
        ]
        
        xml = '<?xml version="1.0" encoding="UTF-8"?>\n'
        xml += '<rss version="2.0">\n'
        xml += '  <channel>\n'
        xml += '    <title>FİKİR Mobil - Güncellemeler</title>\n'
        xml += '    <description>FİKİR Mobil uygulaması güncellemeleri ve duyuruları</description>\n'
        xml += '    <link>https://fikir.org</link>\n'
        xml += f'    <lastBuildDate>{datetime.now(timezone.utc).strftime("%a, %d %b %Y %H:%M:%S %z")}</lastBuildDate>\n'
        
        for update in updates:
            xml += '    <item>\n'
            xml += f'      <title>{update["title"]}</title>\n'
            xml += f'      <description>{update["description"]}</description>\n'
            xml += f'      <link>{update["link"]}</link>\n'
            xml += f'      <pubDate>{update["date"].strftime("%a, %d %b %Y %H:%M:%S %z")}</pubDate>\n'
            xml += '    </item>\n'
        
        xml += '  </channel>\n'
        xml += '</rss>'
        
        from flask import Response
        return Response(xml, mimetype='application/rss+xml'), 200
        
    except Exception as e:
        logger.error(f"RSS XML feed error: {e}")
        return jsonify({'success': False, 'message': 'RSS feed yüklenemedi'}), 500

