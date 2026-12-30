# -*- coding: utf-8 -*-
"""
Application Configuration - SQLite Local Database
Sunucuda backend/data klasöründe SQLite veritabanı kullanılır
"""
import os
from datetime import timedelta
from dotenv import load_dotenv

# .env dosyasını uygulama dizininden yükle
BASE_DIR = os.path.dirname(os.path.abspath(__file__))
PARENT_DIR = os.path.dirname(BASE_DIR)
load_dotenv(os.path.join(BASE_DIR, '.env'))


def clean_env_value(value, default=None):
    if value is None:
        return default
    cleaned = str(value).split('#', 1)[0].strip()
    return cleaned or default


class Config:
    """Base configuration"""
    
    # ==================== FLASK ====================
    SECRET_KEY = os.getenv('SECRET_KEY', 'dev-secret-key-change-in-production')
    DEBUG = os.getenv('FLASK_DEBUG', 'False').lower() == 'true'
    TESTING = False
    # ==================== TELEGRAM BOT ====================
    TELEGRAM_BOT_TOKEN = os.getenv('TELEGRAM_BOT_TOKEN')

    # ==================== OAUTH SOCIAL LOGINS ====================
    GOOGLE_CLIENT_ID = os.getenv('GOOGLE_CLIENT_ID')
    GITHUB_CLIENT_ID = os.getenv('GITHUB_CLIENT_ID')
    GITHUB_CLIENT_SECRET = os.getenv('GITHUB_CLIENT_SECRET')

    
    # ==================== DATABASE ====================
    # Serverless tespiti (Vercel / AWS Lambda salt-okunur dosya sistemi)
    IS_SERVERLESS = bool(os.getenv('VERCEL') or os.getenv('AWS_LAMBDA_FUNCTION_NAME'))

    # SQLite veritabanı - backend/data klasöründe
    # PostgreSQL kullanmak isterseniz DATABASE_URL environment variable'ı ayarlayın
    DATABASE_URL = clean_env_value(os.getenv('DATABASE_URL'))
    
    # DATABASE_URL tanımlıysa varsayılan olarak PostgreSQL kullan; değilse SQLite
    _default_use_sqlite = 'false' if (DATABASE_URL and 'sqlite' not in DATABASE_URL.lower()) else 'true'
    USE_SQLITE = clean_env_value(os.getenv('USE_SQLITE', _default_use_sqlite), _default_use_sqlite).lower() == 'true'
    
    if DATABASE_URL and not USE_SQLITE:
        # PostgreSQL sürücü tespiti (psycopg2 veya modern psycopg3)
        driver = '+psycopg2'
        try:
            import psycopg2  # noqa: F401
        except ImportError:
            try:
                import psycopg  # noqa: F401
                driver = '+psycopg'
            except ImportError:
                # PostgreSQL sürücüsü bulunamazsa çökmek yerine SQLite'a düş
                import logging
                logging.warning("⚠️ PostgreSQL sürücüsü (psycopg2/psycopg) bulunamadı, yerel SQLite veritabanına geçiliyor.")
                USE_SQLITE = True
                driver = ''

        if not USE_SQLITE:
            if DATABASE_URL.startswith('postgres://'):
                DATABASE_URL = DATABASE_URL.replace('postgres://', f'postgresql{driver}://', 1)
            elif DATABASE_URL.startswith('postgresql://') and '+psycopg' not in DATABASE_URL:
                DATABASE_URL = DATABASE_URL.replace('postgresql://', f'postgresql{driver}://', 1)

            # SSL mode için URL'yi parse et ve sslmode parametresi ekle
            if 'sslmode=' not in DATABASE_URL:
                separator = '&' if '?' in DATABASE_URL else '?'
                DATABASE_URL = f"{DATABASE_URL}{separator}sslmode=require"
        
        connect_args = {
            'connect_timeout': 10,
            'sslmode': clean_env_value(os.getenv('POSTGRES_SSL_MODE', 'require'), 'require'),
        }
        if 'pooler.supabase.com' not in DATABASE_URL and ':6543' not in DATABASE_URL:
            connect_args['options'] = '-c timezone=utc -c statement_timeout=30000'

        SQLALCHEMY_DATABASE_URI = DATABASE_URL
        if IS_SERVERLESS:
            from sqlalchemy.pool import NullPool
            SQLALCHEMY_ENGINE_OPTIONS = {
                'poolclass': NullPool,
                'connect_args': connect_args,
            }
        else:
            SQLALCHEMY_ENGINE_OPTIONS = {
                'pool_pre_ping': True,       # Her sorgu oncesi baglanti kontrolu
                'pool_recycle': 1800,        # 30dk sonra baglanti yenile (stale connection onlemi)
                'pool_size': 15,             # Sabit havuz boyutu (Gunicorn worker basina)
                'max_overflow': 25,          # Ekstra baglanti (yogun trafik icin)
                'pool_timeout': 20,          # Baglanti bekleme suresi (sn)
                'pool_use_lifo': True,       # LIFO - son acilan baglantiyi kullan (daha sicak)
                'connect_args': connect_args
            }
    else:
        # SQLite - backend/data klasorunde (serverless ortamda /tmp)
        data_path = '/tmp/fikir_data' if IS_SERVERLESS else os.path.join(BASE_DIR, 'data')
        os.makedirs(data_path, exist_ok=True)
        SQLALCHEMY_DATABASE_URI = f'sqlite:///{os.path.join(data_path, "fikir_app.db")}'
        SQLALCHEMY_ENGINE_OPTIONS = {
            'pool_pre_ping': True,
            'pool_recycle': 3600,
            'connect_args': {
                'timeout': 20,           # SQLite lock bekleme suresi (sn)
                'check_same_thread': False  # Multi-thread destegi (Gunicorn icin gerekli)
            }
        }
    
    SQLALCHEMY_TRACK_MODIFICATIONS = False
    SQLALCHEMY_ECHO = False
    
    # ==================== JWT ====================
    JWT_SECRET_KEY = os.getenv('JWT_SECRET_KEY', SECRET_KEY)
    JWT_ACCESS_TOKEN_EXPIRES = timedelta(hours=36)  # 36 saat (1.5 gün) - Güvenlik için kısaltıldı
    JWT_ALGORITHM = 'HS256'
    
    # ==================== MAIL ====================
    MAIL_SERVER = os.getenv('MAIL_SERVER', 'mail.fikirogrencitoplulugu.org.tr')
    MAIL_PORT = int(os.getenv('MAIL_PORT', '465'))
    MAIL_USE_SSL = True
    MAIL_USE_TLS = False
    MAIL_USERNAME = os.getenv('MAIL_USERNAME', 'uyelik@fikirogrencitoplulugu.org.tr')
    MAIL_PASSWORD = os.getenv('MAIL_PASSWORD')
    MAIL_DEFAULT_SENDER = os.getenv('MAIL_DEFAULT_SENDER', 'uyelik@fikirogrencitoplulugu.org.tr')
    MAIL_MAX_EMAILS = 100
    
    # ==================== URLS ====================
    # Backend API URL (Render Free domaini yoksa RENDER_EXTERNAL_URL otomatik kullanılır)
    BASE_URL = os.getenv('BASE_URL') or os.getenv('RENDER_EXTERNAL_URL') or 'https://fikir-backend.onrender.com'
    # Frontend/Web URL (email linkleri için)
    # Kullanıcının gördüğü site (Cloudflare). E-posta bağlantıları ve eski sayfa adresleri buraya gider.
    PORTAL_URL = (os.getenv('PORTAL_URL') or 'https://api.dolunaydigital.com').strip().rstrip('/')

    FRONTEND_URL = os.getenv('FRONTEND_URL') or os.getenv('RENDER_EXTERNAL_URL') or 'https://fikirogrencitoplulugu.org.tr'
    
    # ==================== CORS ====================
    # NOT: Mobil uygulamalar için origin yoktur, bu yüzden CORS sadece web için geçerlidir
    # Mobil uygulama güvenliği X-App-Client header kontrolü ile sağlanır
    ALLOWED_ORIGINS_STR = os.getenv('ALLOWED_ORIGINS', '')
    
    if ALLOWED_ORIGINS_STR == '*' or ALLOWED_ORIGINS_STR.strip() == '':
        # Varsayılan olarak frontend web URL'lerine izin ver
        frontend_url = os.getenv('FRONTEND_URL', '')
        # Hem FRONTEND_URL hem de geliştirme ortamları için izin ver
        ALLOWED_ORIGINS = [
            'https://api.dolunaydigital.com',
            'https://fikirogrencitoplulugu.org.tr',
            'https://www.fikirogrencitoplulugu.org.tr',
            'https://quran.fikirogrencitoplulugu.org.tr',
            'http://localhost:3000',
            'http://localhost:3001',
            'http://localhost:3002',
            'http://localhost:5000',
            'http://localhost:5173',
            'http://localhost:19006', 
            'http://127.0.0.1:3000',
            'http://127.0.0.1:3001',
            'http://127.0.0.1:3002',
            'http://127.0.0.1:5000',
            'http://127.0.0.1:5173',
            'http://127.0.0.1:19006'
        ]
        if frontend_url and frontend_url not in ALLOWED_ORIGINS:
            ALLOWED_ORIGINS.append(frontend_url)
        render_ext_url = (os.getenv('RENDER_EXTERNAL_URL') or '').strip().rstrip('/')
        if render_ext_url and render_ext_url not in ALLOWED_ORIGINS:
            ALLOWED_ORIGINS.append(render_ext_url)
    else:
        ALLOWED_ORIGINS = [o.strip() for o in ALLOWED_ORIGINS_STR.split(',') if o.strip()]
    
    CORS_SUPPORTS_CREDENTIALS = True
    CORS_ALLOW_HEADERS = [
        'Content-Type',
        'Authorization',
        'X-Requested-With',
        'X-User-Identifier',
        'X-App-Client',
        'X-App-Version',
        'X-App-Token',
        'X-Fikir-Token',
        'Accept',
        'Origin',
        'Cache-Control'
    ]
    CORS_METHODS = ['GET', 'POST', 'PUT', 'PATCH', 'DELETE', 'OPTIONS']
    CORS_EXPOSE_HEADERS = ['Content-Length', 'X-Request-Id']
    CORS_MAX_AGE = 86400  # 24 saat preflight cache
    
    # ==================== FILE UPLOAD ====================
    MAX_CONTENT_LENGTH = 105 * 1024 * 1024  # 105MB (allows 100MB files + overhead)
    UPLOAD_FOLDER = '/tmp/uploads' if IS_SERVERLESS else os.path.join(BASE_DIR, 'uploads')
    ALLOWED_EXTENSIONS = {'png', 'jpg', 'jpeg', 'gif', 'webp', 'pdf', 'docx'}
    
    # Upload klasörleri
    os.makedirs(UPLOAD_FOLDER, exist_ok=True)
    os.makedirs(os.path.join(UPLOAD_FOLDER, 'profiles'), exist_ok=True)
    os.makedirs(os.path.join(UPLOAD_FOLDER, 'activities'), exist_ok=True)
    os.makedirs(os.path.join(UPLOAD_FOLDER, 'events'), exist_ok=True)
    
    # ==================== ADMIN ====================
    SUPER_ADMIN_EMAIL = os.getenv('SUPER_ADMIN_EMAIL', 'tscvys00@gmail.com')
    ADMIN_MANAGEMENT_SECRET = os.getenv('ADMIN_MANAGEMENT_SECRET', '')
    
    # ==================== LOGGING ====================
    LOG_LEVEL = 'INFO'
    LOG_FILE = '/tmp/app.log' if IS_SERVERLESS else os.path.join(BASE_DIR, 'logs', 'app.log')
    if not IS_SERVERLESS:
        os.makedirs(os.path.dirname(LOG_FILE), exist_ok=True)


class DevelopmentConfig(Config):
    """Development configuration"""
    DEBUG = True
    SQLALCHEMY_ECHO = True
    LOG_LEVEL = 'DEBUG'


class ProductionConfig(Config):
    """Production configuration - Stress Resilience"""
    DEBUG = False
    TESTING = False
    SQLALCHEMY_ECHO = False
    
    # Production guvenlik
    SESSION_COOKIE_SECURE = True
    SESSION_COOKIE_HTTPONLY = True
    SESSION_COOKIE_SAMESITE = 'Strict'  # CSRF koruması güçlendirildi
    
    # Buyuk request koruması - 50MB (DDoS icin)
    MAX_CONTENT_LENGTH = 50 * 1024 * 1024  # 50MB (production'da daha dusuk)
    
    # JSON performans
    JSON_SORT_KEYS = False  # Siralamayi atla = daha hizli serialization


class TestingConfig(Config):
    """Testing configuration"""
    TESTING = True
    SQLALCHEMY_DATABASE_URI = 'sqlite:///:memory:'
    WTF_CSRF_ENABLED = False


# Configuration dictionary
config = {
    'development': DevelopmentConfig,
    'production': ProductionConfig,
    'testing': TestingConfig,
    'default': ProductionConfig
}
