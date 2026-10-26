# -*- coding: utf-8 -*-
"""
App Token Validator - Mobil uygulama için güçlü token doğrulama
Device ID + Secret Key kombinasyonu ile token validate eder
"""

import hashlib
import hmac
import logging
from datetime import datetime, timedelta

import os

logger = logging.getLogger(__name__)

# Backend secret key (frontend ile aynı olmalı)
# Güvenlik için artık .env dosyasından okunuyor
APP_SECRET_KEY = os.getenv('APP_SECRET_KEY', '1e6a8d0e7f4b2c8a3d5f9e1b2c4a6d8f0e2b4c6d8a0f2e4b6d8a0c2e').strip()
APP_VERSION = os.getenv('APP_VERSION', '1.1.0')
TOKEN_MAX_AGE_DAYS = 30  # Token maksimum 30 gün geçerli


def generate_hmac_sha256(message: str) -> str:
    """
    HMAC-SHA256 ile mesajı imzala
    """
    import hmac
    import hashlib
    
    return hmac.new(
        APP_SECRET_KEY.encode('utf-8'),
        message.encode('utf-8'),
        hashlib.sha256
    ).hexdigest()


def generate_expected_signature(device_id: str, timestamp: str) -> str:
    """Beklenen signature'ı oluştur (HMAC-SHA256)"""
    signature_input = f"{device_id}:{timestamp}:{APP_VERSION}"
    signature = generate_hmac_sha256(signature_input)
    return signature


def validate_app_token(token: str) -> dict:
    """
    App token'ı validate et
    
    Token formatı: deviceId:timestamp:signature
    
    Returns:
        dict: {
            'valid': bool,
            'device_id': str | None,
            'timestamp': int | None,
            'error': str | None
        }
    """
    if not token:
        return {
            'valid': False,
            'device_id': None,
            'timestamp': None,
            'error': 'Token boş'
        }
    
    try:
        # Token'ı parse et
        parts = token.split(':')
        if len(parts) != 3:
            return {
                'valid': False,
                'device_id': None,
                'timestamp': None,
                'error': 'Token formatı geçersiz'
            }
        
        device_id, timestamp_str, signature = parts
        
        # Timestamp'i integer'a çevir
        try:
            timestamp = int(timestamp_str)
        except ValueError:
            return {
                'valid': False,
                'device_id': None,
                'timestamp': None,
                'error': 'Timestamp geçersiz'
            }
        
        # Timestamp kontrolü (30 günden eski token'lar geçersiz)
        token_age = datetime.now().timestamp() * 1000 - timestamp
        max_age_ms = TOKEN_MAX_AGE_DAYS * 24 * 60 * 60 * 1000
        
        if token_age > max_age_ms:
            return {
                'valid': False,
                'device_id': device_id,
                'timestamp': timestamp,
                'error': f'Token süresi dolmuş ({int(token_age / (24 * 60 * 60 * 1000))} gün)'
            }
        
        # Signature'ı validate et
        expected_signature = generate_expected_signature(device_id, timestamp_str)
        
        # Hata durumunda detaylı debug logu (Hassas anahtarın sadece ilk ve son 3 karakteri loglanır)
        if not hmac.compare_digest(signature, expected_signature):
            input_str = f"{device_id}:{timestamp_str}:{APP_VERSION}"
            secret_preview = f"{APP_SECRET_KEY[:4]}...{APP_SECRET_KEY[-4:]}"
            
            logger.warning("🚫 [AppToken] SIGNATURE MISMATCH DETECTED")
            logger.warning(f"   -> Input String: '{input_str}'")
            logger.warning(f"   -> Secret Key Preview: {secret_preview} (Len: {len(APP_SECRET_KEY)})")
            logger.warning(f"   -> Expected (Backend): {expected_signature}")
            logger.warning(f"   -> Received (Mobile):  {signature}")
            logger.warning(f"   -> Device ID Head: {device_id[:10]}...")
            return {
                'valid': False,
                'device_id': device_id,
                'timestamp': timestamp,
                'error': 'Signature geçersiz'
            }
        
        # Token geçerli
        return {
            'valid': True,
            'device_id': device_id,
            'timestamp': timestamp,
            'error': None
        }
        
    except Exception as e:
        logger.error(f"❌ [AppToken] Validation hatası: {e}")
        return {
            'valid': False,
            'device_id': None,
            'timestamp': None,
            'error': f'Validation hatası: {str(e)}'
        }


def extract_device_id(token: str) -> str | None:
    """Token'dan device ID'yi çıkar (loglama için)"""
    try:
        parts = token.split(':')
        if len(parts) >= 1:
            return parts[0]
    except:
        pass
    return None

