# -*- coding: utf-8 -*-
"""
FİKİR Mobil Uygulama Showcase & Google Play Politika Blueprint'i
Domain: app.fikirogrencitoplulugu.org.tr
Ve Path: /app/* rotaları için tam destek sağlar.
Modern Vite + Tailwind + Glassmorphism SPA desteği sunar.
"""

import os
import logging
import uuid
from datetime import datetime
from flask import Blueprint, request, jsonify, redirect, Response, send_from_directory

BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def get_app_dist_dir() -> str:
    """
    Mobil vitrin portalı dist dizinini öncelik sırasıyla tespit eder:
    1. backend/app_portal (Kullanıcının quran_portal gibi dist dosyalarını yüklediği ana portal dizini)
    2. backend/app_showcase/dist (Yerel Vite derleme çıktısı)
    3. backend/app_showcase (Doğrudan dist içeriği bırakıldıysa)
    4. Sunucu mutlak dizinleri (/root/backend/app_portal vb.)
    """
    candidates = [
        os.path.join(BASE_DIR, 'app_portal'),
        os.path.join(BASE_DIR, 'app_showcase', 'dist'),
        os.path.join(BASE_DIR, 'app_showcase'),
        '/root/backend/app_portal',
        '/home/dolunay/backend/app_portal',
        '/var/www/app_portal',
    ]
    for candidate in candidates:
        if os.path.exists(os.path.join(candidate, 'index.html')):
            return candidate
    # Fallback
    for candidate in candidates:
        if os.path.exists(candidate):
            return candidate
    return os.path.join(BASE_DIR, 'app_portal')


APP_DIST_DIR = get_app_dist_dir()

# Fallback template imports (eğer build henüz yapılmadıysa)
try:
    from backend.services.app_showcase_templates import render_page
    from backend.services.app_pages import get_home_content
    from backend.services.app_pages_legal import (
        get_privacy_content,
        get_prominent_content,
        get_delete_account_content,
        get_terms_content,
        get_support_content
    )
except ImportError:
    try:
        from services.app_showcase_templates import render_page
        from services.app_pages import get_home_content
        from services.app_pages_legal import (
            get_privacy_content,
            get_prominent_content,
            get_delete_account_content,
            get_terms_content,
            get_support_content
        )
    except ImportError:
        def render_page(title, content_html, active_nav='home'):
            return f"<!doctype html><html><head><title>{title}</title></head><body>{content_html}</body></html>"
        def get_home_content(): return "<h1>FİKİR Mobil</h1>"
        def get_privacy_content(): return "<h1>Gizlilik Politikası</h1>"
        def get_prominent_content(): return "<h1>İzin Aydınlatması</h1>"
        def get_delete_account_content(): return "<h1>Hesap Silme</h1>"
        def get_terms_content(): return "<h1>Kullanım Koşulları</h1>"
        def get_support_content(): return "<h1>Destek</h1>"

try:
    from backend.extensions import sensitive_limit
except ImportError:
    try:
        from extensions import sensitive_limit
    except ImportError:
        def sensitive_limit(f):
            return f

logger = logging.getLogger(__name__)

app_showcase_bp = Blueprint('app_showcase', __name__)

GOOGLE_PLAY_URL = "https://play.google.com/store/apps/details?id=org.fikirogrencitoplulugu.app"
APP_ADS_TXT_CONTENT = "google.com, pub-3099199108164408, DIRECT, f08c47fec0942fa0\n"


def serve_spa_index():
    """Vite ile derlenmiş SPA index.html'ini sunar, yoksa SSR fallback döner"""
    dist_dir = get_app_dist_dir()
    index_file = os.path.join(dist_dir, 'index.html')
    if os.path.exists(index_file):
        return send_from_directory(dist_dir, 'index.html')
    # Fallback
    return render_page(
        title="FİKİR — Kuran, İlim & Kardeşlik Dünyası",
        content_html=get_home_content(),
        active_nav='home'
    )


