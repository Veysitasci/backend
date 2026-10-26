from functools import wraps
from flask import request, jsonify, current_app, g
import jwt
import logging
from collections import namedtuple

# Model ve extension importları çakışmayı önlemek için fonksiyon içlerine taşındı
# from backend.models.user import User, UserSession
# from backend.extensions import db

logger = logging.getLogger(__name__)

# Device tipi constants
DEVICE_MOBILE = 'mobile'
DEVICE_WEB = 'web'
DEVICE_UNKNOWN = 'unknown'

def get_device_type():
    """
    Request'ten device tipi belirle
    Sırasıyla kontrol:
    1. X-App-Client header (FIKIR-Mobile-App -> mobile)
    2. X-Device-Type header (explicit)
    3. User-Agent (mobile patterns)
    4. Default: web
    """
    # 1. X-App-Client header kontrol
    app_client = request.headers.get('X-App-Client', '')
    if 'FIKIR-Mobile-App' in app_client or 'Mobile' in app_client:
        return DEVICE_MOBILE
    
    # 2. X-Device-Type header kontrol
    device_type = request.headers.get('X-Device-Type', '').lower()
    if device_type in [DEVICE_MOBILE, DEVICE_WEB]:
        return device_type
    
    # 3. User-Agent kontrol
    user_agent = request.headers.get('User-Agent', '').lower()
    mobile_keywords = ['mobile', 'android', 'iphone', 'ipad', 'windows phone', 'expo']
    if any(keyword in user_agent for keyword in mobile_keywords):
        return DEVICE_MOBILE
    
    # 4. Request'te X-App-Token varsa mobile assume et
    if request.headers.get('X-App-Token'):
        return DEVICE_MOBILE
    
    # Default: web
    return DEVICE_WEB

def get_device_id():
    """Device ID'sini header'dan al"""
    return request.headers.get('X-Device-ID', request.headers.get('X-Device-Id', 'unknown'))

def check_mobile_auth():
    """
    Mobil cihazlar için X-App-Token validation
    Sadece mobile request'ler için çalışır
    Returns: (is_valid, user_object, error_message)
    """
    from backend.utils.app_token import validate_app_token
    
    app_token = request.headers.get('X-App-Token')
    if not app_token:
        return False, None, 'X-App-Token header gerekli'
    
    validation_result = validate_app_token(app_token)
    if not validation_result['valid']:
        return False, None, validation_result['error']
    
    # Dummy user object oluştur
    AppUser = namedtuple('AppUser', ['id', 'username', 'role', 'is_active', 'device_id', 'device_type'])
    user = AppUser(
        id=0,
        username='app_mobile',
        role='mobile_user',
        is_active=True,
        device_id=validation_result['device_id'],
        device_type=DEVICE_MOBILE
    )
    
    return True, user, None

def check_api_key_auth():
    """
    API Key (X-Fikir-Token) validation for developer API access
    Returns: (is_valid, user_object, error_message)
    """
    from backend.models.user import User
    from backend.extensions import db
    
    api_key = request.headers.get('X-Fikir-Token')
    if not api_key:
        return False, None, 'X-Fikir-Token header gerekli'
    
    # API key ile kullanıcı bul
    user = User.query.filter_by(api_key=api_key).first()
    if not user:
        return False, None, 'Geçersiz API anahtarı'
    
    if not user.is_active:
        return False, None, 'Kullanıcı hesabı aktif değil'
    
    # API user object
    ApiUser = namedtuple('ApiUser', ['id', 'username', 'role', 'is_active', 'device_id', 'device_type', 'api_key'])
    api_user = ApiUser(
        id=user.id,
        username=user.username,
        role=user.role,
        is_active=user.is_active,
        device_id=get_device_id(),
        device_type=DEVICE_WEB,
        api_key=api_key
    )
    
    logger.debug(f"[API KEY AUTH] ✅ User: {user.username}")
    return True, api_user, None


