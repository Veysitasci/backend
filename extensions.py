# -*- coding: utf-8 -*-
"""
Flask Extensions - Database, Auth, Cache & Stress Resilience
"""
import hashlib
import ipaddress
import os
import time
import jwt
import logging
import threading
from datetime import datetime, timedelta
from functools import wraps
from flask import request, jsonify, g
from flask_sqlalchemy import SQLAlchemy
from flask_limiter import Limiter
from flask_limiter.util import get_remote_address

logger = logging.getLogger(__name__)

# ==================== RATE LIMITING ====================
def client_ip():
    """Hız sınırında kullanılan istemci IP'si.

    Render'da remote_addr, birçok kullanıcının paylaştığı bir vekil sunucu olabilir; gerçek
    adresi Cloudflare'in kendisinin yazdığı başlıktan alırız. X-Forwarded-For'un ilk değeri
    istemci tarafından uydurulabildiği için kullanılmaz.
    """
    address = get_remote_address()
    if os.getenv('RENDER'):
        address = request.headers.get('CF-Connecting-IP') or request.headers.get('True-Client-Ip') or address
    try:
        parsed = ipaddress.ip_address(address.strip())
    except ValueError:
        return get_remote_address()
    if parsed.version == 6:
        # Tek bir abone koca bir /64 bloğuna sahiptir; adres değiştirerek sınır aşılmasın
        return str(ipaddress.ip_network(f'{parsed}/64', strict=False).network_address)
    return str(parsed)


def is_app_client():
    """Geçerli X-App-Token taşıyan, geliştirici anahtarı kullanmayan istek mi?

    Bu imza kimlik kanıtı değildir: anahtarı uygulama ve site dosyalarının içindedir. Bu yüzden
    yalnızca okuma kolaylığı sağlar, giriş ve yazma sınırlarını kaldırmaz.
    """
    token = request.headers.get('X-App-Token')
    if not token or request.headers.get('X-Fikir-Token'):
        return False
    if not hasattr(g, '_is_app_client'):
        from backend.utils.app_token import validate_app_token
        g._is_app_client = validate_app_token(token)['valid']
    return g._is_app_client


def skip_default_limits():
    """Genel sınırlar uygulama istemcilerini ve sitenin sayfa/dosya isteklerini saymaz."""
    is_page = request.method in ('GET', 'HEAD') and not request.path.startswith('/api')
    return is_page or is_app_client()


limiter = Limiter(
    key_func=client_ip,
    default_limits_exempt_when=skip_default_limits,
    default_limits=["500 per day", "100 per hour", "50 per second"],
    storage_uri="memory://",  # Redis yoksa memory kullan, varsa Redis'e cekilir
    strategy="fixed-window",  # Sabit pencere (sunucu uyumlu)
)

# Hassas endpoint'ler icin ozel limitler (decorator olarak kullanilir)
# Kullanim: @auth_limit  veya  @sensitive_limit
def _auth_account_key():
    """Aynı ağdan aynı hesaba (ya da aynı doğrulama jetonuna) yapılan denemeleri birlikte sayar."""
    data = request.get_json(silent=True)
    data = data if isinstance(data, dict) else {}
    account = data.get('email') or data.get('pendingToken') or data.get('token') or request.args.get('token') or ''
    digest = hashlib.sha256(str(account).strip().lower().encode('utf-8')).hexdigest()
    return f"{client_ip()}:{digest}"


_auth_account_limit = limiter.shared_limit("20 per hour; 5 per minute", scope="auth", key_func=_auth_account_key)
# Yurt/kampüs ağında birçok kişi tek IP paylaşır; ağ sınırı bu yüzden hesap sınırından geniştir
_auth_network_limit = limiter.shared_limit("200 per hour; 30 per minute", scope="auth_network")


def auth_limit(f):
    return _auth_network_limit(_auth_account_limit(f))


_verify_account_limit = limiter.shared_limit("30 per hour; 10 per minute", scope="verify", key_func=_auth_account_key)
_verify_network_limit = limiter.shared_limit("200 per hour; 30 per minute", scope="verify_network")


def verify_limit(f):
    """E-posta doğrulama ve kodu yeniden gönderme; giriş denemelerinden ayrı sayılır."""
    return _verify_network_limit(_verify_account_limit(f))


sensitive_limit = limiter.shared_limit("30 per hour; 10 per minute", scope="sensitive")
api_write_limit = limiter.shared_limit("60 per hour; 5 per second", scope="api_write")

