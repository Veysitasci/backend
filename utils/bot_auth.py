# -*- coding: utf-8 -*-
"""
Telegram Bot Authentication Utilities
Sadece Telegram Botu veya dahili yetkili sistemlerin çağırabileceği korumalı decorator.
Kullanıcı JWT, normal kullanıcı API key'i veya App token bu decorator'ı geçemez.
"""

import os
import hmac
from functools import wraps
from flask import request, jsonify, g

try:
    from backend.utils.logger import logger
except ImportError:
    try:
        from utils.logger import logger
    except ImportError:
        import logging
        logger = logging.getLogger(__name__)


def telegram_bot_only(f):
    """
    Sadece botun bildiği TELEGRAM_BOT_INTERNAL_SECRET veya MASTER_API_TOKEN ile
    gelen istekleri kabul eder. Normal kullanıcıların veya yetkisiz istemcilerin
    IDOR ve yetki aşımıyla profil ve ayarları manipüle etmesini engeller.
    """
    @wraps(f)
    def decorated_function(*args, **kwargs):
        # 0. Preflight OPTIONS isteği
        if request.method == 'OPTIONS':
            return f(*args, **kwargs)

        bot_secret = os.getenv('TELEGRAM_BOT_INTERNAL_SECRET')
        master_token = os.getenv('MASTER_API_TOKEN')
        bot_token = os.getenv('TELEGRAM_BOT_TOKEN')

        # İstemciden gelen token başlıkları
        incoming_secret = (
            request.headers.get('X-Bot-Secret') or
            request.headers.get('X-Telegram-Bot-Token') or
            request.headers.get('X-Fikir-Token') or
            ''
        ).strip()

        # Authorization Bearer kontrolü
        auth_header = request.headers.get('Authorization', '').strip()
        if not incoming_secret and auth_header.startswith('Bearer '):
            incoming_secret = auth_header.replace('Bearer ', '').strip()

        if not incoming_secret:
            logger.warning(f"[BOT AUTH] Missing bot token attempt from IP: {request.remote_addr} to {request.path}")
            return jsonify({
                'success': False,
                'message': 'Yetkisiz erişim: Bot kimlik bilgisi eksik.'
            }), 401

        is_valid = False

        # 1. Özel TELEGRAM_BOT_INTERNAL_SECRET ile kontrol
        if bot_secret and hmac.compare_digest(incoming_secret, bot_secret):
            is_valid = True

        # 2. TELEGRAM_BOT_TOKEN ile kontrol
        elif bot_token and hmac.compare_digest(incoming_secret, bot_token):
            is_valid = True

        # 3. Ortak MASTER_API_TOKEN ile kontrol
        elif master_token and hmac.compare_digest(incoming_secret, master_token):
            is_valid = True

        if not is_valid:
            logger.warning(f"[BOT AUTH] Invalid bot token attempt from IP: {request.remote_addr} to {request.path}")
            return jsonify({
                'success': False,
                'message': 'Yetkisiz erişim: Geçersiz bot kimlik bilgisi.'
            }), 403

        # Bot yetkilendirmesi başarılı, dummy system bot kullanıcısını set et
        g.is_bot_request = True
        return f(*args, **kwargs)

    return decorated_function
