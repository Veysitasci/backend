# -*- coding: utf-8 -*-
"""
Telegram Service
Merkezi Telegram mesaj gönderimi, hata yönetimi ve bildirim servisi.
"""

import os
import json
import re
import urllib.request
import urllib.error
from datetime import datetime

try:
    from backend.utils.logger import logger
except ImportError:
    try:
        from utils.logger import logger
    except ImportError:
        import logging
        logger = logging.getLogger(__name__)


def escape_markdown(text: str) -> str:
    """Markdown formatı için özel karakterleri escape eder"""
    if not text:
        return ""
    # Telegram Markdown (v1) için _, *, `, [ karakterlerini escape et
    escape_chars = r'_*`['
    return re.sub(r'([%s])' % re.escape(escape_chars), r'\\\1', str(text))


def send_telegram_message(chat_id, text, reply_markup=None, parse_mode="Markdown", timeout=10):
    """
    Belirtilen chat_id'ye Telegram API üzerinden güvenli mesaj gönderir.
    Dönen değer: (success: bool, response_dict_or_error: dict/str)
    """
    bot_token = os.getenv('TELEGRAM_BOT_TOKEN')
    if not bot_token:
        logger.error("[TELEGRAM SERVICE] TELEGRAM_BOT_TOKEN ortam değişkeni tanımlı değil!")
        return False, "TELEGRAM_BOT_TOKEN eksik"

    url = f"https://api.telegram.org/bot{bot_token}/sendMessage"
    payload = {
        "chat_id": str(chat_id).strip(),
        "text": text,
        "disable_web_page_preview": True
    }
    if parse_mode:
        payload["parse_mode"] = parse_mode
    if reply_markup:
        payload["reply_markup"] = reply_markup

    headers = {
        "Content-Type": "application/json",
        "User-Agent": "FIKIR-Backend/2.0"
    }

    body = json.dumps(payload).encode('utf-8')
    req = urllib.request.Request(url, data=body, headers=headers, method="POST")

    try:
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            data = json.loads(resp.read().decode('utf-8'))
            return True, data
    except urllib.error.HTTPError as e:
        raw_err = e.read().decode('utf-8', errors='ignore')
        logger.warning(f"[TELEGRAM SERVICE] HTTPError {e.code} for chat_id={chat_id}: {raw_err}")
        try:
            err_json = json.loads(raw_err)
            description = err_json.get("description", raw_err)
            # Kullanıcı botu engellediyse (bot was blocked by the user)
            if e.code == 403:
                logger.info(f"[TELEGRAM SERVICE] Kullanıcı botu engellemiş: {chat_id}")
            return False, description
        except Exception:
            return False, raw_err
    except Exception as e:
        logger.error(f"[TELEGRAM SERVICE] Mesaj gönderme hatası (chat_id={chat_id}): {e}")
        return False, str(e)


def send_telegram_notification(user, text, reply_markup=None):
    """
    Kullanıcının Telegram bildirim ayarı açıksa ve telegram_id'si varsa bildirim gönderir.
    """
    if not user or not getattr(user, 'telegram_id', None):
        return False, "Kullanıcının telegram_id'si yok"

    perms = getattr(user, 'api_permissions', None) or {}
    # Bildirim izni kapalıysa gönderme
    if not perms.get('telegram_notifications', True):
        logger.debug(f"[TELEGRAM SERVICE] Kullanıcı {user.username} telegram bildirimlerini kapatmış.")
        return False, "Bildirimler kapalı"

    success, result = send_telegram_message(user.telegram_id, text, reply_markup=reply_markup)
    return success, result


def send_telegram_chat_action(chat_id, action="upload_document", timeout=5):
    """
    Kullanıcıya sohbet durumu bildirimi gönderir ('typing', 'upload_document', 'record_voice' vb.)
    """
    bot_token = os.getenv('TELEGRAM_BOT_TOKEN')
    if not bot_token:
        return False, "TELEGRAM_BOT_TOKEN eksik"

    url = f"https://api.telegram.org/bot{bot_token}/sendChatAction"
    payload = {"chat_id": str(chat_id).strip(), "action": action}
    headers = {"Content-Type": "application/json", "User-Agent": "FIKIR-Telegram-Backend/2.0"}
    try:
        req = urllib.request.Request(url, data=json.dumps(payload).encode('utf-8'), headers=headers, method="POST")
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            return True, json.loads(resp.read().decode('utf-8'))
    except Exception as e:
        return False, str(e)


def send_telegram_audio(chat_id, audio_url_or_id, title=None, performer="Mishary Rashid Alafasy", caption=None, reply_markup=None, timeout=20):
    """
    Kullanıcıya doğrudan Telegram üzerinden oynatılabilir ses dosyası veya file_id gönderir.
    """
    bot_token = os.getenv('TELEGRAM_BOT_TOKEN')
    if not bot_token:
        return False, "TELEGRAM_BOT_TOKEN eksik"

    url = f"https://api.telegram.org/bot{bot_token}/sendAudio"
    payload = {
        "chat_id": str(chat_id).strip(),
        "audio": audio_url_or_id
    }
    if title:
        payload["title"] = title
    if performer:
        payload["performer"] = performer
    if caption:
        payload["caption"] = caption
    if reply_markup:
        payload["reply_markup"] = reply_markup

    headers = {"Content-Type": "application/json", "User-Agent": "FIKIR-Telegram-Backend/2.0"}
    try:
        req = urllib.request.Request(url, data=json.dumps(payload).encode('utf-8'), headers=headers, method="POST")
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            return True, json.loads(resp.read().decode('utf-8'))
    except Exception as e:
        logger.error(f"[TELEGRAM SERVICE] Audio gönderme hatası (chat_id={chat_id}): {e}")
        return False, str(e)