# Custom rate limit key function for API keys (used in fikir_api.py)
@limiter.request_filter
def exempt_master_and_app_tokens():
    """
    Master token ve yetkili iç istemcileri rate limit sayımından temiz şekilde muaf tutar.
    Bu sayede 'Skipping limit: ... Empty value found in parameters' hatası oluşmaz.
    """
    if is_app_client() and (request.method in ('GET', 'HEAD') or request.blueprint == 'fikir_api'):
        return True
    
    import hmac
    _master_token = os.getenv('MASTER_API_TOKEN', '')
    api_key = request.headers.get('X-Fikir-Token')
    if not api_key:
        auth_header = request.headers.get('Authorization', '')
        if auth_header.startswith('Bearer '):
            api_key = auth_header.replace('Bearer ', '').strip()
            
    if _master_token and api_key and hmac.compare_digest(api_key, _master_token):
        return True
        
    return False

def get_api_key_rate_limit_key():
    """
    Sadece harici geliştirici API key istekleri için rate limit uygular.
    Key_func ASLA None dönmemelidir (Flask-Limiter 'Empty value found in parameters' uyarısı verir).
    """
    api_key = request.headers.get('X-Fikir-Token')
    if not api_key:
        auth_header = request.headers.get('Authorization', '')
        if auth_header.startswith('Bearer '):
            api_key = auth_header.replace('Bearer ', '').strip()
            
    if api_key:
        return f"api_key:{api_key}"
    return client_ip()

def get_dynamic_badge_limit():
    """
    Kullanıcının puanına/seviyesine göre dinamik DAKİKALIK limit döner.
    """
    try:
        from flask import request
        from backend.models.user import User
        import hmac
        
        api_key = request.headers.get('X-Fikir-Token')
        if not api_key:
            auth_header = request.headers.get('Authorization', '')
            if auth_header.startswith('Bearer '):
                api_key = auth_header.replace('Bearer ', '').strip()
                
        if not api_key:
            return "100 per minute"
            
        _master_token = os.getenv('MASTER_API_TOKEN', '')
        if _master_token and hmac.compare_digest(api_key, _master_token):
            return "1000000 per minute" # Sınırsız bypass
        
        user = User.query.filter_by(api_key=api_key).first()
        if not user:
            return "100 per minute"
        
        min_limit, _ = user.get_current_limits()
        if min_limit == 0:
            return "1000000 per minute" # Sınırsız
        
        return f"{min_limit} per minute"
    except Exception:
        return "100 per minute"

def get_dynamic_badge_limit_hourly():
    """
    Kullanıcının puanına/seviyesine göre dinamik SAATLİK limit döner.
    """
    try:
        from flask import request
        from backend.models.user import User
        import hmac
        
        api_key = request.headers.get('X-Fikir-Token')
        if not api_key:
            auth_header = request.headers.get('Authorization', '')
            if auth_header.startswith('Bearer '):
                api_key = auth_header.replace('Bearer ', '').strip()
                
        if not api_key:
            return "1000 per hour"
            
        _master_token = os.getenv('MASTER_API_TOKEN', '')
        if _master_token and hmac.compare_digest(api_key, _master_token):
            return "1000000 per hour" # Sınırsız bypass
        
        user = User.query.filter_by(api_key=api_key).first()
        if not user:
            return "1000 per hour"
        
        _, hour_limit = user.get_current_limits()
        if hour_limit == 0:
            return "1000000 per hour" # Sınırsız
        
        return f"{hour_limit} per hour"
    except Exception:
        return "1000 per hour"

# ==================== DATABASE ====================
db = SQLAlchemy()