def check_web_auth():
    """
    Web client'ler için JWT validation
    Web client'ler açık kalabilir veya JWT ile koruma altına alınabilir
    Returns: (is_valid, user_object, error_message)
    """
    # Önce API key kontrol et (X-Fikir-Token)
    api_key = request.headers.get('X-Fikir-Token')
    if api_key:
        return check_api_key_auth()
    
    auth_header = request.headers.get('Authorization', '')
    
    if not auth_header or not auth_header.startswith('Bearer '):
        # JWT yok - web için açık, User none döndür (anonymous)
        WebUser = namedtuple('WebUser', ['id', 'username', 'role', 'is_active', 'device_id', 'device_type'])
        user = WebUser(
            id=None,
            username='anonymous_web',
            role='guest',
            is_active=True,
            device_id=get_device_id(),
            device_type=DEVICE_WEB
        )
        return True, user, None  # Web açık kalır
    
    # JWT var, kontrol et
    token = auth_header.replace('Bearer ', '').strip()
    
    if not token or len(token.split('.')) != 3:
        return False, None, 'Invalid token format'
    
    try:
        from backend.models.user import User, UserSession
        from backend.extensions import db
        
        secret_key = current_app.config.get('SECRET_KEY')
        data = jwt.decode(token, secret_key, algorithms=['HS256'])
        
        if data.get('type') != 'auth':
            return False, None, 'Invalid token type'
        
        user_id = int(data['sub'])
        session_id = data.get('sid')
        
        user = db.session.get(User, user_id)
        if not user:
            return False, None, 'User not found'
        
        # Session kontrolü
        if data.get('type') == 'auth' and session_id:
            user_session = db.session.get(UserSession, session_id)
            if not user_session or not user_session.is_active:
                return False, None, 'Session expired'
            
            from datetime import datetime
            user_session.last_active_at = datetime.utcnow()
            try:
                db.session.commit()
            except:
                db.session.rollback()
        
        return True, user, None
        
    except jwt.ExpiredSignatureError:
        return False, None, 'Token expired'
    except jwt.InvalidTokenError:
        return False, None, 'Invalid token'
    except Exception as e:
        return False, None, str(e)

def device_aware_auth(f):
    """
    ✅ GLOBAL DECORATOR - Tüm endpointler için
    Device type'ı kontrol eder ve ona göre auth yapar:
    - Mobile: X-App-Token zorunlu (device kontrol)
    - Web: JWT isteğe bağlı (açık veya authenticated)
    """
    @wraps(f)
    def decorated(*args, **kwargs):
        device_type = get_device_type()
        device_id = get_device_id()
        
        logger.debug(f"[DEVICE] Device type: {device_type}, Device ID: {device_id}")
        
        # Store device info in request context
        g.device_type = device_type
        g.device_id = device_id
        
        if device_type == DEVICE_MOBILE:
            # ✅ MOBIL: X-App-Token ZORUNLU
            is_valid, user, error = check_mobile_auth()
            if not is_valid:
                logger.warning(f"[MOBILE AUTH] Failed: {error}")
                return jsonify({'error': 'Mobile authentication failed', 'message': error}), 401
            
            logger.debug(f"[MOBILE AUTH] ✅ Authorized - Device: {user.device_id}")
            return f(user, *args, **kwargs)
        
        else:  # DEVICE_WEB or DEVICE_UNKNOWN
            # ✅ WEB: Açık (JWT isteğe bağlı)
            is_valid, user, error = check_web_auth()
            if not is_valid:
                logger.warning(f"[WEB AUTH] Failed: {error}")
                return jsonify({'error': 'Web authentication failed', 'message': error}), 401
            
            logger.debug(f"[WEB AUTH] ✅ Authorized - User: {user.username}")
            return f(user, *args, **kwargs)
    
    return decorated