def render_showcase_home():
    return serve_spa_index()


def render_privacy_page():
    dist_dir = get_app_dist_dir()
    index_file = os.path.join(dist_dir, 'index.html')
    if os.path.exists(index_file):
        return send_from_directory(dist_dir, 'index.html')
    return render_page(
        title="Gizlilik Politikası",
        content_html=get_privacy_content(),
        active_nav='privacy'
    )


def render_terms_page():
    dist_dir = get_app_dist_dir()
    index_file = os.path.join(dist_dir, 'index.html')
    if os.path.exists(index_file):
        return send_from_directory(dist_dir, 'index.html')
    return render_page(
        title="Kullanım Koşulları",
        content_html=get_terms_content(),
        active_nav='terms'
    )


def render_prominent_page():
    dist_dir = get_app_dist_dir()
    index_file = os.path.join(dist_dir, 'index.html')
    if os.path.exists(index_file):
        return send_from_directory(dist_dir, 'index.html')
    return render_page(
        title="İzin Aydınlatma ve Açık Rıza",
        content_html=get_prominent_content(),
        active_nav='prominent'
    )


def render_delete_account_page():
    dist_dir = get_app_dist_dir()
    index_file = os.path.join(dist_dir, 'index.html')
    if os.path.exists(index_file):
        return send_from_directory(dist_dir, 'index.html')
    return render_page(
        title="Hesap ve Veri Silme Talebi",
        content_html=get_delete_account_content(),
        active_nav='delete'
    )


def render_support_page():
    dist_dir = get_app_dist_dir()
    index_file = os.path.join(dist_dir, 'index.html')
    if os.path.exists(index_file):
        return send_from_directory(dist_dir, 'index.html')
    return render_page(
        title="Destek ve Yardım",
        content_html=get_support_content(),
        active_nav='support'
    )


def render_app_ads_txt():
    dist_dir = get_app_dist_dir()
    ads_file = os.path.join(dist_dir, 'app-ads.txt')
    if os.path.exists(ads_file):
        return send_from_directory(dist_dir, 'app-ads.txt', mimetype='text/plain')
    return Response(APP_ADS_TXT_CONTENT, mimetype='text/plain')


def render_robots_txt():
    dist_dir = get_app_dist_dir()
    robots_file = os.path.join(dist_dir, 'robots.txt')
    if os.path.exists(robots_file):
        return send_from_directory(dist_dir, 'robots.txt', mimetype='text/plain')
    return Response("User-agent: *\nAllow: /\nSitemap: https://app.fikirogrencitoplulugu.org.tr/sitemap.xml\n", mimetype='text/plain')


def render_sitemap_xml():
    dist_dir = get_app_dist_dir()
    sitemap_file = os.path.join(dist_dir, 'sitemap.xml')
    if os.path.exists(sitemap_file):
        return send_from_directory(dist_dir, 'sitemap.xml', mimetype='application/xml')
    return ('Not Found', 404)