# ==================== SIMPLE CACHE ====================
class SimpleCache:
    """Thread-safe in-memory cache with TTL support and size limits.
    Flask-Caching gerektirmeden basit ve etkili cache.
    """
    def __init__(self, max_size=2000):
        self._cache = {}
        self._lock = threading.Lock()
        self._max_size = max_size
        self._hits = 0
        self._misses = 0
    
    def get(self, key):
        """Cache'den deger al. Expire olduysa None don."""
        with self._lock:
            item = self._cache.get(key)
            if item is None:
                self._misses += 1
                return None
            if time.time() > item['expires']:
                del self._cache[key]
                self._misses += 1
                return None
            self._hits += 1
            return item['value']
    
    def set(self, key, value, ttl=60):
        """Cache'e deger yaz. ttl: saniye cinsinden yasam suresi."""
        with self._lock:
            # Max size kontrolü — doluysa %20 evict et
            if len(self._cache) >= self._max_size and key not in self._cache:
                self._evict_oldest(int(self._max_size * 0.2))
            self._cache[key] = {
                'value': value,
                'expires': time.time() + ttl
            }
    
    def _evict_oldest(self, count):
        """En eski (en yakın expire) kayıtları sil (lock içinde çağrılmalı)."""
        if not self._cache:
            return
        sorted_keys = sorted(self._cache.keys(), key=lambda k: self._cache[k]['expires'])
        for k in sorted_keys[:count]:
            del self._cache[k]
    
    def delete(self, key):
        """Cache'den key sil."""
        with self._lock:
            self._cache.pop(key, None)
    
    def clear(self):
        """Tum cache'i temizle."""
        with self._lock:
            self._cache.clear()
    
    def cleanup(self):
        """Expire olmus entry'leri temizle."""
        with self._lock:
            now = time.time()
            expired = [k for k, v in self._cache.items() if now > v['expires']]
            for k in expired:
                del self._cache[k]
            return len(expired)
    
    @property
    def size(self):
        """Cache'deki item sayisi."""
        return len(self._cache)
    
    @property
    def hit_rate(self):
        """Cache hit oranı (debug/monitoring için)."""
        total = self._hits + self._misses
        return (self._hits / total * 100) if total > 0 else 0.0

# Global cache instance
cache = SimpleCache()

# ==================== REQUEST TRACKER ====================
class RequestTracker:
    """Aktif request sayisini takip eder. Overload korumasiicin."""
    def __init__(self, max_concurrent=100):
        self._count = 0
        self._lock = threading.Lock()
        self._max = max_concurrent
        self._total_requests = 0
        self._rejected_requests = 0
        self._start_time = time.time()
    
    def acquire(self):
        """Yeni request kabul et. False donerse kapasite dolu."""
        with self._lock:
            self._total_requests += 1
            if self._count >= self._max:
                self._rejected_requests += 1
                return False
            self._count += 1
            return True
    
    def release(self):
        """Request tamamlandi, sayaci dusur."""
        with self._lock:
            self._count = max(0, self._count - 1)
    
    @property
    def active_count(self):
        return self._count
    
    @property
    def stats(self):
        uptime = time.time() - self._start_time
        return {
            'active_requests': self._count,
            'max_concurrent': self._max,
            'total_requests': self._total_requests,
            'rejected_requests': self._rejected_requests,
            'uptime_seconds': round(uptime, 1),
            'requests_per_second': round(self._total_requests / max(uptime, 1), 2)
        }

# Global request tracker - max 100 concurrent (Railway 1 vCPU icin)
request_tracker = RequestTracker(max_concurrent=int(os.getenv('MAX_CONCURRENT_REQUESTS', 100)))

# ==================== CIRCUIT BREAKER ====================
class CircuitBreaker:
    """
    Circuit Breaker Pattern - Cascade failure onlemi.
    Bir servis (DB, external API) surekli hata veriyorsa,
    istekleri bir sure engeller ve sistemi korur.
    
    States: CLOSED (normal) -> OPEN (engelliyor) -> HALF_OPEN (test ediyor)
    """
    CLOSED = 'closed'
    OPEN = 'open'
    HALF_OPEN = 'half_open'
    
    def __init__(self, name, failure_threshold=5, recovery_timeout=30):
        self.name = name
        self.failure_threshold = failure_threshold
        self.recovery_timeout = recovery_timeout
        self._state = self.CLOSED
        self._failure_count = 0
        self._last_failure_time = 0
        self._lock = threading.Lock()
    
    @property
    def state(self):
        with self._lock:
            if self._state == self.OPEN:
                # Recovery suresi doldu mu?
                if time.time() - self._last_failure_time > self.recovery_timeout:
                    self._state = self.HALF_OPEN
                    logger.info(f"[CIRCUIT-BREAKER] {self.name}: OPEN -> HALF_OPEN (test ediliyor)")
            return self._state
    
    def is_available(self):
        """Servis kullanilabilir mi?"""
        return self.state != self.OPEN
    
    def record_success(self):
        """Basarili islem - sayaci sifirla."""
        with self._lock:
            self._failure_count = 0
            if self._state == self.HALF_OPEN:
                self._state = self.CLOSED
                logger.info(f"[CIRCUIT-BREAKER] {self.name}: HALF_OPEN -> CLOSED (recover edildi)")
    
    def record_failure(self):
        """Basarisiz islem - esik asilirsa circuit ac."""
        with self._lock:
            self._failure_count += 1
            self._last_failure_time = time.time()
            if self._failure_count >= self.failure_threshold:
                if self._state != self.OPEN:
                    self._state = self.OPEN
                    logger.warning(
                        f"[CIRCUIT-BREAKER] {self.name}: -> OPEN "
                        f"({self._failure_count} hata, {self.recovery_timeout}sn bekleniyor)"
                    )