def token_required(f):
    @wraps(f)
    def decorated(*args, **kwargs):
        from backend.models.user import User, UserSession
        from backend.extensions import db
        auth_header = request.headers.get('Authorization', '')
        
        if not auth_header:
            logger.warning(f"[TOKEN] No Authorization header in request to {request.path}")
            return jsonify({'error': 'Token required', 'message': 'Token is invalid!'}), 401
        
        token = auth_header.replace('Bearer ', '').strip()
        
        if not token:
            logger.warning(f"[TOKEN] Empty token after Bearer removal in {request.path}")
            return jsonify({'error': 'Token required', 'message': 'Token is invalid!'}), 401
        
        # Check token format (JWT must have 3 parts)
        if len(token.split('.')) != 3:
            logger.warning(f"[TOKEN] Invalid token format (not 3 segments) in {request.path}")
            return jsonify({'error': 'Not enough segments', 'message': 'Token is invalid!'}), 401
        
        try:
            # Config'den SECRET_KEY al
            secret_key = current_app.config.get('SECRET_KEY')
            data = jwt.decode(token, secret_key, algorithms=['HS256'])
            
            # Check token type
            if data.get('type') != 'auth':
                logger.warning(f"[TOKEN] Invalid token type: {data.get('type')} (expected 'auth') in {request.path}")
                return jsonify({'error': 'Invalid token type', 'message': 'Token is invalid!'}), 401
            
            user_id = int(data['sub'])
            session_id = data.get('sid')
            request.user_id = user_id
            request.session_id = session_id
            
            # User objesini fetch et ve decorated function'a gönder
            user = db.session.get(User, user_id)
            if not user:
                logger.warning(f"[TOKEN] User not found: {user_id} in {request.path}")
                return jsonify({'error': 'User not found', 'message': 'Token is invalid!'}), 401
                
            # Eğer auth token ise session kontrolü yap
            if data.get('type') == 'auth' and session_id:
                user_session = db.session.get(UserSession, session_id)
                if not user_session or user_session.user_id != user_id or not user_session.is_active:
                    logger.warning(f"[TOKEN] Session inactive or deleted: session_id={session_id} for user_id={user_id}")
                    return jsonify({'error': 'Session expired', 'message': 'Oturumunuz başka bir cihazdan giriş yapıldığı için sonlandırılmıştır.'}), 401
                
                # Update last active
                from datetime import datetime
                user_session.last_active_at = datetime.utcnow()
                try:
                    db.session.commit()
                except Exception as e:
                    logger.error(f"[TOKEN] Error updating session last_active_at: {e}")
                    db.session.rollback()

            logger.debug(f"[TOKEN] ✅ Valid token for user_id={user_id} in {request.path}")
            
        except jwt.ExpiredSignatureError:
            logger.warning(f"[TOKEN] Expired token in {request.path}")
            return jsonify({'error': 'Token expired', 'message': 'Token is invalid!'}), 401
        except jwt.DecodeError:
            logger.warning(f"[TOKEN] Token decode failed in {request.path}")
            return jsonify({'error': 'Token decode failed', 'message': 'Token is invalid!'}), 401
        except jwt.InvalidTokenError as e:
            logger.warning(f"[TOKEN] Invalid token in {request.path}: {str(e)}")
            return jsonify({'error': 'Invalid token', 'message': 'Token is invalid!'}), 401
        except Exception as e:
            logger.error(f"[TOKEN] Token validation error in {request.path}: {str(e)}")
            return jsonify({'error': 'Authentication failed', 'message': 'Token is invalid!'}), 401
        
        return f(user, *args, **kwargs)
    return decorated

def developer_token_required(f):
    """
    Hem API Key (X-Fikir-Token), App Token (X-App-Token) hem de JWT kabul eden decorator.
    Sırayı: API Key -> App Token -> Master Token -> JWT
    """
    @wraps(f)
    def decorated(*args, **kwargs):
        from backend.models.user import User
        from backend.extensions import db
        from backend.utils.app_token import validate_app_token
        from flask import g
        
        # 0. CORS Preflight Muafiyeti
        if request.method == 'OPTIONS':
            return f(None, *args, **kwargs)

        # 1. Check for X-Fikir-Token (API Key)
        api_key = request.headers.get('X-Fikir-Token')
        if api_key:
            # 🚀 KARA LİSTE KONTROLÜ
            from backend.models.user import BlacklistedToken
            if db.session.query(BlacklistedToken).filter_by(token=api_key).first():
                logger.warning(f"[TOKEN] Blacklisted token attempted: {api_key}")
                return jsonify({'error': 'Unauthorized', 'message': 'Bu API anahtarı iptal edilmiştir.'}), 401

            user = db.session.query(User).filter_by(api_key=api_key).first()
            if user:
                # API Key ile gelirse session logic'ine gerek yok
                # Ama user'ı context'e ekleyelim
                request.user_id = user.id
                g.current_user = user # app.after_request için kritik
                logger.debug(f"[TOKEN] X-Fikir-Token validated for user {user.id} in {request.path}")
                return f(user, *args, **kwargs)
            
            # Master Fikir Token fallback - Veritabanında kullanıcı yoksa bile erişime izin ver
            import os
            import hmac as _hmac
            _master_token = os.getenv('MASTER_API_TOKEN', '')
            if _master_token and _hmac.compare_digest(api_key, _master_token):
                logger.debug(f"[TOKEN] Master Fikir Token used for {request.path}")
                # Route fonksiyonları user nesnesi beklediği için dummy bir nesne gönder
                from collections import namedtuple
                SystemUser = namedtuple('SystemUser', ['id', 'username', 'role', 'is_active'])
                system_user = SystemUser(id=None, username='system_dev', role='developer', is_active=True)
                request.user_id = None
                g.current_user = system_user # app.after_request için
                return f(system_user, *args, **kwargs)
            
            # 🚀 EĞER BURAYA GELDİYSEK: API Key var ama geçersiz!
            # Diğer metodlara (App Token vb.) geçmesine izin verme, direkt reddet.
            logger.warning(f"[TOKEN] Invalid API key attempted: {api_key} in {request.path}")
            return jsonify({'error': 'Unauthorized', 'message': 'Geçersiz veya iptal edilmiş API anahtarı.'}), 401

        # 2. Check for X-App-Token (Mobile App Token)
        app_token = request.headers.get('X-App-Token')
        if app_token:
            validation_result = validate_app_token(app_token)
            if validation_result['valid']:
                logger.debug(f"[TOKEN] X-App-Token validated for device {validation_result['device_id']} in {request.path}")
                # Route fonksiyonları user nesnesi beklediği için dummy bir nesne gönder (app kullanıcı)
                from collections import namedtuple
                AppUser = namedtuple('AppUser', ['id', 'username', 'role', 'is_active', 'device_id'])
                app_user = AppUser(
                    id=None, 
                    username='app_mobile', 
                    role='mobile_user', 
                    is_active=True,
                    device_id=validation_result['device_id']
                )
                request.user_id = None
                g.current_user = app_user # app.after_request için
                request.device_id = validation_result['device_id']
                return f(app_user, *args, **kwargs)
            else:
                logger.warning(f"[TOKEN] X-App-Token validation failed: {validation_result['error']} in {request.path}")

        # 3. Fallback to JWT via token_required
        return token_required(f)(*args, **kwargs)
    return decorated

