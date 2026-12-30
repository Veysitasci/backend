# -*- coding: utf-8 -*-
"""
Islamic App Backend - Production Ready
✅ Comprehensive logging
✅ Error tracking
✅ Request/Response logging
✅ CORS properly configured
"""
import os
import re
import sys
import logging
from datetime import datetime
from flask import Flask, jsonify, send_from_directory, request, g, abort, Response
from flask_cors import CORS
from flask_compress import Compress
from dotenv import load_dotenv
import traceback
import ssl
from werkzeug.middleware.proxy_fix import ProxyFix
# .env dosyasını uygulama dizininden yükle
BASE_DIR = os.path.dirname(os.path.abspath(__file__))
PARENT_DIR = os.path.dirname(BASE_DIR)
if PARENT_DIR not in sys.path:
    sys.path.insert(0, PARENT_DIR)
if BASE_DIR not in sys.path:
    sys.path.insert(0, BASE_DIR)

# 'backend' modülünü root dizine bağla (Render/Cloud/Docker uyumluluğu için)
if 'backend' not in sys.modules:
    import types
    backend_pkg = types.ModuleType('backend')
    backend_pkg.__path__ = [BASE_DIR]
    backend_pkg.__file__ = os.path.join(BASE_DIR, '__init__.py')
    sys.modules['backend'] = backend_pkg

load_dotenv(os.path.join(BASE_DIR, '.env'))


# ==================== LOGGING SETUP ====================
IS_SERVERLESS = bool(os.getenv('VERCEL') or os.getenv('AWS_LAMBDA_FUNCTION_NAME'))
try:
    from backend.utils.logger import ColoredConsoleFormatter, setup_backend_logging
except ImportError:
    from utils.logger import ColoredConsoleFormatter, setup_backend_logging

# Console handler (Renkli ve sade terminal çıktısı)
console_handler = logging.StreamHandler(sys.stdout)
console_handler.setLevel(logging.INFO if IS_SERVERLESS else logging.DEBUG)
console_handler.setFormatter(ColoredConsoleFormatter())

log_handlers = [console_handler]
if not IS_SERVERLESS:
    os.makedirs('logs', exist_ok=True)
    from logging.handlers import RotatingFileHandler
    file_handler = RotatingFileHandler(
        'logs/app.log', encoding='utf-8',
        maxBytes=10 * 1024 * 1024,  # 10MB per file
        backupCount=5
    )
    file_handler.setLevel(logging.INFO)
    file_formatter = logging.Formatter(
        '%(asctime)s - %(name)s - %(levelname)s - [%(filename)s:%(lineno)d] - %(message)s'
    )
    file_handler.setFormatter(file_formatter)
    log_handlers.append(file_handler)

# Root logger yapılandırması
logging.basicConfig(
    level=logging.INFO,
    handlers=log_handlers
)

# Gürültülü kütüphaneleri sustur
setup_backend_logging()

logger = logging.getLogger("backend")

