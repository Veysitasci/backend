# -*- coding: utf-8 -*-
"""
Security Utilities - Input Validation, Sanitization, HTTPS Check
"""
import re
import bleach
import logging
from flask import request, jsonify
from functools import wraps

logger = logging.getLogger(__name__)

# ==================== INPUT VALIDATION ====================

def sanitize_string(value: str, max_length: int = 1000) -> str:
    """
    String'i temizle ve güvenli hale getir
    - HTML tag'lerini kaldır
    - XSS saldırılarını önle
    - Maksimum uzunluk kontrolü
    """
    if not isinstance(value, str):
        return str(value) if value else ''
    
    # HTML tag'lerini temizle
    cleaned = bleach.clean(value, tags=[], strip=True)
    
    # Maksimum uzunluk kontrolü
    if len(cleaned) > max_length:
        cleaned = cleaned[:max_length]
    
    return cleaned.strip()


def sanitize_email(email: str) -> str:
    """Email'i temizle ve doğrula"""
    if not email:
        return ''
    
    email = email.strip().lower()
    
    # Email regex
    email_pattern = re.compile(r'^[a-zA-Z0-9._%+-]+@[a-zA-Z0-9.-]+\.[a-zA-Z]{2,}$')
    if not email_pattern.match(email):
        raise ValueError('Geçersiz email formatı')
    
    return email


def sanitize_username(username: str) -> str:
    """Kullanıcı adını temizle ve doğrula"""
    if not username:
        return ''
    
    username = username.strip()
    
    # Sadece harf, rakam, alt çizgi ve tire
    if not re.match(r'^[a-zA-Z0-9_-]{3,30}$', username):
        raise ValueError('Kullanıcı adı sadece harf, rakam, alt çizgi ve tire içerebilir (3-30 karakter)')
    
    return username


def sanitize_password(password: str) -> str:
    """Şifreyi kontrol et (temizleme yapılmaz, sadece doğrulama)"""
    if not password:
        raise ValueError('Şifre gerekli')
    
    if len(password) < 6:
        raise ValueError('Şifre en az 6 karakter olmalı')
    
    if len(password) > 128:
        raise ValueError('Şifre çok uzun (maksimum 128 karakter)')
    
    return password


def sanitize_json_input(data: dict, allowed_keys: list = None) -> dict:
    """
    JSON input'u temizle
    - Sadece izin verilen key'leri al
    - String değerleri sanitize et
    """
    if not isinstance(data, dict):
        raise ValueError('Geçersiz input formatı')
    
    cleaned = {}
    
    for key, value in data.items():
        # İzin verilen key kontrolü
        if allowed_keys and key not in allowed_keys:
            continue
        
        # String değerleri temizle
        if isinstance(value, str):
            cleaned[key] = sanitize_string(value)
        elif isinstance(value, (int, float, bool)):
            cleaned[key] = value
        elif isinstance(value, list):
            cleaned[key] = [sanitize_string(str(item)) if isinstance(item, str) else item for item in value]
        elif isinstance(value, dict):
            cleaned[key] = sanitize_json_input(value)
        else:
            cleaned[key] = value
    
    return cleaned


# ==================== HTTPS CHECK ====================

def require_https(f):
    """
    Production'da HTTPS zorunlu kontrolü
    """
    @wraps(f)
    def decorated(*args, **kwargs):
        # Development'da kontrol yapma
        if request.is_secure or request.headers.get('X-Forwarded-Proto') == 'https':
            return f(*args, **kwargs)
        
        # Production kontrolü
        from flask import current_app
        if not current_app.config.get('DEBUG', False):
            # Production'da HTTPS zorunlu
            if not request.is_secure and request.headers.get('X-Forwarded-Proto') != 'https':
                logger.warning(f"⚠️ [SECURITY] HTTPS required but request is not secure: {request.url}")
                return jsonify({
                    'error': 'HTTPS required',
                    'message': 'This endpoint requires HTTPS connection'
                }), 403
        
        return f(*args, **kwargs)
    
    return decorated


# ==================== API KEY VALIDATION ====================

def validate_api_key(api_key: str) -> bool:
    """
    API Key doğrulama
    Dosya indirme gibi özel endpoint'ler için kullanılır
    """
    import os
    expected_key = os.getenv('API_SECRET_KEY')
    
    if not expected_key:
        logger.warning("⚠️ [SECURITY] API_SECRET_KEY environment variable not set")
        return False
    
    # Constant-time comparison (timing attack önleme)
    import hmac
    return hmac.compare_digest(api_key, expected_key)


def require_api_key(f):
    """
    API Key gerektiren decorator
    """
    @wraps(f)
    def decorated(*args, **kwargs):
        api_key = request.headers.get('X-API-Key') or request.args.get('api_key')
        
        if not api_key:
            logger.warning(f"⚠️ [SECURITY] API key missing for {request.path}")
            return jsonify({
                'error': 'API key required',
                'message': 'This endpoint requires a valid API key'
            }), 401
        
        if not validate_api_key(api_key):
            logger.warning(f"⚠️ [SECURITY] Invalid API key for {request.path}")
            return jsonify({
                'error': 'Invalid API key',
                'message': 'The provided API key is invalid'
            }), 401
        
        return f(*args, **kwargs)
    
    return decorated


# ==================== FILE VALIDATION ====================

ALLOWED_FILE_EXTENSIONS = {
    'image': {'png', 'jpg', 'jpeg', 'gif', 'webp'},
    'document': {'pdf', 'docx', 'txt'},
    'audio': {'mp3', 'wav', 'ogg'},
    'video': {'mp4', 'webm'}
}

MAX_FILE_SIZES = {
    'image': 10 * 1024 * 1024,  # 10MB
    'document': 50 * 1024 * 1024,  # 50MB
    'audio': 100 * 1024 * 1024,  # 100MB
    'video': 200 * 1024 * 1024,  # 200MB
}


def validate_file(filename: str, file_type: str = 'image', file_size: int = None) -> tuple[bool, str]:
    """
    Dosya doğrulama
    Returns: (is_valid, error_message)
    """
    if not filename:
        return False, 'Dosya adı gerekli'
    
    # Dosya uzantısını kontrol et
    ext = filename.rsplit('.', 1)[1].lower() if '.' in filename else ''
    
    if file_type not in ALLOWED_FILE_EXTENSIONS:
        return False, f'Geçersiz dosya tipi: {file_type}'
    
    if ext not in ALLOWED_FILE_EXTENSIONS[file_type]:
        return False, f'İzin verilmeyen dosya uzantısı: {ext}'
    
    # Dosya boyutu kontrolü
    if file_size is not None:
        max_size = MAX_FILE_SIZES.get(file_type, 10 * 1024 * 1024)
        if file_size > max_size:
            return False, f'Dosya çok büyük (maksimum {max_size // (1024*1024)}MB)'
    
    return True, ''


# ==================== SQL INJECTION PREVENTION ====================

def is_safe_sql_input(value: str) -> bool:
    """
    SQL injection riski kontrolü
    """
    if not isinstance(value, str):
        return True
    
    # Tehlikeli SQL karakterleri
    dangerous_chars = ["'", '"', ';', '--', '/*', '*/', 'xp_', 'sp_', 'exec', 'union', 'select']
    
    value_lower = value.lower()
    for char in dangerous_chars:
        if char in value_lower:
            return False
    
    return True