def mobile_app_token_required(f):
    """
    Sadece mobil app token'ını kontrol eder (X-App-Token)
    Web client'leri (JWT) kontrol etmez - AÇIK
    Mobil uygulama endpointleri için kullan
    """
    @wraps(f)
    def decorated(*args, **kwargs):
        from backend.utils.app_token import validate_app_token
        
        # 1. Check for X-App-Token (Mobile App Token) - ZORUNLUx
        app_token = request.headers.get('X-App-Token')
        if app_token:
            validation_result = validate_app_token(app_token)
            if validation_result['valid']:
                logger.debug(f"[MOBILE] X-App-Token validated for device {validation_result['device_id']} in {request.path}")
                # Route fonksiyonları user nesnesi beklediği için dummy bir nesne gönder (app kullanıcı)
                from collections import namedtuple
                AppUser = namedtuple('AppUser', ['id', 'username', 'role', 'is_active', 'device_id'])
                app_user = AppUser(
                    id=0, 
                    username='app_mobile', 
                    role='mobile_user', 
                    is_active=True,
                    device_id=validation_result['device_id']
                )
                request.user_id = 0
                request.device_id = validation_result['device_id']
                return f(app_user, *args, **kwargs)
            else:
                logger.warning(f"[MOBILE] X-App-Token validation failed: {validation_result['error']} in {request.path}")
                return jsonify({'error': 'Invalid app token', 'message': validation_result['error']}), 401
        
        # X-App-Token yoksa 401 döndür
        logger.warning(f"[MOBILE] No X-App-Token header in {request.path}")
        return jsonify({'error': 'App token required', 'message': 'X-App-Token header is required for mobile app'}), 401
    return decorated

def token_optional(f):
    """Token varsa user'ı çeker, yoksa None döner ama isteği bloklamaz"""
    @wraps(f)
    def decorated(*args, **kwargs):
        from backend.models.user import User, UserSession
        from backend.extensions import db
        auth_header = request.headers.get('Authorization', '')
        user = None
        
        if auth_header and auth_header.startswith('Bearer '):
            token = auth_header.replace('Bearer ', '').strip()
            if token and len(token.split('.')) == 3:
                try:
                    secret_key = current_app.config.get('SECRET_KEY')
                    data = jwt.decode(token, secret_key, algorithms=['HS256'])
                    if data.get('type') == 'auth':
                        user_id = int(data['sub'])
                        session_id = data.get('sid')
                        user = db.session.get(User, user_id)
                        
                        if data.get('type') == 'auth' and session_id:
                            from backend.models.user import UserSession
                            user_session = db.session.get(UserSession, session_id)
                            if user_session and user_session.is_active:
                                request.user_id = user_id
                                request.session_id = session_id
                            else:
                                user = None # session invalid, downgrade to anonymous
                        else:
                            request.user_id = user_id
                            request.session_id = session_id
                except:
                    # Token geçersizse sessizce devam et
                    pass
        
        return f(user, *args, **kwargs)
    return decorated