def create_app():
    """Flask uygulaması oluştur"""
    
    app = Flask(__name__)
    
    # ProxyFix ara yazılımı - Cloudflare/Proxy başlıklarını okumak için
    app.wsgi_app = ProxyFix(app.wsgi_app, x_proto=1, x_host=1)

    # Private Hugging Face Space + Cloudflare Worker proxy kullanıldığında
    # Cloudflare'in X-User-Authorization başlığına taşıdığı kullanıcı JWT'sini geri yükler.
    _inner_wsgi = app.wsgi_app
    def _restore_user_auth_wsgi(environ, start_response):
        forwarded_auth = environ.get('HTTP_X_USER_AUTHORIZATION')
        if forwarded_auth:
            environ['HTTP_AUTHORIZATION'] = forwarded_auth
        return _inner_wsgi(environ, start_response)
    app.wsgi_app = _restore_user_auth_wsgi
    
    # ==================== CONFIG ====================
    from backend.config import config
    env = os.getenv('FLASK_ENV', 'production')
    app.config.from_object(config[env])
    
    logger.info(f"🚀 FLASK APP STARTING | Ortam: {env} | DB: {'PostgreSQL' if 'postgresql' in app.config['SQLALCHEMY_DATABASE_URI'] else 'SQLite'} | Debug: {app.config['DEBUG']}")
    
    # ==================== EXTENSIONS ====================
    from backend.extensions import db, cache, request_tracker, db_circuit, external_api_circuit
    db.init_app(app)
    
    _run_startup_migrations = os.getenv(
        'RUN_STARTUP_MIGRATIONS',
        'false' if IS_SERVERLESS else 'true'
    ).lower() == 'true'

    # Veritabanı tablolarını oluştur (serverless cold start'ta atlanır, tek seferlik migration script'iyle çalışır)
    if _run_startup_migrations:
        with app.app_context():
            # Modelleri db.create_all() öncesinde yükle (aksi halde ilk kurulumda badge/lock_screen_image tablosu bulunamaz)
            try:
                from backend.models import user as _m_user, event as _m_event, lock_screen_image as _m_ls  # noqa: F401
            except Exception:
                pass
            try:
                from backend.models import pet as _m_pet  # noqa: F401  (user_pet tablosu)
            except Exception as e:
                logger.warning(f"Pet modeli yüklenemedi: {e}")
            db.create_all()
            
            # Check and add Telegram & OAuth columns if they don't exist
            try:
                from sqlalchemy import inspect, text
                inspector = inspect(db.engine)
                if 'user' in inspector.get_table_names():
                    existing_cols = {c['name'] for c in inspector.get_columns('user')}
                    cols_to_add = [
                        ('telegram_id', 'VARCHAR(50)'),
                        ('telegram_otp', 'VARCHAR(10)'),
                        ('telegram_otp_expires_at', 'TIMESTAMP'),
                        ('github_id', 'VARCHAR(100)'),
                        ('apple_id', 'VARCHAR(100)'),
                        ('discord_id', 'VARCHAR(100)'),
                        ('is_2fa_enabled', 'BOOLEAN DEFAULT 0'),
                        ('push_2fa_enabled', 'BOOLEAN DEFAULT 0'),
                        ('two_fa_method', "VARCHAR(20) DEFAULT 'email'"),
                        ('last_telegram_activity_at', 'TIMESTAMP')
                    ]
                    for col_name, col_type in cols_to_add:
                        if col_name not in existing_cols:
                            db.session.execute(text(f'ALTER TABLE "user" ADD COLUMN {col_name} {col_type};'))
                    db.session.commit()

                if 'user_badge' in inspector.get_table_names():
                    badge_cols = {c['name'] for c in inspector.get_columns('user_badge')}
                    if 'is_celebrated' not in badge_cols:
                        db.session.execute(text('ALTER TABLE user_badge ADD COLUMN is_celebrated BOOLEAN DEFAULT 0;'))
                        db.session.commit()

                all_tables = set(inspector.get_table_names())
                if 'user_quiz_stats' not in all_tables:
                    db.session.execute(text("""
                        CREATE TABLE IF NOT EXISTS user_quiz_stats (
                            user_id INTEGER PRIMARY KEY,
                            total_quizzes INTEGER NOT NULL DEFAULT 0,
                            total_correct INTEGER NOT NULL DEFAULT 0,
                            total_wrong INTEGER NOT NULL DEFAULT 0,
                            total_points INTEGER NOT NULL DEFAULT 0,
                            daily_quizzes INTEGER NOT NULL DEFAULT 0,
                            daily_correct INTEGER NOT NULL DEFAULT 0,
                            daily_wrong INTEGER NOT NULL DEFAULT 0,
                            daily_points INTEGER NOT NULL DEFAULT 0,
                            last_daily_reset DATE,
                            updated_at TIMESTAMP
                        );
                    """))
                    db.session.commit()

                if 'user_game_stats' not in all_tables:
                    is_sqlite = 'sqlite' in str(db.engine.url)
                    id_col = "id INTEGER PRIMARY KEY AUTOINCREMENT" if is_sqlite else "id SERIAL PRIMARY KEY"
                    db.session.execute(text(f"""
                        CREATE TABLE IF NOT EXISTS user_game_stats (
                            {id_col},
                            user_id INTEGER NOT NULL,
                            game_id VARCHAR(50) NOT NULL,
                            total_plays INTEGER NOT NULL DEFAULT 0,
                            best_score INTEGER NOT NULL DEFAULT 0,
                            total_score INTEGER NOT NULL DEFAULT 0,
                            daily_plays INTEGER NOT NULL DEFAULT 0,
                            daily_best_score INTEGER NOT NULL DEFAULT 0,
                            last_daily_reset DATE,
                            last_played_at TIMESTAMP,
                            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                            updated_at TIMESTAMP,
                            UNIQUE(user_id, game_id)
                        );
                    """))
                    db.session.commit()

                if 'feedbacks' in all_tables:
                    fb_cols = {c['name'] for c in inspector.get_columns('feedbacks')}
                    if 'source' not in fb_cols:
                        db.session.execute(text('ALTER TABLE feedbacks ADD COLUMN source VARCHAR(50);'))
                        db.session.commit()

                if 'bug_reports' in all_tables:
                    br_cols = {c['name'] for c in inspector.get_columns('bug_reports')}
                    if 'source' not in br_cols:
                        db.session.execute(text('ALTER TABLE bug_reports ADD COLUMN source VARCHAR(50);'))
                        db.session.commit()
            except Exception as e:
                db.session.rollback()
                logger.warning(f"⚠️ Column verification notice: {e}")

            # Rozetleri otomatik oluştur
            try:
                from backend.utils.gamification import seed_quran_badges
                seed_quran_badges(db)
            except Exception as e:
                logger.error(f"Failed to seed badges: {e}")
            
            # Kilit ekranı görsellerini otomatik çek (ilk başlangıç)
            try:
                from backend.services.unsplash_service import seed_initial_lock_screen_images
                seed_initial_lock_screen_images()
            except Exception as e:
                logger.error(f"Failed to seed lock screen images: {e}")
    
    # Database baglanti testi (serverless ortamda ilk sorguda lazy bağlanır)
    if not IS_SERVERLESS:
        with app.app_context():
            try:
                db.engine.connect()
                db_circuit.record_success()
                logger.info("Database connection successful")
            except Exception as e:
                db_circuit.record_failure()
                logger.error(f"Database connection failed: {e}")
                raise
    
    # ==================== RATE LIMITING ====================
    from backend.extensions import limiter
    limiter.init_app(app)
    logger.info("Rate limiting initialized")
    
    # ==================== SCANNER / BOT BLOCKER ====================
    BLOCKED_USER_AGENTS = ['l9explore', 'zgrab', 'masscan', 'nuclei', 'httpx', 'gobuster', 'dirbuster', 'nikto', 'sqlmap', 'nmap']
    BLOCKED_PATH_PATTERNS = ['.env', '.git/', '.aws/', '.ssh/', '.htaccess', '.htpasswd', 'wp-admin', 'wp-login', 'wp-content', 'phpinfo', 'phpmyadmin', 'docker-compose', 'config.json', '.svn/']

    @app.before_request
    def block_scanners():
        """Bilinen güvenlik tarayıcılarını ve hassas dosya problarını erken aşamada engelle."""
        ua = (request.headers.get('User-Agent') or '').lower()
        path = request.path.lower()

        # Bilinen scanner user-agent'ları engelle
        for blocked_ua in BLOCKED_USER_AGENTS:
            if blocked_ua in ua:
                logger.warning(f"🛡️ [SCANNER BLOCKED] UA: {ua[:60]}, IP: {request.remote_addr}, Path: {path}")
                return '', 403

        # Hassas dosya/dizin taramalarını engelle (API dışı yollar)
        if not path.startswith('/api/'):
            for pattern in BLOCKED_PATH_PATTERNS:
                if pattern in path:
                    logger.warning(f"🛡️ [PROBE BLOCKED] Path: {path}, IP: {request.remote_addr}")
                    return '', 403

        return None

    # ==================== STRESS RESILIENCE MIDDLEWARE ====================
    @app.before_request
    def stress_resilience_check():
        """Request kabul kontrolu - overload korumasive timeout."""
        import time
        g.request_start_time = time.time()
        
        # Health check icin hizli gecis
        if request.path in ['/health', '/api/health', '/api/system/keep-alive']:
            return None
        
        # Concurrent request limiti kontrolu
        if not request_tracker.acquire():
            logger.warning(
                f"[OVERLOAD] Request reddedildi - Aktif: {request_tracker.active_count}, "
                f"IP: {request.remote_addr}, Path: {request.path}"
            )
            return jsonify({
                'error': 'Service Temporarily Unavailable',
                'message': 'Sunucu yogun, lutfen biraz sonra tekrar deneyin',
                'retry_after': 5
            }), 503
        
        return None
    
    @app.after_request
    def stress_resilience_response(response):
        """Request tamamlandi - tracker'i guncelle ve sure hesapla."""
        import time
        
        # Health check'ler tracker'da degil
        if request.path not in ['/health', '/api/health', '/api/system/keep-alive']:
            request_tracker.release()
        
        # Response suresi header'i ekle (debug/monitoring icin)
        start_time = getattr(g, 'request_start_time', None)
        if start_time:
            elapsed_ms = round((time.time() - start_time) * 1000, 2)
            response.headers['X-Response-Time'] = f"{elapsed_ms}ms"
            
            # Yavas request uyarisi (>5sn)
            if elapsed_ms > 5000:
                logger.warning(
                    f"[SLOW-REQUEST] {request.method} {request.path} "
                    f"suresi: {elapsed_ms}ms - IP: {request.remote_addr}"
                )
        
        return response

    # ==================== IP BAN CHECK (CACHED) ====================
    # Yasaklı IP'leri 60sn cache'le — her istekte DB sorgusu yapılmaz
    _banned_ip_cache = {}
    _banned_ip_cache_ttl = 60  # saniye
    
    @app.before_request
    def check_ip_ban():
        # Statik dosyalar ve bazı yollar için kontrolü atla
        if request.path.startswith('/uploads') or request.path.startswith('/static'):
            return
        
        client_ip = request.remote_addr
        # Cloudflare veya Proxy arkasındaysak gerçek IP'yi al
        if request.headers.get('CF-Connecting-IP'):
            client_ip = request.headers.get('CF-Connecting-IP')
        elif request.headers.get('X-Forwarded-For'):
            client_ip = request.headers.get('X-Forwarded-For').split(',')[0].strip()

        # Localhost ve güvenli IP'leri atla
        if client_ip in ['127.0.0.1', '::1']:
            return

        # In-memory cache kontrolü (DB sorgusundan önce)
        import time as _time
        _cache_entry = _banned_ip_cache.get(client_ip)
        _now = _time.time()
        
        if _cache_entry is not None:
            if _now - _cache_entry['checked_at'] < _banned_ip_cache_ttl:
                if _cache_entry['banned']:
                    return jsonify({
                        "message": "Erişim kısıtlandı (IP Ban)",
                        "reason": _cache_entry.get('reason', ''),
                        "ip": client_ip
                    }), 403
                return  # Cache'de temiz IP — geç
            else:
                del _banned_ip_cache[client_ip]  # Cache süresi dolmuş
        
        from backend.models.user import BannedIP
        from backend.extensions import db
        
        is_banned = BannedIP.query.filter_by(ip_address=client_ip).first()
        
        if is_banned:
            if is_banned.is_expired():
                db.session.delete(is_banned)
                db.session.commit()
                _banned_ip_cache[client_ip] = {'banned': False, 'checked_at': _now}
                return
            
            _banned_ip_cache[client_ip] = {'banned': True, 'reason': is_banned.reason, 'checked_at': _now}
            logger.warning(f"🚫 [SECURITY] Banned IP blocked - IP: {client_ip}, Reason: {is_banned.reason}")
            return jsonify({
                "message": "Erişim kısıtlandı (IP Ban)",
                "reason": is_banned.reason,
                "ip": client_ip
            }), 403
        else:
            _banned_ip_cache[client_ip] = {'banned': False, 'checked_at': _now}
    
    # ==================== CORS ====================
    allowed_origins = app.config['ALLOWED_ORIGINS']
    logger.info(f"🌐 CORS Allowed Origins: {allowed_origins}")
    
    # CORS yapılandırması - mobil uygulamalar için optimize
    CORS(
        app,
        origins=allowed_origins,
        allow_headers=app.config['CORS_ALLOW_HEADERS'],
        methods=app.config['CORS_METHODS'],
        supports_credentials=app.config['CORS_SUPPORTS_CREDENTIALS'],
        expose_headers=app.config.get('CORS_EXPOSE_HEADERS', []),
        max_age=app.config.get('CORS_MAX_AGE', 86400)
    )
    
    # Mobil uygulamalardan gelen istekler için ek CORS headers
    @app.after_request
    def add_cors_headers(response):
        """Tüm response'lara CORS header'ları ekle"""
        # Mobil uygulamalar için Origin kontrolü (null veya olmayabilir)
        origin = request.headers.get('Origin')
        
        # Mobil uygulama istekleri için (Origin yoksa veya null ise)
        if not origin or origin == 'null':
            # X-App-Client header'ı varsa mobil uygulama
            # NOT: null origin için wildcard (*) yerine explicit null kullanmıyoruz
            # Mobil uygulamalar origin göndermez, bu yüzden sadece header'lar eklenir
            if request.headers.get('X-App-Client') == 'FIKIR-Mobile-App':
                # Mobil uygulama - credentials yoksa * kabul edilebilir
                # ama null origin ise güvenlik için boş bırakıyoruz
                if not origin:  # origin yok (mobil) - * ok
                    response.headers['Access-Control-Allow-Origin'] = '*'
                # origin == 'null' ise (iframe/redirect) - engelle, * verme
                response.headers['Access-Control-Allow-Headers'] = ', '.join(app.config['CORS_ALLOW_HEADERS'])
                response.headers['Access-Control-Allow-Methods'] = ', '.join(app.config['CORS_METHODS'])
        
        # Web origin'ler için explicit header ekle (CORS fail durumlarında bile)
        origin = request.headers.get('Origin')
        if origin and origin in ALLOWED_WEB_ORIGINS:
            response.headers['Access-Control-Allow-Origin'] = origin
            response.headers['Access-Control-Allow-Credentials'] = 'true'
            response.headers['Access-Control-Allow-Headers'] = ', '.join(app.config['CORS_ALLOW_HEADERS'])
            response.headers['Access-Control-Allow-Methods'] = ', '.join(app.config['CORS_METHODS'])

        # ==================== SECURITY HEADERS ====================
        # Temel güvenlik
        response.headers['X-Content-Type-Options'] = 'nosniff'
        if request.path.startswith('/api/'):
            response.headers['X-Frame-Options'] = 'DENY'
        else:
            # Telegram WebApp Modal desteği için (iFrame embedding)
            response.headers.pop('X-Frame-Options', None)
        response.headers['X-XSS-Protection'] = '1; mode=block'
        
        # HSTS - HTTPS zorunlu kıl (1 yıl, subdomain dahil)
        # Tarayıcıya "bu siteye sadece HTTPS ile bağlan" der
        response.headers['Strict-Transport-Security'] = 'max-age=31536000; includeSubDomains; preload'
        
        # Content-Security-Policy - Portal desteği için düzenlendi
        if request.path.startswith('/api/'):
            # API için hala kısıtlayıcı
            csp = (
                "default-src 'none'; "
                "frame-ancestors 'none'; "
                "base-uri 'none'; "
                "form-action 'self'"
            )
        else:
            # Portal (React SPA) için gerekli olan izinler - Telegram WebApp Modal desteği dahil
            csp = (
                "default-src 'self'; "
                "script-src 'self' 'unsafe-inline' https://static.cloudflareinsights.com https://accounts.google.com https://challenges.cloudflare.com https://telegram.org; "
                "style-src 'self' 'unsafe-inline' https://fonts.googleapis.com; "
                "img-src 'self' data: https:; "
                "font-src 'self' data: https://fonts.gstatic.com; "
                "connect-src 'self' https://api.dolunaydigital.com https://backend-ayqe.onrender.com https://api.fikirogrencitoplulugu.org.tr https://www.googleapis.com https://challenges.cloudflare.com; "
                "frame-src 'self' https://challenges.cloudflare.com https://accounts.google.com; "
                "media-src 'self' blob: https://us.aws.cdn.hf.co https://cdn.islamic.network https:; "
                "worker-src 'self' blob:; "
                "manifest-src 'self'; "
                "frame-ancestors 'self' https://web.telegram.org https://*.telegram.org https://telegram.org; "
                "base-uri 'self'; "
                "form-action 'self'"
            )
        response.headers['Content-Security-Policy'] = csp
        
        # Referrer-Policy - hassas URL bilgilerini sızdırmayı engelle
        response.headers['Referrer-Policy'] = 'strict-origin-when-cross-origin'
        
        # Permissions-Policy - gereksiz tarayıcı API'lerini kapat
        response.headers['Permissions-Policy'] = (
            'camera=(), microphone=(), geolocation=(), '
            'interest-cohort=(), payment=(), usb=(), '
            'accelerometer=(), gyroscope=(), magnetometer=()'
        )
        
        # Cache-Control - Salt-okunur public endpoint'lerde Edge CDN cache, hassas API'lerde no-store
        if request.path.startswith('/api/'):
            _long_cache_prefixes = (
                '/api/locations/',
                '/api/fikir/history/',
                '/api/hadith/',
                '/api/quran/translations/',
                '/api/quran/reciters/',
                '/api/audio/quran/reciters',
                '/api/notification-sounds',
            )
            _short_cache_prefixes = (
                '/api/announcements',
                '/api/v2/museums',
                '/api/lock-screens',
                '/api/wallpapers',
                '/api/dashboard/content',
                '/api/weather',
            )
            # Rastgele içerik saklanırsa kullanıcı bir saat boyunca hep aynı hadisi görür
            _is_random = request.path.endswith('/random')
            if request.method == 'GET' and response.status_code < 400 and not _is_random and request.path.startswith(_long_cache_prefixes):
                response.headers['Cache-Control'] = 'public, max-age=3600, s-maxage=86400, stale-while-revalidate=604800'
            elif request.method == 'GET' and response.status_code < 400 and request.path.startswith(_short_cache_prefixes):
                response.headers['Cache-Control'] = 'public, max-age=300, s-maxage=600, stale-while-revalidate=3600'
            else:
                response.headers['Cache-Control'] = 'no-store, no-cache, must-revalidate, max-age=0'
                response.headers['Pragma'] = 'no-cache'
                response.headers['Expires'] = '0'
        elif (
            request.path.startswith('/assets/')
            and response.status_code in (200, 304)
            and re.search(r'-[A-Za-z0-9_-]{8}\.[a-z0-9]+$', request.path)
            and not (response.content_type or '').startswith('text/html')
        ):
            # Adında içerik özeti olan derleme dosyaları hiç değişmez; yeni derleme yeni ad üretir.
            # Silinmiş bir dosya yerine dönen index.html saklanmaz.
            response.headers['Cache-Control'] = 'public, max-age=31536000, immutable'
        
        return response
    
    # ==================== RESPONSE COMPRESSION ====================
    # Gzip/Brotli compression - Response boyutunu %70-80 azaltır
    Compress(app)
    logger.info("✅ Response compression enabled (Gzip/Brotli)")
    
    # ==================== HTTPS ENFORCEMENT (Production) ====================
    # HTTPS kontrolü geçici olarak devre dışı bırakıldı
    # if not app.config.get('DEBUG', False):
    #     @app.before_request
    #     def force_https():
    #         """Production'da HTTPS zorunlu"""
    #         # X-Forwarded-Proto header'ı (proxy/load balancer arkasında)
    #         if request.headers.get('X-Forwarded-Proto') == 'https':
    #             return
    #         
    #         # Direkt HTTPS kontrolü
    #         if not request.is_secure and request.url.startswith('http://'):
    #             # Health check endpoint'i hariç
    #             if request.path not in ['/health', '/api/health']:
    #                 logger.warning(f"⚠️ [SECURITY] Non-HTTPS request blocked: {request.url}")
    #                 return jsonify({
    #                     'error': 'HTTPS required',
    #                     'message': 'This API requires HTTPS connection'
    #                 }), 403
    
    # ==================== REQUEST/RESPONSE LOGGING ====================
    
    # Public endpoint'ler (güvenlik kontrolünden muaf)
    # Sadece gerçekten public olan endpoint'ler (health check, favicon, API root, notification sounds)
    PUBLIC_ENDPOINTS = [
        '/health', 
        '/api/health', 
        '/api/system/keep-alive',
        '/api', 
        '/api/fikir',
        '/',                         # Portal Root / Server Dashboard
        '/favicon.ico', 
        '/api/notification-sounds',  # Bildirim sesleri listesi
        # FİKİR Mobil Uygulama & Google Play Politika Sayfaları (Sadece Statik HTML / Bilgilendirme)
        '/app',
        '/privacy',
        '/gizlilik-politikasi',
        '/terms',
        '/kullanim-kosullari',
        '/delete-account',
        '/hesap-silme',
        '/prominent-disclosure',
        '/izinler',
        '/support',
        '/destek',
        '/iletisim',
        '/download',
        '/indir',
        '/app-ads.txt',
        '/robots.txt',
        '/sitemap.xml',
        '/delete-account-request',
        '/api/delete-account-request',
    ]
    
    # Prefix ile başlayan public endpoint'ler (Sadece SSL doğrulaması ve statik web rotaları)
    PUBLIC_PREFIXES = [
        '/.well-known/acme-challenge/',  # SSL yenileme (cPanel AutoSSL)
        '/app/',                        # Mobil uygulama tanıtım ve politika rotaları
    ]
    
    # İzin verilen web siteleri (Origin bazlı kontrol)
    ALLOWED_WEB_ORIGINS = [
        'https://api.dolunaydigital.com',  # Yeni API adresi
        'https://fikirogrencitoplulugu.org.tr',
        'https://www.fikirogrencitoplulugu.org.tr',
        'https://quran.fikirogrencitoplulugu.org.tr',
        'https://api.fikirogrencitoplulugu.org.tr',  # Kendi domainine izin ver
        'https://app.fikirogrencitoplulugu.org.tr',  # Mobil Uygulama Showcase & Play Store Domaini
        'http://app.fikirogrencitoplulugu.org.tr',
        'http://localhost:3000',  # Geliştirme ortamı için
        'http://localhost:3001',  # Geliştirme ortamı için (React/Next ikincil port)
        'http://localhost:3002',  # Geliştirme ortamı için
        'http://127.0.0.1:3000',  # Geliştirme ortamı için
        'http://127.0.0.1:3001',  # Geliştirme ortamı için
        'http://127.0.0.1:3002',  # Geliştirme ortamı için
        'http://localhost:5173',  # Vite geliştirme ortamı için
        'http://127.0.0.1:5173',  # Vite geliştirme ortamı için
        'http://localhost:5000',  # Backend test için
        'http://127.0.0.1:5000',  # Backend test için
        'http://localhost:5174',
        'http://127.0.0.1:5174',
        'http://localhost:5175',
        'http://127.0.0.1:5175',
    ]
    _render_ext_origin = (os.getenv('RENDER_EXTERNAL_URL') or '').strip().rstrip('/')
    if _render_ext_origin and _render_ext_origin not in ALLOWED_WEB_ORIGINS:
        ALLOWED_WEB_ORIGINS.append(_render_ext_origin)
    
    @app.before_request
    def security_check():
        """Frontend güvenlik kontrolü - Sadece mobil uygulamadan veya izin verilen web sitelerinden gelen isteklere izin ver"""
        # Public endpoint'ler için kontrol yapma
        if request.path in PUBLIC_ENDPOINTS or not request.path.startswith('/api'):
            return None
        
        # Prefix ile başlayan public endpoint'ler için kontrol yapma
        for prefix in PUBLIC_PREFIXES:
            if request.path.startswith(prefix):
                return None

        if request.path.startswith('/uploads/notife_sounds/'):
            return None
        
        # OPTIONS request'leri (CORS preflight) için kontrol yapma
        if request.method == 'OPTIONS':
            return None
        
        # Origin kontrolü - İzin verilen web sitelerinden gelen isteklere izin ver
        origin = request.headers.get('Origin')
        if origin and origin in ALLOWED_WEB_ORIGINS:
            # Web sitesinden gelen istek - izin ver
            logger.info(f"✅ [SECURITY] Allow Origin: {origin}, Path: {request.path}")
            return None
        
        if origin:
            logger.warning(f"⚠️ [SECURITY] Unregistered Origin: {origin}, Path: {request.path}")
        
        def get_forbidden_response(path, detail=""):
            if path.startswith('/api/fikir/'):
                message = 'Bu API uç noktasına quran.fikirogrencitoplulugu.org.tr adresinden veya geçerli API anahtarıyla bağlanın.'
            else:
                message = 'Bu API dış erişime kapatılmıştır. Sadece FİKİR Kuran Web sitesi üzerinden erişebilirsiniz.'
            
            if detail:
                message = f"{message} ({detail})"
                
            return jsonify({
                'error': 'Forbidden',
                'message': message,
                'status': 403
            }), 403

        # ✅ Yetkilendirme başlığı (Authorization header)
        auth_header = request.headers.get('Authorization', '')

        # ✅ Keep-Alive Secret kontrolü (GitHub Actions Cron - Güvenlik Duvarı Kapsamında)
        if request.path == '/api/system/keep-alive':
            import hmac
            _keep_alive_secret = os.getenv('KEEP_ALIVE_SECRET', '')
            _keep_alive_key = request.headers.get('X-Keep-Alive-Key')
            if not _keep_alive_key and auth_header.startswith('Bearer '):
                _keep_alive_key = auth_header.replace('Bearer ', '').strip()

            if _keep_alive_secret and _keep_alive_key and hmac.compare_digest(str(_keep_alive_key), str(_keep_alive_secret)):
                logger.info(f'✅ [SECURITY] Keep-alive secret allowed - IP: {request.remote_addr}')
                return None
            else:
                logger.warning(f'🚫 [SECURITY] Unauthorized keep-alive request blocked - IP: {request.remote_addr}')
                return get_forbidden_response(request.path, 'Geçersiz veya yetkisiz keep-alive anahtarı')

        # API Key ve Master Token kontrolü (Developer API ve Master bypass)
        # Client header kontrolünden önce yapılır (Harici API istekleri için)
        api_key = request.headers.get('X-Fikir-Token')
        if not api_key and auth_header.startswith('Bearer '):
            bearer = auth_header.replace('Bearer ', '').strip()
            # Üç parçalı değer kullanıcı oturumudur (JWT), API anahtarı değildir; aşağıdaki
            # istemci kontrolüne devam eder
            if bearer.count('.') != 2:
                api_key = bearer

        # ✅ Master token bypass (internal bot/admin kullanımı için)
        import hmac
        _master_token = os.getenv('MASTER_API_TOKEN', '')
        if _master_token and api_key and hmac.compare_digest(api_key, _master_token):
            logger.info(f"✅ [SECURITY] Master token bypass allowed - IP: {request.remote_addr}, Path: {request.path}")
            return None

        # ✅ API Key kontrolü - Developer API için geçerli API key kabul et
        if api_key:
            try:
                from backend.models.user import User
                user = User.query.filter_by(api_key=api_key).first()
                if user and user.is_active:
                    logger.info(f"✅ [SECURITY] API Key valid - User: {user.username}, IP: {request.remote_addr}, Path: {request.path}")
                    request.api_user = user
                    return None
                elif user and not user.is_active:
                    logger.warning(f"🚫 [SECURITY] Inactive API Key - User: {user.username}, IP: {request.remote_addr}")
                    return get_forbidden_response(request.path, "Hesap aktif değil")
                else:
                    logger.warning(f"🚫 [SECURITY] Invalid API Key - IP: {request.remote_addr}, Path: {request.path}")
                    return get_forbidden_response(request.path, "Geçersiz API anahtarı")
            except Exception as e:
                logger.error(f"❌ [SECURITY] API Key validation error: {e}")

        # Mobil ve Web uygulama header kontrolü
        app_client = request.headers.get('X-App-Client')
        allowed_clients = ['FIKIR-Mobile-App', 'FIKIR-Web-App', 'FIKIR-Quran-API', 'FIKIR-Telegram-Bot', 'FIKIR-Keep-Alive']
        
        # Eğer header yoksa veya yanlışsa, isteği reddet
        if not app_client or app_client not in allowed_clients:
            logger.warning(f"🚫 [SECURITY] Unauthorized request blocked - IP: {request.remote_addr}, Path: {request.path}, Client: {app_client}, User-Agent: {request.headers.get('User-Agent', 'Unknown')}")
            if not app_client:
                logger.debug(f"🔍 [SECURITY] Missing Client - All Headers: {dict(request.headers)}")
            return get_forbidden_response(request.path, "Geçersiz istemci (Client)")
        
        # App-level token kontrolü (X-App-Token)
        app_token = request.headers.get('X-App-Token')
        if not app_token:
            logger.warning(f"🚫 [SECURITY] App token eksik - IP: {request.remote_addr}, Path: {request.path}")
            return get_forbidden_response(request.path, "App token gerekli")
        
        # Token'ı validate et
        try:
            try:
                from backend.utils.app_token import validate_app_token
            except ImportError:
                from utils.app_token import validate_app_token
            validation_result = validate_app_token(app_token)
            
            if not validation_result['valid']:
                error_msg = validation_result.get('error', 'Bilinmeyen hata')
                device_id_preview = validation_result.get('device_id', '')[:8] if validation_result.get('device_id') else 'N/A'
                logger.warning(f"🚫 [SECURITY] Geçersiz app token - IP: {request.remote_addr}, Path: {request.path}, Error: {error_msg}, Device ID: {device_id_preview}...")
                logger.debug(f"🔍 [SECURITY] Token: {app_token[:50]}...")  # İlk 50 karakteri logla (debug için)
                return get_forbidden_response(request.path, f"Geçersiz app token: {error_msg}")
            
            # Token geçerli - request'e device_id ekle (loglama için)
            request.device_id = validation_result.get('device_id')
            
        except ImportError:
            # app_token modülü yoksa sadece uyarı ver, isteği geçir
            logger.warning("⚠️ [SECURITY] app_token modülü bulunamadı, token validation atlandı")
        except Exception as e:
            logger.error(f"❌ [SECURITY] Token validation hatası: {e}")
            import traceback
            logger.error(traceback.format_exc())
            return jsonify({
                'error': 'Internal Server Error',
                'message': 'Token doğrulama hatası',
                'status': 500
            }), 500
        
        return None
    
    @app.before_request
    def log_request():
        """Her request öncesi loglama - Düzenli format"""
        # NOT: g.request_start_time zaten stress_resilience_check'te atanıyor
        # Eğer atanmamışsa (health check skip edildi vb.) burada ata
        if not hasattr(g, 'request_start_time'):
            import time
            g.request_start_time = time.time()
        
        # Kısaltılmış path (çok uzunsa)
        # Kısaltılmış path
        path = request.path
        if len(path) > 42:
            path = path[:39] + '...'
        
        # IP adresi (Proxy/Cloudflare desteği)
        client_ip = request.remote_addr
        if request.headers.get('CF-Connecting-IP'):
            client_ip = request.headers.get('CF-Connecting-IP')
        elif request.headers.get('X-Forwarded-For'):
            client_ip = request.headers.get('X-Forwarded-For').split(',')[0].strip()
        
        ip_short = client_ip[:15] if len(client_ip) > 15 else client_ip
        
        # Sık çağrılan health/favicon isteklerini konsolda bastır (gürültüyü önle)
        is_noisy = path in ['/health', '/api/health', '/favicon.ico', '/api/server-logs']
        if not is_noisy:
            logger.info(f"[REQ] {request.method:6} {path:42} | IP: {ip_short:15}")
        
        # Debug modda hassas olmayan body logla
        if app.config.get('DEBUG', False) and not is_noisy:
            if request.method in ['POST', 'PUT', 'PATCH'] and request.is_json:
                try:
                    body = request.get_json()
                    if body:
                        safe_body = body.copy()
                        for key in ['password', 'token', 'secret', 'idToken']:
                            if key in safe_body:
                                safe_body[key] = '***'
                        logger.debug(f"      Body: {safe_body}")
                except:
                    pass
    
    @app.after_request
    def log_response(response):
        """Her response sonrası loglama - Düzenli format ve DB kaydı"""
        from flask import g
        status_code = response.status_code
        
        # Response süresi hesapla
        elapsed_ms = 0
        start_time = getattr(g, 'request_start_time', None)
        if start_time:
            import time
            elapsed_ms = round((time.time() - start_time) * 1000, 1)
        
        # Status göstergesi
        if status_code < 300:
            status_icon = "✓"
            log_func = logger.info
        elif status_code < 400:
            status_icon = "→"
            log_func = logger.info
        elif status_code < 500:
            status_icon = "⚠"
            log_func = logger.warning
        else:
            status_icon = "✗"
            log_func = logger.error
        
        path = request.path
        if len(path) > 42:
            path = path[:39] + '...'
        
        # Sık çağrılan başarılı health/favicon/server-logs isteklerini terminalde bastır
        is_noisy = path in ['/health', '/api/health', '/favicon.ico', '/api/server-logs']
        if not is_noisy or status_code >= 400:
            log_func(f"[RES] {request.method:6} {path:42} | {status_icon} {status_code:3} | {elapsed_ms:>6.1f}ms")

        # API İsteklerini Veritabanına Kaydet (İstatistikler için) - BACKGROUND THREAD
        # Serverless / HF Space ücretsiz 500MB DB kotasını şişirmemek için varsayılan kapalıdır.
        _is_cloud_free = IS_SERVERLESS or bool(os.getenv('SPACE_ID'))
        _enable_db_req_log = os.getenv(
            'ENABLE_DB_REQUEST_LOGGING',
            'false' if _is_cloud_free else 'true'
        ).lower() == 'true'
        _skip_log_suffixes = ('/statistics', '/health', '/dashboard/content')
        _should_log = (
            _enable_db_req_log
            and request.path.startswith('/api/') 
            and request.method != 'OPTIONS'
            and not any(request.path.endswith(s) for s in _skip_log_suffixes)
        )
        
        if _should_log:
            # Background thread için verileri hazırla (request context dışında kullanılacak)
            _log_data = {
                'path': request.path,
                'method': request.method,
                'status_code': status_code,
                'elapsed_ms': int(elapsed_ms),
                'ip': request.remote_addr,
                'user_id': getattr(g, 'user', None) and getattr(g.user, 'id', None),
                'current_user_id': getattr(g, 'current_user', None) and getattr(g.current_user, 'id', None),
                'is_quran_api': request.path.startswith('/api/fikir/quran/'),
            }
            
            import threading
            def _bg_log_and_gamify(app_obj, data):
                with app_obj.app_context():
                    try:
                        from backend.models.user import User, ApiRequestLog
                        from backend.extensions import db
                        
                        uid = data['user_id'] or data['current_user_id']
                        
                        log_entry = ApiRequestLog(
                            user_id=uid,
                            endpoint=data['path'],
                            method=data['method'],
                            status_code=data['status_code'],
                            response_time_ms=data['elapsed_ms'],
                            ip_address=data['ip']
                        )
                        db.session.add(log_entry)
                        
                        # Quran API puan sistemi
                        if uid and data['status_code'] < 400 and data['is_quran_api']:
                            from backend.utils.gamification import award_quran_points, award_badge
                            user = db.session.get(User, uid)
                            if user:
                                award_quran_points(user, 1, db)
                                user.total_reads = (user.total_reads or 0) + 1
                                
                                # Badge kontrolleri
                                award_badge(user, 'first_request', db)
                                if (user.quran_points_daily or 0) >= 50:
                                    award_badge(user, 'daily_explorer', db)
                                if (user.quran_points_weekly or 0) >= 500:
                                    award_badge(user, 'weekly_scholar', db)
                                if (user.quran_points_monthly or 0) >= 2000:
                                    award_badge(user, 'monthly_master', db)
                                
                                from datetime import datetime as _dt
                                if 0 <= _dt.utcnow().hour < 5:
                                    award_badge(user, 'night_owl', db)
                                
                                if data['elapsed_ms'] < 100:
                                    import random
                                    if random.random() < 0.01:
                                        award_badge(user, 'performance_king', db)
                                
                                if getattr(user, 'api_key', None):
                                    award_badge(user, 'pro_developer', db)
                                if user.quran_points >= 10000:
                                    award_badge(user, 'quran_enthusiast', db)
                        
                        db.session.commit()
                    except Exception as e:
                        logger.error(f"Failed to log API request in background: {e}")
                        try:
                            db.session.rollback()
                        except:
                            pass
            
            threading.Thread(
                target=_bg_log_and_gamify, 
                args=(app, _log_data),
                daemon=True
            ).start()
        
        return response
    
    # ==================== BLUEPRINTS ====================
    
    logger.info("📦 Loading blueprints...")
    
    try:
        try:
            from routes.auth import auth_bp
            from routes.user import user_bp
            from routes.activity import activity_bp
            from routes.activity_guest import activity_guest_bp
            from routes.activity_photo import activity_photo_bp
            from routes.public import public_bp
            from routes.admin import admin_bp
            from routes.hatim import hatim_bp
            from routes.qada import qada_bp
            from routes.pet import pet_bp
            from routes.leaderboard import leaderboard_bp
            from routes.tasbih import tasbih_bp
            from routes.statistics import statistics_bp
            from routes.sync import sync_bp
            from routes.feedback import feedback_bp
            from routes.quran import quran_bp
            from routes.announcement import bp as announcement_bp
            from routes.routine import routine_bp
            from routes.newsletter import newsletter_bp
            from routes.fikir_api import fikir_api_bp
            from routes.hadith import hadith_bp
            from routes.survey import survey_bp
            from routes.notification import bp as notification_bp
            from routes.dashboard import dashboard_bp
            from routes.museum_v2 import museum_v2_bp
            from routes.notepad import notepad_bp
            from routes.lock_screens import lock_screens_bp
        except ImportError:
            # Backend klasöründen çalıştırıldığında
            from backend.routes.auth import auth_bp
            from backend.routes.user import user_bp
            from backend.routes.activity import activity_bp
            from backend.routes.activity_guest import activity_guest_bp
            from backend.routes.activity_photo import activity_photo_bp
            from backend.routes.public import public_bp
            from backend.routes.admin import admin_bp
            from backend.routes.hatim import hatim_bp
            from backend.routes.qada import qada_bp
            from backend.routes.pet import pet_bp
            from backend.routes.leaderboard import leaderboard_bp
            from backend.routes.tasbih import tasbih_bp
            from backend.routes.statistics import statistics_bp
            from backend.routes.quran import quran_bp
            from backend.routes.sync import sync_bp
            from backend.routes.feedback import feedback_bp
            from backend.routes.announcement import bp as announcement_bp
            from backend.routes.routine import routine_bp
            from backend.routes.newsletter import newsletter_bp
            from backend.routes.fikir_api import fikir_api_bp
            from backend.routes.hadith import hadith_bp
            from backend.routes.survey import survey_bp
            from backend.routes.notification import bp as notification_bp
            from backend.routes.dashboard import dashboard_bp
            from backend.routes.museum_v2 import museum_v2_bp
            from backend.routes.notepad import notepad_bp
            from backend.routes.lock_screens import lock_screens_bp
        
        # ==================== QURAN API PORTAL (REACT) ====================
        # Bu ayar, api.fikirogrencitoplulugu.org.tr adresine girildiğinde 
        # quran_api projesinin build edilmiş (dist) dosyalarını sunar.
        PORTAL_DIST_DIR = os.path.abspath(os.path.join(BASE_DIR, 'quran_portal'))
        logger.info(f"📁 PORTAL_DIST_DIR: {PORTAL_DIST_DIR}")
        logger.info(f"📁 PORTAL exists: {os.path.exists(PORTAL_DIST_DIR)}")
        if os.path.exists(PORTAL_DIST_DIR):
            logger.info(f"📁 PORTAL contents: {os.listdir(PORTAL_DIST_DIR)[:10]}...")
        
        @app.route('/', methods=['GET'])
        def serve_portal_root():
            """Root dizinde yerel ortamda veya portal yoksa sunucu durum dashboard'unu sun"""
            host = request.host.split(':')[0].strip().lower()

            # app.fikirogrencitoplulugu.org.tr domaini için mobil uygulama tanıtım ve Play Store vitrini
            if host.startswith('app.') or host == 'app.fikirogrencitoplulugu.org.tr':
                try:
                    try:
                        from backend.routes.app_showcase import render_showcase_home
                    except ImportError:
                        from routes.app_showcase import render_showcase_home
                    return render_showcase_home()
                except Exception as e:
                    logger.error(f"Error serving app showcase root: {e}")

            portal_index = os.path.join(PORTAL_DIST_DIR, 'index.html')
            is_local = any(h in host for h in ['localhost', '127.0.0.1', '10.', '192.168.', '0.0.0.0'])

            # Yerel geliştirme ve portal index yoksa sunucu paneli sunulur
            if (is_local or not os.path.exists(portal_index)) and not (host.startswith('api.') or host.startswith('quran.')):
                from backend.services.server_dashboard import render_server_dashboard
                return render_server_dashboard(app)

            from backend.middleware.prerender import is_bot_request, get_bot_lang, render_bot_page
            if is_bot_request():
                lang = get_bot_lang()
                logger.info(f"🤖 [BOT DETECTED] Serving prerendered root page in '{lang}'")
                return render_bot_page('/', lang)

            return send_from_directory(PORTAL_DIST_DIR, 'index.html')

        @app.route('/api/server-logs', methods=['GET'])
        def get_server_logs():
            """Dashboard canlı log kayıtlarını döner"""
            from backend.services.server_dashboard import get_server_logs_json
            return get_server_logs_json()

        @app.route('/dashboard', methods=['GET'])
        @app.route('/server-dashboard', methods=['GET'])
        def serve_server_status_dashboard():
            """Geliştirici ve API durum paneli"""
            from backend.services.server_dashboard import render_server_dashboard
            return render_server_dashboard(app)

        # Register blueprints
        app.register_blueprint(auth_bp)       # /api/register, /api/login, etc.
        app.register_blueprint(user_bp)       # /api/user/*
        app.register_blueprint(activity_bp)   # /api/activities/*
        app.register_blueprint(activity_guest_bp)  # /api/activities/<id>/register-guest, etc.
        app.register_blueprint(activity_photo_bp)  # /api/events/<id>/photos/<index>/comments, /api/events/<id>/photos/<index>/favorite
        app.register_blueprint(public_bp)     # /api/public/* (NO PREFIX - handles root too)
        app.register_blueprint(admin_bp)      # /api/admin/*
        app.register_blueprint(hatim_bp)      # /api/hatim*, /api/hatims
        app.register_blueprint(qada_bp)       # /api/user/qada/*
        app.register_blueprint(pet_bp)        # /api/user/pet
        app.register_blueprint(leaderboard_bp) # /api/leaderboard/*
        app.register_blueprint(tasbih_bp)     # /api/user/tasbih/*
        app.register_blueprint(statistics_bp) # /api/user/statistics/*
        app.register_blueprint(sync_bp, url_prefix='/api/sync')  # /api/sync/*
        app.register_blueprint(feedback_bp)   # /api/feedback, /api/bug-report, /api/admin/messages
        app.register_blueprint(quran_bp, url_prefix='/api/quran')      # /api/quran/* - Tefsir, Word-by-Word, Search
        app.register_blueprint(announcement_bp, url_prefix='/api/announcements')  # /api/announcements/*
        app.register_blueprint(hadith_bp)      # /api/hadith/* - Hadis koleksiyonları
        app.register_blueprint(survey_bp, url_prefix='/api/survey') # /api/survey/* - Anket sistemi
        app.register_blueprint(notification_bp, url_prefix='/api/notifications') # /api/notifications/*
        app.register_blueprint(dashboard_bp) # /api/dashboard/*
        
        # İlim Arşivi Proxy Blueprint (Port 5000 -> Port 3000)
        try:
            try:
                from routes.ilim_proxy import ilim_proxy_bp
            except ImportError:
                from backend.routes.ilim_proxy import ilim_proxy_bp
            app.register_blueprint(ilim_proxy_bp)
            logger.info("✅ İlim Arşivi Proxy blueprint registered (/ilim/api)")
        except Exception as e:
            logger.warning(f"⚠️ İlim Arşivi Proxy blueprint could not be registered: {e}")
        
        # Debug: Quran blueprint route'larını listele
        logger.info("🔍 [QURAN] Registered routes:")
        for rule in app.url_map.iter_rules():
            if 'quran' in rule.endpoint.lower():
                logger.info(f"   - {rule.rule} -> {rule.endpoint} ({', '.join(rule.methods)})")
        
        # Additional blueprints
        try:
            from routes.captcha import captcha_bp
            from routes.security import security_bp
            from routes.unsubscribe import unsubscribe_bp
            from routes.compat import compat_bp
            from routes.audio import audio_bp
            from routes.epub import epub_bp
            from routes.forum import forum_bp
            from routes.library import library_bp
        except ImportError:
            from backend.routes.captcha import captcha_bp
            from backend.routes.unsubscribe import unsubscribe_bp
            from backend.routes.compat import compat_bp
            from backend.routes.audio import audio_bp
            from backend.routes.epub import epub_bp
            from backend.routes.forum import forum_bp
            from backend.routes.library import library_bp
        
        app.register_blueprint(captcha_bp)
        app.register_blueprint(security_bp)
        app.register_blueprint(unsubscribe_bp)
        # activity_photo_bp'yi compat_bp'den ÖNCE kaydet - daha spesifik route'lar önce eşleşmeli
        # compat_bp'deki /events/<id>/photos/<path:filename> route'u activity_photo_bp'deki route'ları override etmesin
        app.register_blueprint(compat_bp)  # /api/events/* (alias to activities)
        app.register_blueprint(audio_bp)   # /api/audio/* (Quran audio files)
        app.register_blueprint(epub_bp)    # /api/epub/* (Quran epub e-book)
        app.register_blueprint(forum_bp)   # /api/forum/* (Forum questions & comments)
        app.register_blueprint(library_bp) # /api/library/* (İslami kitap kütüphanesi)
        app.register_blueprint(routine_bp) # /api/routines/* (Rutin etkinlikler)
        app.register_blueprint(newsletter_bp, url_prefix='/api/newsletter') # /api/newsletter/* (Bülten/Makaleler)
        app.register_blueprint(museum_v2_bp)  # /api/v2/museums/* (Sanal Müze Hub)
        app.register_blueprint(notepad_bp, url_prefix='/api/notepad')  # /api/notepad/* (Notepad Sync)
        app.register_blueprint(lock_screens_bp, url_prefix='/api')     # /api/lock-screens and /api/wallpapers
        
        try:
            try:
                from routes.prayer_times import prayer_times_bp
            except ImportError:
                from backend.routes.prayer_times import prayer_times_bp
            app.register_blueprint(prayer_times_bp, url_prefix='/api')
            logger.info("✅ Prayer times blueprint registered")
        except Exception as e:
            logger.warning(f"⚠️ Prayer times blueprint could not be registered: {e}")

        try:
            try:
                from routes.locations import locations_bp
            except ImportError:
                from backend.routes.locations import locations_bp
            app.register_blueprint(locations_bp, url_prefix='/api/locations')
            logger.info("✅ Locations blueprint registered")
        except Exception as e:
            logger.warning(f"⚠️ Locations blueprint could not be registered: {e}")

        # FİKİR Geliştirici API (Public access)
        try:
            from backend.routes.fikir_api import fikir_api_bp
            app.register_blueprint(fikir_api_bp)
            logger.info("✅ FİKİR Developer API blueprint registered")
        except ImportError:
            try:
                from routes.fikir_api import fikir_api_bp
                app.register_blueprint(fikir_api_bp)
                logger.info("✅ FİKİR Developer API blueprint registered")
            except Exception as e:
                logger.warning(f"⚠️ FİKİR Developer API could not be registered: {e}")
        
        # Telegram Bot API (Special endpoint for Telegram bot)
        try:
            from backend.routes.telegram_bot import telegram_bot_bp
            app.register_blueprint(telegram_bot_bp, url_prefix='/api')
            logger.info("✅ Telegram Bot blueprint registered")
        except ImportError:
            try:
                from routes.telegram_bot import telegram_bot_bp
                app.register_blueprint(telegram_bot_bp, url_prefix='/api')
                logger.info("✅ Telegram Bot blueprint registered")
            except Exception as e:
                logger.warning(f"⚠️ Telegram Bot blueprint could not be registered: {e}")
        
        # Notification sounds blueprint (namaz vakti sesleri)
        try:
            try:
                from routes.notification_sounds import notification_sounds_bp
            except ImportError:
                from backend.routes.notification_sounds import notification_sounds_bp
            app.register_blueprint(notification_sounds_bp)  # /api/notification-sounds/*
            logger.info("✅ Notification sounds blueprint registered")
        except ImportError:
            logger.warning("⚠️ Notification sounds blueprint not found")
        
        # Files blueprint (opsiyonel - dosya indirme için)
        try:
            try:
                from routes.files import files_bp
            except ImportError:
                from backend.routes.files import files_bp
            app.register_blueprint(files_bp)   # /api/files/* (Secure file downloads)
            logger.info("✅ Files blueprint registered")
        except ImportError:
            logger.warning("⚠️ Files blueprint not found - file download endpoints disabled")
        
        # FİKİR AI Chat API
        try:
            try:
                from routes.ai_chat import ai_chat_bp
            except ImportError:
                from backend.routes.ai_chat import ai_chat_bp
            app.register_blueprint(ai_chat_bp)
            logger.info("✅ AI Chat blueprint registered")
        except Exception as e:
            logger.warning(f"⚠️ AI Chat blueprint could not be registered: {e}")

        # OpenWeatherMap Proxy API (API key'i istemciden izole eder + Edge cache)
        try:
            try:
                from routes.weather import weather_bp
            except ImportError:
                from backend.routes.weather import weather_bp
            app.register_blueprint(weather_bp)
            logger.info("✅ Weather proxy blueprint registered (/api/weather)")
        except Exception as e:
            logger.warning(f"⚠️ Weather proxy blueprint could not be registered: {e}")

        # FİKİR Mobil Uygulama Showcase & Google Play Politika Vitrini (app.fikirogrencitoplulugu.org.tr & /app)
        try:
            try:
                from routes.app_showcase import app_showcase_bp
            except ImportError:
                from backend.routes.app_showcase import app_showcase_bp
            app.register_blueprint(app_showcase_bp, url_prefix='/app')
            logger.info("✅ FİKİR App Showcase & Policy blueprint registered (/app)")
        except Exception as e:
            logger.warning(f"⚠️ FİKİR App Showcase blueprint could not be registered: {e}")

        logger.info("")
        logger.info("📦 Registered Blueprints: ✓")
        
        # Count routes by blueprint
        route_count = {}
        for rule in app.url_map.iter_rules():
            if rule.endpoint != 'static':
                bp_name = rule.endpoint.split('.')[0] if '.' in rule.endpoint else 'app'
                route_count[bp_name] = route_count.get(bp_name, 0) + 1
        
        # Show route counts (sorted)
        for bp_name in sorted(route_count.keys()):
            logger.info(f"   • {bp_name:20} → {route_count[bp_name]:3} routes")
        
        total_routes = sum(route_count.values())
        logger.info(f"   ────────────────────────────")
        logger.info(f"   Total: {total_routes} routes")
        logger.info("")

        api_stats_route_ok = any(
            rule.rule == '/api/user/api-stats' and 'GET' in rule.methods
            for rule in app.url_map.iter_rules()
        )
        if api_stats_route_ok:
            logger.info("✅ [DEBUG] Verified route: GET /api/user/api-stats")
        else:
            logger.warning(
                "⚠️ [DEBUG] Missing route: GET /api/user/api-stats. "
                "Deploy edilen routes/user.py eksik olabilir veya worker restart edilmemiş olabilir."
            )
        
        # Register SPA catch-all routes AFTER blueprints so API routes take precedence
        @app.route('/<path:path>', methods=['GET'])
        def serve_portal_assets(path):
            """Statik dosyaları (assets, images vb.) sun veya React SPA router desteği ver"""
            # API rotalarını atla (onlar blueprint ile yönetiliyor)
            if path.startswith('api/'):
                abort(404) 

            # app.fikirogrencitoplulugu.org.tr domaininden veya doğrudan politika yollarından gelen istekleri yönlendir
            host = request.host.split(':')[0].strip().lower()
            is_app_host = host.startswith('app.') or host == 'app.fikirogrencitoplulugu.org.tr'
            clean_path = path.strip('/').lower()
            legal_paths = (
                'privacy', 'privacy-policy', 'gizlilik-politikasi', 'gizlilik',
                'terms', 'terms-of-service', 'kullanim-kosullari', 'sartlar',
                'prominent-disclosure', 'izinler', 'izin-aydinlatmasi', 'disclosure',
                'delete-account', 'hesap-silme', 'hesap-sil', 'delete-data',
                'delete-account-request', 'api/delete-account-request', 'api/user/delete-account-request', 'user/delete-account-request',
                'support', 'destek', 'iletisim', 'help', 'yardim',
                'download', 'indir', 'app-ads.txt',
                'robots.txt', 'sitemap.xml'
            )
            if is_app_host or clean_path in legal_paths:
                try:
                    try:
                        from backend.routes.app_showcase import dispatch_app_subpath
                    except ImportError:
                        from routes.app_showcase import dispatch_app_subpath
                    sub_resp = dispatch_app_subpath(path)
                    if sub_resp is not None:
                        return sub_resp
                except Exception as e:
                    logger.error(f"Error dispatching app showcase subpath '{path}': {e}")

                # app.fikirogrencitoplulugu.org.tr domaini quran_portal'a ASLA düşmemelidir
                if is_app_host:
                    static_extensions = ('.js', '.css', '.png', '.jpg', '.jpeg', '.svg', '.ico', '.woff', '.woff2', '.ttf', '.json', '.map', '.txt')
                    if any(clean_path.endswith(ext) for ext in static_extensions):
                        abort(404)
                    try:
                        from backend.routes.app_showcase import render_showcase_home
                    except ImportError:
                        from routes.app_showcase import render_showcase_home
                    return render_showcase_home()
                
            file_path = os.path.join(PORTAL_DIST_DIR, path)
            exists = os.path.exists(file_path)
            is_file = os.path.isfile(file_path) if exists else False
            logger.info(f"🔍 SERVE: path={path}, full_path={file_path}, exists={exists}, is_file={is_file}")
            
            if exists and is_file:
                logger.info(f"✅ SERVING: {file_path}")
                return send_from_directory(PORTAL_DIST_DIR, path)
            
            # Dosya yoksa ve API değilse, botlar için prerender et, normal kullanıcılar için SPA desteği için index.html dön
            from backend.middleware.prerender import is_bot_request, get_bot_lang, render_bot_page
            if is_bot_request():
                lang = get_bot_lang()
                logger.info(f"🤖 [BOT DETECTED] Serving prerendered page for path '{path}' in '{lang}'")
                return render_bot_page(path, lang)

            portal_index = os.path.join(PORTAL_DIST_DIR, 'index.html')
            if os.path.exists(portal_index):
                logger.info(f"🔄 FALLBACK to index.html (path: {path})")
                return send_from_directory(PORTAL_DIST_DIR, 'index.html')
            abort(404)

        # Eski /fikir/ rotası (opsiyonel, uyumluluk için kalabilir)
        @app.route('/fikir/')
        @app.route('/fikir/<path:path>')
        def serve_fikir_portal(path=None):
            portal_index = os.path.join(PORTAL_DIST_DIR, 'index.html')
            if path and os.path.exists(os.path.join(PORTAL_DIST_DIR, path)):
                return send_from_directory(PORTAL_DIST_DIR, path)
            if os.path.exists(portal_index):
                return send_from_directory(PORTAL_DIST_DIR, 'index.html')
            abort(404)
        
    except Exception as e:
        logger.error(f"❌ Blueprint registration failed: {e}")
        traceback.print_exc()
        raise
    
    
    @app.route('/api', methods=['GET'])
    def api_root():
        """API root endpoint"""
        return jsonify({
            'status': 'success',
            'message': 'FİKİR Backend API',
            'version': '2.0.0',
            'timestamp': datetime.utcnow().isoformat(),
            'endpoints': {
                'public_routes': {
                    'description': 'Token GEREKTİRMEYEN (Herkese Açık) API Servisleri',
                    'routes': {
                        'fikir_api': '/api/fikir (Tüm İslami API içerikleri)',
                        'fikir_help': '/api/fikir/help (Yardım Merkezi)',
                        'dashboard': '/api/dashboard/content',
                        'health': '/api/health',
                        'auth': '/api/auth/register, /api/auth/login, /api/auth/verify'
                    }
                },
                'protected_routes': {
                    'description': 'Token GEREKTİREN API Servisleri (X-Fikir-Token Header Gerekli)',
                    'routes': {
                        'users': '/api/user/me, /api/user/update, /api/user/change-password, /api/user/export-data',
                        'activities': '/api/activities, /api/events',
                        'hatim': '/api/hatims, /api/hatim',
                        'qada': '/api/user/qada/config',
                        'admin': '/api/admin/*'
                    }
                }
            }
        }), 200
    
    @app.route('/favicon.ico', methods=['GET'])
    def favicon():
        """Favicon handler - 204 No Content döndür"""
        return '', 204

    @app.route('/api/delete-account-request', methods=['POST'])
    @app.route('/delete-account-request', methods=['POST'])
    def root_delete_account_request():
        """Google Play web hesap silme talebi root handler"""
        try:
            from backend.routes.app_showcase import api_delete_account_request
        except ImportError:
            from routes.app_showcase import api_delete_account_request
        return api_delete_account_request()

    @app.route('/robots.txt', methods=['GET'])
    def root_robots_txt():
        """Robots.txt handler (app domain veya ana portal için)"""
        host = request.host.split(':')[0].strip().lower()
        if host.startswith('app.') or host == 'app.fikirogrencitoplulugu.org.tr':
            try:
                from backend.routes.app_showcase import render_robots_txt
            except ImportError:
                from routes.app_showcase import render_robots_txt
            return render_robots_txt()
        portal_robots = os.path.join(PORTAL_DIST_DIR, 'robots.txt')
        if os.path.exists(portal_robots):
            return send_from_directory(PORTAL_DIST_DIR, 'robots.txt', mimetype='text/plain')
        return Response("User-agent: *\nAllow: /\n", mimetype='text/plain')

    @app.route('/sitemap.xml', methods=['GET'])
    def root_sitemap_xml():
        """Sitemap.xml handler (app domain veya ana portal için)"""
        host = request.host.split(':')[0].strip().lower()
        if host.startswith('app.') or host == 'app.fikirogrencitoplulugu.org.tr':
            try:
                from backend.routes.app_showcase import render_sitemap_xml
            except ImportError:
                from routes.app_showcase import render_sitemap_xml
            return render_sitemap_xml()
        portal_sitemap = os.path.join(PORTAL_DIST_DIR, 'sitemap.xml')
        if os.path.exists(portal_sitemap):
            return send_from_directory(PORTAL_DIST_DIR, 'sitemap.xml', mimetype='application/xml')
        return ('Not Found', 404)

    @app.route('/app-ads.txt', methods=['GET'])
    def root_app_ads_txt():
        """app-ads.txt handler (Google Play / AdMob için)"""
        try:
            from backend.routes.app_showcase import render_app_ads_txt
        except ImportError:
            from routes.app_showcase import render_app_ads_txt
        return render_app_ads_txt()
    
    @app.route('/api/health')
    def health_check():
        """Saglik kontrolu - Cache'li, stres dayanikli versiyon"""
        import time
        
        # Cache'den dene (10 saniye TTL - stres altinda DB'ye yuklenmez)
        cached_health = cache.get('health_check')
        if cached_health:
            cached_health['cached'] = True
            cached_health['active_requests'] = request_tracker.active_count
            return jsonify(cached_health)
        
        db_status = 'disconnected'
        db_type = 'Unknown'
        
        # Circuit breaker kontrolu - DB surekli hata veriyorsa sorgulamaya calisma
        if not db_circuit.is_available():
            db_status = 'circuit_open'
            db_type = 'Unknown (circuit breaker active)'
            logger.warning("[HEALTH CHECK] DB circuit breaker OPEN - sorgu atlanıyor")
        else:
            try:
                db.engine.connect()
                db_status = 'connected'
                db_circuit.record_success()
                if 'postgresql' in app.config['SQLALCHEMY_DATABASE_URI']:
                    db_type = 'PostgreSQL'
                else:
                    db_type = 'SQLite'
            except Exception as e:
                db_circuit.record_failure()
                logger.error(f"[HEALTH CHECK] Database error: {e}")
        
        health_data = {
            'status': 'healthy' if db_status == 'connected' else 'degraded',
            'timestamp': datetime.utcnow().isoformat(),
            'database': {
                'status': db_status,
                'type': db_type
            },
            'environment': os.getenv('FLASK_ENV', 'production'),
            'server': 'running',
            'api_version': '2.0.0',
            'stress_info': {
                'active_requests': request_tracker.active_count,
                'circuit_breaker_db': db_circuit.state
            }
        }
        
        # 10 saniye cache'le
        cache.set('health_check', health_data, ttl=10)
        
        return jsonify(health_data)
    
    @app.route('/api/server-stats')
    def server_stats():
        """Sunucu performans istatistikleri (admin icin)"""
        from backend.extensions import token_required, admin_required
        
        # Basit auth kontrolu - admin token gerekli
        auth_header = request.headers.get('Authorization', '')
        if not auth_header:
            return jsonify({'error': 'Unauthorized'}), 401
        
        return jsonify({
            'status': 'ok',
            'timestamp': datetime.utcnow().isoformat(),
            'requests': request_tracker.stats,
            'cache': {
                'size': cache.size,
            },
            'circuit_breakers': {
                'database': db_circuit.state,
                'external_api': external_api_circuit.state
            }
        })
    
    @app.route('/uploads/<path:filename>')
    def serve_uploads(filename):
        """Upload dosyalarını sun — R2/HF LFS dosyaları 302 imzalı CDN redirect, küçük private HF JSON dosyaları Edge-cached proxy"""
        try:
            import mimetypes
            from flask import redirect
            try:
                from backend.services.r2_storage import build_r2_url, fetch_media_bytes, get_hf_dataset_repo
            except ImportError:
                from services.r2_storage import build_r2_url, fetch_media_bytes, get_hf_dataset_repo

            r2_url = build_r2_url(filename)
            if r2_url:
                return redirect(r2_url, code=302)

            upload_folder = app.config.get('UPLOAD_FOLDER', 'uploads')
            local_path = os.path.join(upload_folder, filename)
            if os.path.isfile(local_path):
                logger.debug(f"📁 Serving file: {filename}")
                return send_from_directory(upload_folder, filename)

            if get_hf_dataset_repo():
                raw = fetch_media_bytes(filename)
                if raw is not None:
                    mime, _ = mimetypes.guess_type(filename)
                    resp = Response(raw, mimetype=mime or 'application/octet-stream')
                    resp.headers['Cache-Control'] = 'public, max-age=3600, s-maxage=86400'
                    return resp

            return jsonify({'error': 'Dosya bulunamadı'}), 404
        except Exception as e:
            logger.error(f"File serve error: {e}")
            return jsonify({'error': 'Dosya bulunamadı'}), 404
    
    # ==================== ERROR HANDLERS ====================
    
    @app.errorhandler(400)
    def bad_request(error):
        logger.warning(f"⚠️ 400 Bad Request: {error}")
        return jsonify({
            'error': 'Bad Request',
            'message': str(error),
            'status': 400
        }), 400
    
    @app.errorhandler(401)
    def unauthorized(error):
        logger.warning(f"🔒 401 Unauthorized: {request.path}")
        return jsonify({
            'error': 'Unauthorized',
            'message': 'Yetkilendirme hatası',
            'status': 401
        }), 401
    
    @app.errorhandler(403)
    def forbidden(error):
        logger.warning(f"⛔ 403 Forbidden: {request.path}")
        return jsonify({
            'error': 'Forbidden',
            'message': 'Bu işlem için yetkiniz yok',
            'status': 403
        }), 403
    
    @app.errorhandler(404)
    def not_found(error):
        logger.warning(f"🔍 404 Not Found: {request.path}")
        return jsonify({
            'error': 'Not Found',
            'message': 'İstenen kaynak bulunamadı',
            'path': request.path,
            'status': 404
        }), 404
    
    @app.errorhandler(405)
    def method_not_allowed(error):
        logger.warning(f"🚫 405 Method Not Allowed: {request.method} {request.path}")
        return jsonify({
            'error': 'Method Not Allowed',
            'message': f'{request.method} metodu bu endpoint için izin verilmiyor',
            'status': 405
        }), 405
    
    @app.errorhandler(429)
    def rate_limit_exceeded(error):
        logger.warning(f"429 Too Many Requests: {request.path} - {error}")
        return jsonify({
            'error': 'Too Many Requests',
            'message': 'Istek limiti asildi, lutfen daha sonra tekrar deneyin',
            'status': 429
        }), 429

    @app.errorhandler(500)
    def internal_error(error):
        try:
            from backend.utils.logger import format_error_box
        except ImportError:
            from utils.logger import format_error_box
        err_box = format_error_box("500 Sunucu Hatası", error, request_obj=request, tb_str=traceback.format_exc())
        logger.error(f"\n{err_box}")
        return jsonify({
            'error': 'Internal Server Error',
            'message': 'Sunucu hatası oluştu',
            'status': 500
        }), 500
    
    @app.errorhandler(Exception)
    def handle_exception(e):
        """Yakalanmamış tüm hatalar için"""
        try:
            from backend.utils.logger import format_error_box
        except ImportError:
            from utils.logger import format_error_box
        err_box = format_error_box("Beklenmeyen Hata", e, request_obj=request, tb_str=traceback.format_exc())
        logger.error(f"\n{err_box}")
        return jsonify({
            'error': 'Internal Server Error',
            'message': 'Beklenmeyen bir hata oluştu',
            'status': 500
        }), 500
    
    # ==================== DATABASE INIT ====================
    
    with app.app_context():
        try:
            
            # Tüm modelleri import et - relationship'lerin çözülmesi için gerekli
            # NOT: models/__init__.py'den import yapmak circular import sorunlarına yol açabilir
            # Bu yüzden doğrudan model dosyalarından import ediyoruz
            # Import model modules using package path to ensure consistent module names
            # SIRA ÖNEMLİ: User önce, Event sonra, Other en son!
            from backend.models.user import User, UserStats, Badge, UserBadge, UserQada, UserQadaDaily, ApiPermission, ApiRequestLog, UserBook
            from backend.models.guest import GuestProfile
            from backend.models.hatim import Hatim, HatimPart, HatimJoinRequest
            from backend.models.content import WeeklyTopic, SpecialDay
            from backend.models.event import Event, EventParticipant, EventParameter
            from backend.models.event_photo import EventPhotoComment, EventPhotoFavorite
            from backend.models.leaderboard import LeaderboardEntry, LeaderboardHistory
            from backend.models.other import Contact, Gallery, AdminLog
            from backend.models.announcement import Announcement
            from backend.models.survey import Survey, SurveyResponse, SurveyDismissal
            
            # SQLAlchemy mapper'larını explicit configure et
            # Tüm modeller import edildikten sonra mapper'ları configure et
            from sqlalchemy.orm import configure_mappers
            try:
                configure_mappers()
                logger.info("✅ SQLAlchemy mappers configured successfully")
            except Exception as mapper_error:
                # Mapper configuration hatası varsa logla ama devam et
                logger.warning(f"⚠️ Mapper configuration warning: {mapper_error}")
            
            logger.info("✅ All models imported")
            
            if _run_startup_migrations:
                # Tabloları oluştur
                db.create_all()
                logger.info("✅ Database tables created/verified")
                
                # Migration'dan sonra metadata'yı yenile (graduation_status kolonu için)
                try:
                    db.metadata.reflect(bind=db.engine, only=['user'])
                    logger.info("✅ Refreshed SQLAlchemy metadata after migration")
                except Exception as refresh_error:
                    logger.warning(f"⚠️ Could not refresh metadata (non-critical): {refresh_error}")
                
                # ==================== AUTO MIGRATION ====================
                try:
                    from sqlalchemy import text, inspect
                    inspector = inspect(db.engine)
                    existing_tables = inspector.get_table_names()
                    user_table = 'user' if 'user' in existing_tables else ('users' if 'users' in existing_tables else None)
                    
                    if user_table:
                        cols = [c['name'] for c in inspector.get_columns(user_table)]
                        if 'profile_image_color' not in cols:
                             logger.info(f"🔧 [MIGRATION] Adding 'profile_image_color' to {user_table}...")
                             try:
                                 db.session.execute(text(f"ALTER TABLE {user_table} ADD COLUMN profile_image_color VARCHAR(7) DEFAULT '#10B981'"))
                                 db.session.commit()
                                 logger.info("✅ [MIGRATION] Column added successfully")
                             except Exception as e:
                                 db.session.rollback()
                                 logger.warning(f"⚠️ [MIGRATION] Failed to add column: {e}")

                    if 'event_participants' in existing_tables:
                        participant_cols = [c['name'] for c in inspector.get_columns('event_participants')]
                        missing_participant_cols = []

                        if 'guest_faculty' not in participant_cols:
                            missing_participant_cols.append("ALTER TABLE event_participants ADD COLUMN guest_faculty VARCHAR(100)")
                        if 'guest_suggestion' not in participant_cols:
                            missing_participant_cols.append("ALTER TABLE event_participants ADD COLUMN guest_suggestion TEXT")
                        if 'hear_about_us' not in participant_cols:
                            missing_participant_cols.append("ALTER TABLE event_participants ADD COLUMN hear_about_us VARCHAR(255)")

                        for stmt in missing_participant_cols:
                            try:
                                logger.info(f"🔧 [MIGRATION] Applying: {stmt}")
                                db.session.execute(text(stmt))
                                db.session.commit()
                                logger.info("✅ [MIGRATION] Column added successfully")
                            except Exception as e:
                                db.session.rollback()
                                logger.warning(f"⚠️ [MIGRATION] Failed to add column: {e}")

                    if 'api_permission' in existing_tables:
                        perm_cols = [c['name'] for c in inspector.get_columns('api_permission')]
                        missing_perm_cols = []
                        if 'rate_limit_per_minute' not in perm_cols:
                            missing_perm_cols.append(
                                "ALTER TABLE api_permission ADD COLUMN rate_limit_per_minute INTEGER NOT NULL DEFAULT 100"
                            )
                        if 'rate_limit_per_hour' not in perm_cols:
                            missing_perm_cols.append(
                                "ALTER TABLE api_permission ADD COLUMN rate_limit_per_hour INTEGER NOT NULL DEFAULT 1000"
                            )
                        for stmt in missing_perm_cols:
                            try:
                                logger.info(f"🔧 [MIGRATION] Applying: {stmt[:70]}")
                                db.session.execute(text(stmt))
                                db.session.commit()
                                logger.info("✅ [MIGRATION] rate_limit column added")
                            except Exception as e:
                                db.session.rollback()
                                logger.warning(f"⚠️ [MIGRATION] rate_limit column failed: {e}")

                    if 'user_stats' in existing_tables:
                        stats_cols = [c['name'] for c in inspector.get_columns('user_stats')]
                        if 'daily_ai_chat_count' not in stats_cols:
                            logger.info("🔧 [MIGRATION] Adding 'daily_ai_chat_count' to user_stats...")
                            try:
                                db.session.execute(text("ALTER TABLE user_stats ADD COLUMN daily_ai_chat_count INTEGER DEFAULT 0"))
                                db.session.commit()
                                logger.info("✅ [MIGRATION] 'daily_ai_chat_count' column added successfully")
                            except Exception as e:
                                db.session.rollback()
                                logger.warning(f"⚠️ [MIGRATION] Failed to add 'daily_ai_chat_count' column: {e}")

                except Exception as mig_error:
                    logger.warning(f"⚠️ [MIGRATION] Auto-migration check failed: {mig_error}")
                
                # Super admin kontrolü
                super_admin_email = app.config.get('SUPER_ADMIN_EMAIL')
                
                if super_admin_email:
                    try:
                        admin = User.query.filter_by(email=super_admin_email).first()
                        if admin:
                            if admin.role != 'super_admin':
                                admin.role = 'super_admin'
                                db.session.commit()
                                logger.info(f"✅ Super admin updated: {super_admin_email}")
                            else:
                                logger.info(f"✅ Super admin exists: {super_admin_email}")
                        else:
                            logger.warning(f"⚠️ Super admin user not found: {super_admin_email}")
                    except Exception as admin_error:
                        db.session.rollback()
                        error_str = str(admin_error).lower()
                        if 'graduation_status' in error_str:
                            logger.warning(f"⚠️ Super admin check skipped - migration may be in progress: {admin_error}")
                        else:
                            logger.error(f"❌ Super admin check error: {admin_error}")
            
        except Exception as e:
            # Roll back any failed transaction to clean up the session
            db.session.rollback()
            # "Already exists" hatalarını görmezden gel (tablolar/index'ler zaten mevcut)
            error_str = str(e).lower()
            if any(keyword in error_str for keyword in ['already exists', 'duplicate', 'relation']):
                logger.info(f"ℹ️ Database objects already exist (skipping): {type(e).__name__}")
            elif 'graduation_status' in error_str and 'does not exist' in error_str:
                # Migration henüz tamamlanmamış olabilir, bu normal - bir sonraki restart'ta çalışacak
                logger.warning(f"⚠️ Database init warning (migration may be in progress): {type(e).__name__}")
                logger.warning(f"   This is normal if migration just completed. Will work on next query.")
            else:
                logger.error(f"❌ Database init error: {e}")
                traceback.print_exc()
    
    logger.info("="*80)
    logger.info("✅ FLASK APP READY")
    logger.info("="*80)
    
    # ==================== BACKGROUND SCHEDULERS (LOCAL/VPS ONLY) ====================
    # Serverless ortamda arka plan thread/APScheduler başlatılmaz.
    if not IS_SERVERLESS:
        try:
            from backend.services.hf_archive_store import start_background_prefetch
            start_background_prefetch()
        except Exception as e:
            logger.warning(f"⚠️ HF archive background prefetch could not start: {e}")

        try:
            from backend.services.event_reminder_service import start_reminder_scheduler
            start_reminder_scheduler(app)
        except Exception as e:
            logger.warning(f"⚠️ Event reminder scheduler could not start: {e}")
        
        try:
            from backend.services.scheduler_service import init_scheduler
            init_scheduler(app)
            logger.info("✅ Main scheduler started successfully")
        except Exception as e:
            logger.warning(f"⚠️ Main scheduler could not start: {e}")
        
        import threading
        def _cache_cleanup_loop():
            import time
            while True:
                time.sleep(300)  # 5 dakika
                try:
                    cleaned = cache.cleanup()
                    if cleaned > 0:
                        logger.debug(f"[CACHE] {cleaned} expired entry temizlendi")
                except Exception as e:
                    logger.warning(f"[CACHE] Cleanup hatasi: {e}")
        
        cleanup_thread = threading.Thread(target=_cache_cleanup_loop, daemon=True)
        cleanup_thread.start()
        logger.info("Cache cleanup scheduler baslatildi (5dk aralik)")
    
    return app


# ==================== APP INSTANCE & WSGI SUPPORT ====================
app = create_app()

def get_app():
    """Gunicorn factory fonksiyonu"""
    return app

if __name__ == '__main__':
    port = int(os.getenv('PORT', 5000))
    app.run(host='0.0.0.0', port=port, debug=False)