# Circuit breaker instance'lari
db_circuit = CircuitBreaker('database', failure_threshold=5, recovery_timeout=30)
external_api_circuit = CircuitBreaker('external_api', failure_threshold=3, recovery_timeout=60)


# ==================== CACHED RESPONSE DECORATOR ====================
def cached_response(ttl=60, key_prefix=None):
    """
    Endpoint response'unu cache'leyen decorator.
    Stres altinda tekrarlayan istekleri DB'ye gondermez.
    
    Kullanim:
        @app.route('/api/data')
        @cached_response(ttl=30)  # 30 saniye cache
        def get_data():
            return jsonify(heavy_query())
    
    Args:
        ttl: Cache suresi (saniye). Default 60sn.
        key_prefix: Cache key oneki. None ise request path kullanilir.
    """
    def decorator(f):
        @wraps(f)
        def decorated(*args, **kwargs):
            # Cache key = prefix + path + query string
            prefix = key_prefix or f.__name__
            cache_key = f"resp:{prefix}:{request.path}:{request.query_string.decode('utf-8', errors='ignore')}"
            
            # Cache'den dene
            cached = cache.get(cache_key)
            if cached is not None:
                return cached
            
            # Fonksiyonu calistir
            result = f(*args, **kwargs)
            
            # Basarili response'lari cache'le
            if hasattr(result, 'status_code'):
                if result.status_code < 400:
                    cache.set(cache_key, result, ttl=ttl)
            elif isinstance(result, tuple):
                status = result[1] if len(result) > 1 else 200
                if status < 400:
                    cache.set(cache_key, result, ttl=ttl)
            else:
                cache.set(cache_key, result, ttl=ttl)
            
            return result
        return decorated
    return decorator


# ==================== JWT CONFIGURATION ====================
JWT_ALGORITHM = 'HS256'
JWT_EXPIRATION_HOURS = int(os.getenv('JWT_EXPIRATION_HOURS', '36'))  # 36 saat (1.5 gün) - Güvenlik için kısaltıldı


# ==================== TOKEN FUNCTIONS ====================

def generate_token(user_id, token_type='auth', expires_in=None, session_id=None):
    """
    JWT token oluştur
    
    Args:
        user_id: Kullanıcı ID'si
        token_type: Token tipi ('auth', 'verification', 'password_reset')
        expires_in: Token geçerlilik süresi (saniye). None ise default kullanılır.
        session_id: Oturum ID'si (auth token'lar için opsiyonel)
    
    Returns:
        JWT token string
    """
    from flask import current_app
    
    if expires_in is None:
        expires_in = JWT_EXPIRATION_HOURS * 3600
    
    payload = {
        'sub': str(user_id),
        'type': token_type,
        'iat': datetime.utcnow(),
        'exp': datetime.utcnow() + timedelta(seconds=expires_in)
    }
    
    if session_id:
        payload['sid'] = session_id
        
    secret_key = current_app.config.get('SECRET_KEY')
    token = jwt.encode(payload, secret_key, algorithm=JWT_ALGORITHM)
    logger.debug(f"Token oluşturuldu - User: {user_id}, Type: {token_type}")
    
    return token


def decode_token(token):
    """
    JWT token'ı decode et
    
    Args:
        token: JWT token string
    
    Returns:
        Decoded payload dict
    
    Raises:
        jwt.ExpiredSignatureError: Token süresi dolmuş
        jwt.InvalidTokenError: Token geçersiz
    """
    from flask import current_app
    
    try:
        secret_key = current_app.config.get('SECRET_KEY')
        payload = jwt.decode(token, secret_key, algorithms=[JWT_ALGORITHM])
        return payload
    except jwt.ExpiredSignatureError:
        logger.warning("Token süresi dolmuş")
        raise
    except jwt.DecodeError as e:
        logger.warning(f"Token decode hatası: {e}")
        raise jwt.InvalidTokenError("Token decode failed")
    except jwt.InvalidTokenError as e:
        logger.warning(f"Geçersiz token: {e}")
        raise


# ==================== DECORATORS ====================

