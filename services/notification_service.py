# -*- coding: utf-8 -*-
import logging
import re
import json
import urllib.request
from exponent_server_sdk import (
    PushClient,
    PushMessage,
    PushServerError,
    PushTicketError,
)
from backend.extensions import db
from backend.models.device import DeviceToken

logger = logging.getLogger(__name__)


def _normalize_expo_options(options):
    """Normalize option keys for direct Expo HTTP API payloads."""
    if not options:
        return {}

    key_map = {
        'channel_id': 'channelId',
        'category_id': 'categoryId',
        'mutable_content': 'mutableContent',
    }

    normalized = {}
    for key, value in options.items():
        normalized[key_map.get(key, key)] = value
    return normalized


def _send_via_expo_http(messages):
    """Send messages directly to Expo Push API (supports categoryId/channelId)."""
    req = urllib.request.Request(
        "https://exp.host/--/api/v2/push/send",
        data=json.dumps(messages).encode("utf-8"),
        headers={"Content-Type": "application/json", "Accept": "application/json"},
        method="POST"
    )
    with urllib.request.urlopen(req, timeout=10) as resp:
        raw = resp.read().decode("utf-8")
        try:
            parsed = json.loads(raw)
        except Exception:
            parsed = {"raw": raw}
    return parsed


def _has_expo_errors(response_payload):
    data = response_payload.get('data') if isinstance(response_payload, dict) else None
    if not isinstance(data, list):
        return False
    return any(isinstance(item, dict) and item.get('status') == 'error' for item in data)


def _safe_push_message(base_payload, option_payload):
    """Build PushMessage safely by dropping unsupported kwargs for this sdk version."""
    candidate = dict(option_payload)
    while True:
        try:
            return PushMessage(**base_payload, **candidate)
        except TypeError as exc:
            # Example: PushMessage.__new__() got an unexpected keyword argument 'channelId'
            msg = str(exc)
            match = re.search(r"unexpected keyword argument '([^']+)'", msg)
            if not match:
                raise

            bad_key = match.group(1)
            if bad_key in candidate:
                logger.warning(f"[PUSH] Unsupported PushMessage option removed: {bad_key}")
                candidate.pop(bad_key, None)
                continue
            raise

def send_push_notification(user_id, title, body, data=None, options=None):
    """
    Belirli bir kullanıcıya ait tüm aktif cihazlara push bildirimi gönderir.
    
    Args:
        user_id (int): Hedef kullanıcı ID
        title (str): Bildirim başlığı
        body (str): Bildirim içeriği
        data (dict, optional): Ekstra veri (yönlendirme vb. için)
        options (dict, optional): Expo push message top-level alanları (categoryId, channelId, priority vb.)
    
    Returns:
        dict: Başarı durumu ve gönderilen cihaz sayısı
    """
    try:
        from backend.models.user import User
        
        # Kullanıcının aktif cihazlarını bul
        device_tokens = DeviceToken.query.filter_by(user_id=user_id, is_active=True).all()
        token_set = {t.token for t in device_tokens if t.token.startswith('ExponentPushToken')}
        
        # Fallback: Kullanıcının ana push_token'ı varsa ve listede yoksa ekle
        user = User.query.get(user_id)
        if user and user.push_token and user.push_token.startswith('ExponentPushToken'):
            token_set.add(user.push_token)
            
        if not token_set:
            logger.info(f"[PUSH] No valid active Expo tokens found for user {user_id}")
            return {'success': False, 'message': 'No active tokens found'}

        recipients = list(token_set)

        messages = []
        message_options = _normalize_expo_options(options)
        for token in recipients:
            base_payload = {
                'to': token,
                'title': title,
                'body': body,
                'data': data,
                'sound': 'default',
                'badge': 1,
            }
            # categoryId/channelId gibi alanlar için doğrudan Expo HTTP payload'u oluştur.
            if message_options:
                msg = dict(base_payload)
                msg.update(message_options)
                messages.append(msg)
            else:
                messages.append(_safe_push_message(base_payload, message_options))

        client = PushClient()
        try:
            # Bildirimleri gönder
            if message_options:
                response_payload = _send_via_expo_http(messages)
                logger.info(f"[PUSH] Expo HTTP response: {response_payload}")

                # Bazı Expo sürümlerinde categoryId/categoryIdentifier alanlarından biri beklenebilir.
                if _has_expo_errors(response_payload) and message_options.get('categoryId') and not message_options.get('categoryIdentifier'):
                    retry_messages = []
                    for msg in messages:
                        retry_msg = dict(msg)
                        retry_msg['categoryIdentifier'] = retry_msg.pop('categoryId')
                        retry_messages.append(retry_msg)
                    retry_payload = _send_via_expo_http(retry_messages)
                    logger.info(f"[PUSH] Expo HTTP retry response: {retry_payload}")
                    response_payload = retry_payload

                elif _has_expo_errors(response_payload) and message_options.get('categoryIdentifier') and not message_options.get('categoryId'):
                    retry_messages = []
                    for msg in messages:
                        retry_msg = dict(msg)
                        retry_msg['categoryId'] = retry_msg.pop('categoryIdentifier')
                        retry_messages.append(retry_msg)
                    retry_payload = _send_via_expo_http(retry_messages)
                    logger.info(f"[PUSH] Expo HTTP retry response: {retry_payload}")
                    response_payload = retry_payload

                return {
                    'success': not _has_expo_errors(response_payload),
                    'sent_count': len(messages),
                    'message': f'{len(messages)} cihaza bildirim gönderildi',
                    'raw': response_payload,
                }

            responses = client.publish_multiple(messages)
            
            # Sonuçları incele
            for response in responses:
                try:
                    response.validate_response()
                except PushTicketError as exc:
                    # Token geçersizleşmiş olabilir
                    err_msg = getattr(exc, 'push_response_original_json', str(exc))
                    logger.warning(f"[PUSH] Ticket error: {err_msg}")
                
            logger.info(f"[PUSH] Successfully sent notifications to {len(messages)} devices for user {user_id}")
            return {
                'success': True, 
                'sent_count': len(messages),
                'message': f'{len(messages)} cihaza bildirim gönderildi'
            }

        except PushServerError as exc:
            logger.error(f"[PUSH] Push server error: {exc.errors}")
            return {'success': False, 'error': 'Push server error'}

    except Exception as e:
        logger.error(f"[PUSH] Unexpected error: {e}")
        return {'success': False, 'error': str(e)}