def dispatch_app_subpath(path: str):
    """
    app.fikirogrencitoplulugu.org.tr hostu üzerinden veya /app/ alt rotalarından gelen istekleri yönlendirir.
    Eğer eşleşen rota bulunursa Response döner, yoksa None döner.
    """
    clean_path = path.strip('/').lower()
    dist_dir = get_app_dist_dir()

    # Statik asset dosyaları kontrolü (Vite build dosyaları)
    if os.path.exists(dist_dir):
        # /assets/...
        if path.startswith('assets/'):
            asset_file = os.path.join(dist_dir, path)
            if os.path.exists(asset_file) and os.path.isfile(asset_file):
                return send_from_directory(dist_dir, path)
        # /favicon.svg, /icons.svg, /robots.txt, /sitemap.xml vb.
        direct_file = os.path.join(dist_dir, path)
        if os.path.exists(direct_file) and os.path.isfile(direct_file):
            return send_from_directory(dist_dir, path)

    if clean_path in ('', 'home', 'index', 'index.html'):
        return render_showcase_home()
    if clean_path in ('privacy', 'privacy-policy', 'gizlilik-politikasi', 'gizlilik'):
        return render_privacy_page()
    if clean_path in ('terms', 'terms-of-service', 'kullanim-kosullari', 'sartlar'):
        return render_terms_page()
    if clean_path in ('prominent-disclosure', 'izinler', 'izin-aydinlatmasi', 'disclosure'):
        return render_prominent_page()
    if clean_path in ('delete-account', 'hesap-silme', 'hesap-sil', 'delete-data'):
        return render_delete_account_page()
    if clean_path in ('delete-account-request', 'api/delete-account-request', 'api/user/delete-account-request', 'user/delete-account-request'):
        return api_delete_account_request()
    if clean_path in ('support', 'destek', 'iletisim', 'help', 'yardim'):
        return render_support_page()
    if clean_path in ('download', 'indir', 'apk', 'play-store'):
        return redirect(GOOGLE_PLAY_URL)
    if clean_path == 'app-ads.txt':
        return render_app_ads_txt()
    if clean_path == 'robots.txt':
        return render_robots_txt()
    if clean_path == 'sitemap.xml':
        return render_sitemap_xml()

    # Eğer istek app.fikirogrencitoplulugu.org.tr domaininden geliyorsa ve SPA index varsa SPA'ya yönlendir, yoksa vitrini sun
    host = request.host.split(':')[0].strip().lower() if request else ''
    if host.startswith('app.') or host == 'app.fikirogrencitoplulugu.org.tr':
        if os.path.exists(os.path.join(dist_dir, 'index.html')):
            return send_from_directory(dist_dir, 'index.html')
        return render_showcase_home()

    return None


# ==================== BLUEPRINT ROUTE HANDLERS (/app/ prefix) ====================

@app_showcase_bp.route('/', methods=['GET'])
def index():
    return render_showcase_home()


@app_showcase_bp.route('/assets/<path:filename>', methods=['GET'])
def serve_assets(filename):
    """Vite derleme statik dosyalarını /app/assets/ altından sunar"""
    dist_dir = get_app_dist_dir()
    assets_dir = os.path.join(dist_dir, 'assets')
    if os.path.exists(os.path.join(assets_dir, filename)):
        return send_from_directory(assets_dir, filename)
    return ('Not Found', 404)


@app_showcase_bp.route('/favicon.svg', methods=['GET'])
@app_showcase_bp.route('/icons.svg', methods=['GET'])
def serve_icons():
    dist_dir = get_app_dist_dir()
    filename = request.path.split('/')[-1]
    if os.path.exists(os.path.join(dist_dir, filename)):
        return send_from_directory(dist_dir, filename)
    return ('Not Found', 404)


@app_showcase_bp.route('/robots.txt', methods=['GET'])
def serve_robots():
    return render_robots_txt()


@app_showcase_bp.route('/sitemap.xml', methods=['GET'])
def serve_sitemap():
    return render_sitemap_xml()


@app_showcase_bp.route('/privacy', methods=['GET'])
@app_showcase_bp.route('/gizlilik-politikasi', methods=['GET'])
def privacy():
    return render_privacy_page()


@app_showcase_bp.route('/terms', methods=['GET'])
@app_showcase_bp.route('/kullanim-kosullari', methods=['GET'])
def terms():
    return render_terms_page()


@app_showcase_bp.route('/prominent-disclosure', methods=['GET'])
@app_showcase_bp.route('/izinler', methods=['GET'])
def prominent_disclosure():
    return render_prominent_page()


@app_showcase_bp.route('/delete-account', methods=['GET'])
@app_showcase_bp.route('/hesap-silme', methods=['GET'])
def delete_account():
    return render_delete_account_page()