def token_required(f):
    """
    Token doğrulama decorator'ı
    Tüm auth gerektiren endpoint'ler için kullanılır
    
    Usage:
        @token_required
        def my_protected_route():
            user_id = request.user_id  # Token'dan gelen user ID
            ...
    """
    @wraps(f)
    def decorated(*args, **kwargs):
        # Authorization header'dan token al
        auth_header = request.headers.get('Authorization', '')
        
        if not auth_header:
            logger.warning("Token bulunamadı - Authorization header eksik")
            return jsonify({
                'error': 'Token required',
                'message': 'Token is invalid!'
            }), 401
        
        # "Bearer " prefix'ini kaldır
        token = auth_header.replace('Bearer ', '').strip()
        
        if not token:
            logger.warning("Token boş")
            return jsonify({
                'error': 'Token required',
                'message': 'Token is invalid!'
            }), 401
        
        # Token formatını kontrol et (JWT 3 parçalı olmalı)
        token_parts = token.split('.')
        if len(token_parts) != 3:
            logger.warning(f"Geçersiz token formatı - {len(token_parts)} segment")
            return jsonify({
                'error': 'Invalid token format',
                'message': 'Token is invalid!'
            }), 401
        
        try:
            # Token'ı decode et
            payload = decode_token(token)
            
            # Token tipini kontrol et (auth token'ı olmalı)
            token_type = payload.get('type', 'auth')
            if token_type != 'auth':
                logger.warning(f"Yanlış token tipi: {token_type}")
                return jsonify({
                    'error': 'Invalid token type',
                    'message': 'Token is invalid!'
                }), 401
            
            # User ID'yi request'e ekle
            request.user_id = int(payload['sub'])
            logger.debug(f"Token doğrulandı - User ID: {request.user_id}")
            
        except jwt.ExpiredSignatureError:
            logger.warning("Token süresi dolmuş")
            return jsonify({
                'error': 'Token expired',
                'message': 'Token is invalid!'
            }), 401
            
        except jwt.InvalidTokenError:
            logger.warning("Geçersiz token")
            return jsonify({
                'error': 'Invalid token',
                'message': 'Token is invalid!'
            }), 401
            
        except Exception as e:
            logger.error(f"Token doğrulama hatası: {e}")
            return jsonify({
                'error': 'Authentication failed',
                'message': 'Token is invalid!'
            }), 401
        
        return f(*args, **kwargs)
    
    return decorated


def admin_required(f):
    """
    Admin yetkisi gerektiren decorator
    token_required ile birlikte kullanılmalı
    
    Usage:
        @token_required
        @admin_required
        def admin_only_route():
            ...
    """
    @wraps(f)
    def decorated(*args, **kwargs):
        # token_required tarafından eklenen user_id'yi al
        user_id = getattr(request, 'user_id', None)
        
        if not user_id:
            return jsonify({
                'error': 'Unauthorized',
                'message': 'Token required'
            }), 401
        
        # User'ı database'den kontrol et
        from backend.models.user import User
        user = db.session.get(User, user_id)
        
        if not user:
            logger.warning(f"User bulunamadı: {user_id}")
            return jsonify({
                'error': 'Unauthorized',
                'message': 'User not found'
            }), 401
        
        # Admin kontrolü
        if user.role not in ['admin', 'super_admin']:
            logger.warning(f"Yetkisiz erişim denemesi - User: {user_id}")
            return jsonify({
                'error': 'Forbidden',
                'message': 'Admin access required'
            }), 403
        
        # User objesini request'e ekle
        request.current_user = user
        
        return f(*args, **kwargs)
    
    return decorated


def super_admin_required(f):
    """
    Super admin yetkisi gerektiren decorator
    token_required ile birlikte kullanılmalı
    
    Usage:
        @token_required
        @super_admin_required
        def super_admin_only_route():
            ...
    """
    @wraps(f)
    def decorated(*args, **kwargs):
        user_id = getattr(request, 'user_id', None)
        
        if not user_id:
            return jsonify({
                'error': 'Unauthorized',
                'message': 'Token required'
            }), 401
        
        from backend.models.user import User
        user = db.session.get(User, user_id)
        
        if not user:
            return jsonify({
                'error': 'Unauthorized',
                'message': 'User not found'
            }), 401
        
        if user.role != 'super_admin':
            logger.warning(f"Super admin erişim denemesi - User: {user_id}")
            return jsonify({
                'error': 'Forbidden',
                'message': 'Super admin access required'
            }), 403
        
        request.current_user = user
        
        return f(*args, **kwargs)
    
    return decorated