def admin_required(f):
    @wraps(f)
    def decorated(*args, **kwargs):
        from backend.models.user import User, UserSession
        from backend.extensions import db
        auth_header = request.headers.get('Authorization', '')
        
        if not auth_header:
            return jsonify({'error': 'Token required', 'message': 'Token is invalid!'}), 401
        
        token = auth_header.replace('Bearer ', '').strip()
        
        if not token or len(token.split('.')) != 3:
            return jsonify({'error': 'Not enough segments', 'message': 'Token is invalid!'}), 401
        
        try:
            secret_key = current_app.config.get('SECRET_KEY')
            data = jwt.decode(token, secret_key, algorithms=['HS256'])
            
            if data.get('type') != 'auth':
                return jsonify({'error': 'Invalid token type', 'message': 'Token is invalid!'}), 401
            
            user_id = int(data['sub'])
            session_id = data.get('sid')
            user = db.session.get(User, user_id)
            
            if not user or user.role not in ['admin', 'super_admin']:
                return jsonify({'message': 'Admin access required!'}), 403
            
            if data.get('type') == 'auth' and session_id:
                from backend.models.user import UserSession
                user_session = db.session.get(UserSession, session_id)
                if not user_session or not user_session.is_active:
                    return jsonify({'error': 'Session expired', 'message': 'Oturumunuz geçersiz.'}), 401
                
                # Update last active
                from datetime import datetime
                user_session.last_active_at = datetime.utcnow()
                try:
                    db.session.commit()
                except Exception:
                    db.session.rollback()

            request.user_id = user_id
            request.session_id = session_id
            
        except jwt.ExpiredSignatureError:
            return jsonify({'error': 'Token expired', 'message': 'Token is invalid!'}), 401
        except jwt.InvalidTokenError:
            return jsonify({'error': 'Invalid token', 'message': 'Token is invalid!'}), 401
        except Exception as e:
            logger.error(f"Admin token validation error: {str(e)}")
            return jsonify({'error': 'Authentication failed', 'message': 'Token is invalid!'}), 401
        
        return f(user, *args, **kwargs)
    return decorated

def super_admin_required(f):
    @wraps(f)
    def decorated(*args, **kwargs):
        from backend.models.user import User, UserSession
        from backend.extensions import db
        auth_header = request.headers.get('Authorization', '')
        
        if not auth_header:
            return jsonify({'error': 'Token required', 'message': 'Token is invalid!'}), 401
        
        token = auth_header.replace('Bearer ', '').strip()
        
        if not token or len(token.split('.')) != 3:
            return jsonify({'error': 'Not enough segments', 'message': 'Token is invalid!'}), 401
        
        try:
            secret_key = current_app.config.get('SECRET_KEY')
            data = jwt.decode(token, secret_key, algorithms=['HS256'])
            
            if data.get('type') != 'auth':
                return jsonify({'error': 'Invalid token type', 'message': 'Token is invalid!'}), 401
            
            user_id = int(data['sub'])
            session_id = data.get('sid')
            user = db.session.get(User, user_id)
            
            if not user or user.role != 'super_admin':
                return jsonify({'message': 'Super admin access required!'}), 403
            
            if data.get('type') == 'auth' and session_id:
                from backend.models.user import UserSession
                user_session = db.session.get(UserSession, session_id)
                if not user_session or not user_session.is_active:
                    return jsonify({'error': 'Session expired', 'message': 'Oturumunuz geçersiz.'}), 401
                
                # Update last active
                from datetime import datetime
                user_session.last_active_at = datetime.utcnow()
                try:
                    db.session.commit()
                except Exception:
                    db.session.rollback()

            request.user_id = user_id
            request.session_id = session_id
            
        except jwt.ExpiredSignatureError:
            return jsonify({'error': 'Token expired', 'message': 'Token is invalid!'}), 401
        except jwt.InvalidTokenError:
            return jsonify({'error': 'Invalid token', 'message': 'Token is invalid!'}), 401
        except Exception as e:
            logger.error(f"Super admin token validation error: {str(e)}")
            return jsonify({'error': 'Authentication failed', 'message': 'Token is invalid!'}), 401
        
        return f(user, *args, **kwargs)
    return decorated