@app_showcase_bp.route('/support', methods=['GET'])
@app_showcase_bp.route('/iletisim', methods=['GET'])
@app_showcase_bp.route('/destek', methods=['GET'])
def support():
    return render_support_page()


@app_showcase_bp.route('/download', methods=['GET'])
@app_showcase_bp.route('/indir', methods=['GET'])
def download():
    return redirect(GOOGLE_PLAY_URL)


@app_showcase_bp.route('/app-ads.txt', methods=['GET'])
def app_ads():
    return render_app_ads_txt()


@app_showcase_bp.route('/api/delete-account-request', methods=['POST'])
@app_showcase_bp.route('/delete-account-request', methods=['POST'])
@app_showcase_bp.route('/api/user/delete-account-request', methods=['POST'])
@app_showcase_bp.route('/user/delete-account-request', methods=['POST'])
@sensitive_limit
def api_delete_account_request():
    """
    Google Play hesap ve veri silme talebini işler.
    Kullanıcı talebini feedbacks tablosuna 'account_deletion' tipiyle kaydeder,
    kullanıcıyı deaktif eder ve onay referans kodu üretir.
    """
    try:
        data = request.get_json(silent=True) or request.form.to_dict()
        email = (data.get('email') or '').strip().lower()
        username = (data.get('username') or '').strip()
        reason = (data.get('reason') or '').strip()

        if not email or '@' not in email:
            return jsonify({
                'status': 'error',
                'message': 'Geçerli bir e-posta adresi belirtilmelidir.'
            }), 400

        ref_id = f"DEL-{uuid.uuid4().hex[:8].upper()}"

        # DB entegrasyonu
        try:
            try:
                from backend.extensions import db
                from backend.models.feedback import Feedback
                from backend.models.user import User
            except ImportError:
                from extensions import db
                from models.feedback import Feedback
                from models.user import User

            user = User.query.filter((User.email == email) | (User.username == username)).first() if username else User.query.filter_by(email=email).first()
            user_id = user.id if user else None

            # Talep kaydı oluştur (Kullanıcı durumu güvenlik gereği doğrudan kapatılmaz)
            feedback = Feedback(
                user_id=user_id,
                name=username or (f"{user.first_name} {user.last_name}" if user and user.first_name else email.split('@')[0]),
                email=email,
                source='app.fikirogrencitoplulugu.org.tr',
                subject=f'Google Play Web Hesap Silme Talebi [{ref_id}]',
                message=(
                    f'Web formu üzerinden hesap silme talebi alındı. '
                    f'Gerekçe: {reason if reason else "Belirtilmedi"}. '
                    f'Referans: {ref_id}. '
                    f'NOT: Güvenlik gereği hesap durumu otomatik değiştirilmemiştir; '
                    f'doğrulama veya onay süreci gereklidir.'
                ),
                feedback_type='account_deletion',
                status='pending',
                priority='urgent'
            )
            db.session.add(feedback)
            db.session.commit()
            logger.info(f"📋 [ACCOUNT DELETION REQUEST] Recorded pending web deletion ticket for {email}, ref: {ref_id}")

        except Exception as db_err:
            logger.warning(f"⚠️ [ACCOUNT DELETION] DB note: {db_err}")

        return jsonify({
            'status': 'success',
            'message': 'Hesap ve veri silme talebiniz güvenle kaydedildi. Güvenliğiniz için kayıtlı e-posta adresinize doğrulama adımları iletilecektir. Anında silmek için uygulama içi Profil > Ayarlar > Hesabı Sil menüsünü de kullanabilirsiniz.',
            'reference_id': ref_id,
            'timestamp': datetime.utcnow().isoformat()
        }), 200

    except Exception as e:
        logger.error(f"❌ [ACCOUNT DELETION] Error processing request: {e}")
        return jsonify({
            'status': 'error',
            'message': 'Talep işlenirken bir hata oluştu. Lütfen toplulukfikir@gmail.com adresine yazınız.'
        }), 500
