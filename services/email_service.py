# -*- coding: utf-8 -*-

"""email_service.py - Enhanced with logging and all features"""

import base64
import logging
import os
import re
import smtplib
import json
import requests
from datetime import datetime, timedelta, timezone
from email.mime.multipart import MIMEMultipart
from email.mime.text import MIMEText
from email.mime.image import MIMEImage
from email.utils import formataddr, formatdate, make_msgid
import uuid
from functools import wraps
from html import unescape
from pathlib import Path
import jwt
from backend.utils.helpers import format_turkish_date
from backend.models.event import ActivityParticipant
from flask import jsonify, request


SECRET_KEY = os.environ.get("SECRET_KEY", "dev-secret-key")

logger = logging.getLogger(__name__)

# Logs klasörünü oluştur (backend/logs)
BACKEND_DIR = Path(__file__).resolve().parent.parent
LOG_DIR = BACKEND_DIR / "logs"
LOG_DIR.mkdir(exist_ok=True)
MAIL_LOG_FILE = LOG_DIR / "mail.log"

def log_mail(level: str, message: str, data: dict = None):
    """Mail işlemleri için detaylı log"""
    if data is None:
        data = {}
    
    timestamp = datetime.now(timezone.utc).isoformat()
    log_entry = {
        "timestamp": timestamp,
        "level": level,
        "message": message,
        **data
    }
    
    # Console'a yazdır
    icons = {
        'INFO': 'ℹ️',
        'ERROR': '❌',
        'SUCCESS': '✅',
        'WARNING': '⚠️'
    }
    icon = icons.get(level, '📌')
    email_info = f"({data.get('email', '')})" if data.get('email') else ''
    error_info = f" - ERROR: {data.get('error', '')}" if data.get('error') else ''
    logger.info(f"{icon} [MAIL] {message} {email_info}{error_info}")
    
    # Dosyaya yazdır
    try:
        log_line = json.dumps(log_entry, ensure_ascii=False) + '\n'
        with open(MAIL_LOG_FILE, 'a', encoding='utf-8') as f:
            f.write(log_line)
    except Exception as err:
        logger.error(f'❌ [MAIL] Log dosyasına yazılamadı: {err}')

def _html_to_plain_text(html: str) -> str:
    """HTML içeriği düz metne çevir (spam filtreleri için plain-text alternatif)"""
    text = html
    text = re.sub(r'<br\s*/?>', '\n', text, flags=re.IGNORECASE)
    text = re.sub(r'</(?:p|div|tr|li|h[1-6])>', '\n', text, flags=re.IGNORECASE)
    text = re.sub(r'</td>\s*<td[^>]*>', '\t', text, flags=re.IGNORECASE)
    text = re.sub(r'<a[^>]+href=["\']([^"\']+)["\'][^>]*>(.*?)</a>', r'\2 (\1)', text, flags=re.IGNORECASE)
    text = re.sub(r'<[^>]+>', '', text)
    text = unescape(text)
    text = re.sub(r'\n{3,}', '\n\n', text)
    text = '\n'.join(line.strip() for line in text.split('\n'))
    return text.strip()


def _send_email_via_gas(
    to_email: str,
    subject: str,
    html_content: str,
    plain_text: str,
    sender_name: str,
    reply_to: str = None,
    inline_images: dict = None,
) -> bool:
    """
    Send email over HTTPS (port 443) via a Google Apps Script Web App bridge.
    Works on Render Free tier where outbound SMTP ports (25/465/587) are blocked
    and requires no custom domain (100% Gmail SPF/DKIM aligned).
    """
    webhook_url = (os.environ.get("GAS_MAIL_WEBHOOK_URL") or "").strip().strip('"').strip("'")
    secret = (os.environ.get("GAS_MAIL_SECRET") or "").strip().strip('"').strip("'")

    if not webhook_url:
        return False

    payload = {
        "secret": secret,
        "to": to_email,
        "subject": subject,
        "html": html_content,
        "text": plain_text or " ",
        "senderName": sender_name,
    }
    if reply_to:
        payload["replyTo"] = reply_to

    if inline_images:
        encoded_images = {}
        for cid, (image_data, mime_type) in inline_images.items():
            try:
                encoded_images[cid] = {
                    "data": base64.b64encode(image_data).decode("ascii"),
                    "mimeType": mime_type or "image/jpeg",
                }
            except Exception as enc_err:
                logger.warning(f"[MAIL][GAS] Inline image encode failed ({cid}): {enc_err}")
        if encoded_images:
            payload["inlineImages"] = encoded_images

    try:
        resp = requests.post(
            webhook_url,
            json=payload,
            timeout=25,
            allow_redirects=True,
        )
        if resp.status_code != 200:
            log_mail('ERROR', 'GAS mail webhook HTTP hatası', {
                "email": to_email,
                "status_code": resp.status_code,
                "error": (resp.text or "")[:300],
            })
            return False

        try:
            data = resp.json()
        except ValueError:
            log_mail('ERROR', 'GAS mail webhook JSON dönmedi (Web App erişimi "Anyone" olmalı)', {
                "email": to_email,
                "error": (resp.text or "")[:300],
            })
            return False

        if data.get("ok") is True:
            log_mail('SUCCESS', 'Email Google Apps Script üzerinden gönderildi', {
                "email": to_email,
                "remaining_quota": data.get("remainingQuota"),
            })
            return True

        log_mail('ERROR', 'GAS mail gönderim reddedildi', {
            "email": to_email,
            "error": data.get("error", "unknown_error"),
        })
        return False
    except Exception as e:
        log_mail('ERROR', 'GAS mail bağlantı hatası', {
            "email": to_email,
            "error": str(e),
        })
        return False


def send_email_via_smtp(to_email: str, subject: str, html_content: str, user_id: int = None, inline_images: dict = None) -> bool:
    """
    E-posta gönder:
    - `GAS_MAIL_WEBHOOK_URL` tanımlıysa HTTPS (443) üzerinden Google Apps Script köprüsünü kullanır (Render Free / $0 / domainsiz uyumlu).
    - Değilse standart SMTP ile gönderir.

    Anti-spam önlemleri:
    - multipart/alternative: hem text/plain hem text/html (RFC 2046)
    - List-Unsubscribe + List-Unsubscribe-Post (RFC 8058, Gmail/Yahoo zorunluluğu)
    - Tutarlı From/Reply-To/Return-Path kimliği
    - MIME-Version, Content-Language, Message-ID, Date headerları

    Args:
        inline_images: Dict of {cid: (image_data_bytes, mime_type)} for inline images
                       Use cid: in HTML like <img src="cid:avatar">
    """
    start_time = datetime.now()

    from dotenv import load_dotenv
    env_path = BACKEND_DIR / '.env'
    if not env_path.exists():
        env_path = Path(__file__).resolve().parent.parent.parent / '.env'
    if env_path.exists():
        load_dotenv(dotenv_path=env_path, override=False)

    log_mail('INFO', 'Mail gönderim başlatıldı', {
        "email": to_email,
        "subject": subject,
        "inline_images": len(inline_images) if inline_images else 0
    })

    # ── Render Free / $0 HTTPS Mail Bridge (Google Apps Script) ──
    if (os.environ.get("GAS_MAIL_WEBHOOK_URL") or "").strip():
        sender_name = (os.environ.get("MAIL_SENDER_NAME") or "FİKİR Öğrenci Topluluğu").strip()
        reply_to = (os.environ.get("MAIL_REPLY_TO") or "").strip() or None
        plain_text = _html_to_plain_text(html_content)
        return _send_email_via_gas(
            to_email=to_email,
            subject=subject,
            html_content=html_content,
            plain_text=plain_text,
            sender_name=sender_name,
            reply_to=reply_to,
            inline_images=inline_images,
        )

    try:
        mail_server = os.environ.get("MAIL_SERVER", "smtp.gmail.com").strip()
        mail_port = int(str(os.environ.get("MAIL_PORT", 587)).strip())
        mail_username = os.environ.get("MAIL_USERNAME")
        mail_password = os.environ.get("MAIL_PASSWORD")
        if mail_username:
            mail_username = mail_username.strip().strip('"').strip("'")
        if mail_password:
            mail_password = mail_password.strip().strip('"').strip("'")
        mail_sender = os.environ.get("MAIL_DEFAULT_SENDER", mail_username)
        if mail_sender:
            mail_sender = mail_sender.strip().strip('"').strip("'")
        mail_domain = os.environ.get("MAIL_DOMAIN", "fikirogrencitoplulugu.org.tr").strip()
        sender_name = "FİKİR Öğrenci Topluluğu"

        log_mail('INFO', 'SMTP Ayarları', {
            'MAIL_SERVER': mail_server,
            'MAIL_PORT': mail_port,
            'MAIL_USERNAME': mail_username,
            'MAIL_PASSWORD_SET': bool(mail_password),
            'MAIL_DEFAULT_SENDER': mail_sender
        })

        if not mail_username or not mail_password:
            log_mail('ERROR', 'SMTP credentials eksik', {
                "email": to_email,
                "hasUsername": bool(mail_username),
                "hasPassword": bool(mail_password)
            })
            return False

        # ── RFC 2387: multipart/related (HTML + inline images) ──
        msg_root = MIMEMultipart('related')

        # ── Temel headerlar ──
        msg_root['From'] = formataddr((sender_name, mail_sender))
        msg_root['To'] = to_email
        msg_root['Subject'] = subject
        msg_root['Date'] = formatdate(localtime=True)
        msg_root['Message-ID'] = make_msgid(domain=mail_domain)
        msg_root['MIME-Version'] = '1.0'

        # ── Reply-To ──
        reply_to = os.environ.get("MAIL_REPLY_TO", mail_sender)
        msg_root['Reply-To'] = formataddr((sender_name, reply_to))

        # ── Return-Path: bounce adresi (SPF uyumu) ──
        msg_root['Return-Path'] = mail_sender

        # ── List-Unsubscribe (RFC 8058) ──
        if user_id:
            unsub_token = generate_unsubscribe_token(user_id)
            unsub_url = f"https://{mail_domain}/api/unsubscribe?token={unsub_token}"
            msg_root['List-Unsubscribe'] = f'<{unsub_url}>'
            msg_root['List-Unsubscribe-Post'] = 'List-Unsubscribe=One-Click'

        # ── Ek headerlar ──
        msg_root['X-Mailer'] = 'FIKIR-Mail/2.0'
        msg_root['Content-Language'] = 'tr'
        msg_root['X-Auto-Response-Suppress'] = 'OOF, AutoReply'

        # ── RFC 2046: multipart/alternative (plain + html) ──
        msg_alt = MIMEMultipart('alternative')
        msg_root.attach(msg_alt)

        # ── 1) Plain text part ──
        plain_text = _html_to_plain_text(html_content)
        msg_alt.attach(MIMEText(plain_text, 'plain', 'utf-8'))

        # ── 2) HTML part ──
        msg_alt.attach(MIMEText(html_content, 'html', 'utf-8'))

        # ── 3) Inline images (CID embedding) ──
        logger.info(f"[MAIL DEBUG] inline_images received: {inline_images is not None}, count: {len(inline_images) if inline_images else 0}")
        if inline_images:
            for cid, (image_data, mime_type) in inline_images.items():
                logger.info(f"[MAIL DEBUG] Attaching image: cid={cid}, mime_type={mime_type}, size={len(image_data)} bytes")
                img = MIMEImage(image_data, _subtype=mime_type.split('/')[-1])
                img.add_header('Content-ID', f'<{cid}>')
                img.add_header('Content-Disposition', 'inline', filename=f'{cid}.jpg')
                msg_root.attach(img)
                log_mail('INFO', f'Inline image attached', {"cid": cid, "size": len(image_data)})

        log_mail('INFO', 'SMTP bağlantısı kuruluyor', {
            "email": to_email,
            "server": mail_server,
            "port": mail_port
        })

        if mail_port == 465:
            with smtplib.SMTP_SSL(mail_server, mail_port, timeout=30) as server:
                server.set_debuglevel(0)
                server.login(mail_username, mail_password)
                server.send_message(msg_root)
        else:
            with smtplib.SMTP(mail_server, mail_port, timeout=30) as server:
                server.set_debuglevel(0)
                server.ehlo()
                server.starttls()
                server.ehlo()
                server.login(mail_username, mail_password)
                server.send_message(msg_root)

        duration = (datetime.now() - start_time).total_seconds()
        log_mail('SUCCESS', 'Email başarıyla gönderildi', {
            "email": to_email,
            "duration_seconds": round(duration, 2)
        })
        return True

    except smtplib.SMTPAuthenticationError as e:
        log_mail('ERROR', 'SMTP authentication hatası', {
            "email": to_email,
            "error": str(e)
        })
        return False
    except smtplib.SMTPException as e:
        log_mail('ERROR', 'SMTP hatası', {
            "email": to_email,
            "error": str(e)
        })
        return False
    except Exception as e:
        import traceback
        log_mail('ERROR', 'Beklenmeyen hata', {
            "email": to_email,
            "error": str(e),
            "traceback": traceback.format_exc()
        })
        logger.error(f"[MAIL] Full traceback:\n{traceback.format_exc()}")
        return False


def send_notification_email(user_id: int, subject: str, content: str) -> dict:
    """Kullanıcıya bildirim emaili gönder (email notifications kontrolü ile)"""
    try:
        from ..models.user import User
        from ..extensions import db
        user = db.session.get(User, user_id)

        if not user:
            return {"success": False, "reason": "user_not_found"}

        if not user.email_notifications_enabled:
            log_mail('INFO', 'Email notifications disabled for user', {"email": user.email})
            return {"success": False, "reason": "notifications_disabled"}

        result = send_email_via_smtp(user.email, subject, content, user_id)
        return {"success": result}
    except Exception as e:
        logger.error(f"Send notification email error: {e}")
        return {"success": False, "reason": "error", "error": str(e)}


def generate_unsubscribe_token(user_id: int) -> str:
    """Kullanıcı için unsubscribe token'ı oluştur"""
    payload = {
        "sub": str(user_id),
        "type": "unsubscribe",
        "exp": datetime.now(timezone.utc) + timedelta(days=365)
    }
    return jwt.encode(payload, SECRET_KEY, algorithm="HS256")


def _get_public_base_url() -> str:
    return (
        os.environ.get("FRONTEND_URL")
        or os.environ.get("RENDER_EXTERNAL_URL")
        or "https://backend-ayqe.onrender.com"
    ).strip().rstrip("/")


def get_unsubscribe_footer_html(user_id: int = None) -> str:
    """Email için unsubscribe footer HTML'i oluştur"""
    if user_id:
        token = generate_unsubscribe_token(user_id)
        unsubscribe_url = f"{_get_public_base_url()}/api/unsubscribe?token={token}"
        return f"""
        <div style="border-top: 1px solid #dee2e6; padding-top: 20px; margin-top: 30px; text-align: center;">
            <p style="margin: 0 0 10px 0; font-size: 0.85rem; color: #6c757d;">
                Bu bildirimleri almak istemiyorsanız
                <a href="{unsubscribe_url}" style="color: #dc3545; text-decoration: underline;">buraya tıklayarak</a>
                email bildirimlerinden çıkabilirsiniz.
            </p>
        </div>
        """
    return ""


def send_welcome_email(user_email: str, user_name: str, user_id: int) -> bool:
    """Yeni üyeye hoş geldin emaili gönder"""
    try:
        unsubscribe_footer = get_unsubscribe_footer_html(user_id)
        
        subject = "🎉 FİKİR Öğrenci Topluluğu'na Hoş Geldiniz!"
        html_content = f"""
        <!DOCTYPE html>
        <html>
            <head>
                <meta charset="UTF-8">
                <meta name="viewport" content="width=device-width, initial-scale=1.0">
            </head>
            <body style="margin: 0; padding: 0; font-family: 'Segoe UI', Tahoma, Geneva, Verdana, sans-serif; background-color: #f5f7fa;">
                <div style="max-width: 650px; margin: 40px auto; background: white; border-radius: 16px; overflow: hidden; box-shadow: 0 4px 20px rgba(0,0,0,0.1);">
                    
                    <!-- Header -->
                    <div style="background: linear-gradient(135deg, #667eea 0%, #764ba2 100%); padding: 50px 30px; text-align: center;">
                        <h1 style="margin: 0; color: white; font-size: 2.5rem; text-shadow: 0 2px 10px rgba(0,0,0,0.2);">
                            🎓 Hoş Geldiniz!
                        </h1>
                        <p style="margin: 15px 0 0 0; color: rgba(255,255,255,0.95); font-size: 1.1rem; font-weight: 500;">
                            FİKİR Öğrenci Topluluğu ailesine katıldınız
                        </p>
                    </div>
                    
                    <!-- Content -->
                    <div style="padding: 40px 35px;">
                        <h2 style="margin: 0 0 20px 0; color: #2c3e50; font-size: 1.6rem;">
                            Merhaba {user_name}! 👋
                        </h2>
                        
                        <p style="margin: 0 0 20px 0; font-size: 1.05rem; color: #555; line-height: 1.8;">
                            FİKİR Öğrenci Topluluğu'na katıldığınız için çok mutluyuz! Siz de artık bilim, kültür ve sosyal sorumluluk projeleriyle dolu bu ailenin bir parçasısınız. 🌟
                        </p>
                        
                        <!-- Features -->
                        <div style="background: linear-gradient(135deg, rgba(102, 126, 234, 0.1), rgba(118, 75, 162, 0.1)); border-radius: 12px; padding: 25px; margin: 30px 0;">
                            <h3 style="margin: 0 0 20px 0; color: #667eea; font-size: 1.3rem;">
                                🚀 Neler Yapabilirsiniz?
                            </h3>
                            
                            <div style="margin-bottom: 15px;">
                                <div style="display: inline-block; width: 35px; height: 35px; background: #667eea; border-radius: 50%; text-align: center; line-height: 35px; margin-right: 12px; vertical-align: middle;">
                                    <span style="color: white; font-size: 1.2rem;">📅</span>
                                </div>
                                <span style="color: #2c3e50; font-size: 1rem; font-weight: 600;">Etkinliklere Katılın</span>
                                <p style="margin: 8px 0 0 47px; color: #666; font-size: 0.95rem; line-height: 1.6;">
                                    Seminerler, workshoplar, panel ve sosyal etkinliklerimize kayıt olun
                                </p>
                            </div>
                            
                            <div style="margin-bottom: 15px;">
                                <div style="display: inline-block; width: 35px; height: 35px; background: #667eea; border-radius: 50%; text-align: center; line-height: 35px; margin-right: 12px; vertical-align: middle;">
                                    <span style="color: white; font-size: 1.2rem;">🎯</span>
                                </div>
                                <span style="color: #2c3e50; font-size: 1rem; font-weight: 600;">Projelerde Yer Alın</span>
                                <p style="margin: 8px 0 0 47px; color: #666; font-size: 0.95rem; line-height: 1.6;">
                                    Toplum gönüllülüğü, bilim ve teknoloji projelerine katılın
                                </p>
                            </div>
                            
                            <div style="margin-bottom: 0;">
                                <div style="display: inline-block; width: 35px; height: 35px; background: #667eea; border-radius: 50%; text-align: center; line-height: 35px; margin-right: 12px; vertical-align: middle;">
                                    <span style="color: white; font-size: 1.2rem;">🤝</span>
                                </div>
                                <span style="color: #2c3e50; font-size: 1rem; font-weight: 600;">Yeni Arkadaşlar Edinin</span>
                                <p style="margin: 8px 0 0 47px; color: #666; font-size: 0.95rem; line-height: 1.6;">
                                    Aynı ilgi alanlarına sahip öğrencilerle tanışın
                                </p>
                            </div>
                        </div>
                        
                        <!-- CTA Button -->
                        <div style="text-align: center; margin: 35px 0;">
                            <a href="https://fikirogrencitoplulugu.org.tr" 
                               style="display: inline-block; background: linear-gradient(135deg, #667eea 0%, #764ba2 100%); color: white; text-decoration: none; padding: 16px 40px; border-radius: 30px; font-size: 1.1rem; font-weight: 600; box-shadow: 0 4px 15px rgba(102, 126, 234, 0.4); transition: all 0.3s;">
                                🌐 Platformu Keşfet
                            </a>
                        </div>
                        
                        <!-- Info Box -->
                        <div style="background: #f8f9fa; border-left: 4px solid #667eea; border-radius: 8px; padding: 20px; margin: 30px 0;">
                            <h4 style="margin: 0 0 12px 0; color: #667eea; font-size: 1.1rem;">
                                💡 İpucu
                            </h4>
                            <p style="margin: 0; color: #555; font-size: 0.95rem; line-height: 1.7;">
                                Profilinizi tamamlayarak ve ilgi alanlarınızı belirterek size en uygun etkinlik ve projelerden haberdar olabilirsiniz!
                            </p>
                        </div>
                        
                        <!-- Contact -->
                        <div style="margin-top: 35px; padding-top: 25px; border-top: 2px solid #e9ecef;">
                            <p style="margin: 0 0 10px 0; font-size: 0.95rem; color: #666; line-height: 1.7;">
                                Herhangi bir sorunuz veya öneriniz mi var? Bizimle iletişime geçmekten çekinmeyin!
                            </p>
                            <p style="margin: 0; font-size: 0.9rem; color: #888;">
                                📧 <a href="mailto:info@fikirogrencitoplulugu.org.tr" style="color: #667eea; text-decoration: none;">info@fikirogrencitoplulugu.org.tr</a>
                            </p>
                        </div>
                    </div>
                    
                    <!-- Footer -->
                    <div style="background: linear-gradient(to right, #2c3e50, #34495e); padding: 25px 30px; text-align: center;">
                        <p style="margin: 0 0 8px 0; font-size: 0.95rem; color: #ecf0f1; font-weight: 500;">
                            © 2024-2025 FİKİR Öğrenci Topluluğu
                        </p>
                        <p style="margin: 0; font-size: 0.85rem; color: #95a5a6;">
                            Fırat İlim İrfan ve Kültür Derneği
                        </p>
                    </div>
                    
                    {unsubscribe_footer}
                    
                </div>
            </body>
        </html>
        """
        
        return send_email_via_smtp(user_email, subject, html_content)
    except Exception as e:
        logger.error(f"❌ Welcome email gönderme hatası: {e}")
        return False

def send_activity_approved_email(participant_email: str, participant_name: str, activity_title: str, activity_date: str, activity_location: str, user_id: int) -> bool:
    """Etkinlik onay emaili gönder"""
    try:
        unsubscribe_footer = get_unsubscribe_footer_html(user_id)
        
        subject = f"✅ Etkinlik Kaydınız Onaylandı - {activity_title}"
        html_content = f"""
        <!DOCTYPE html>
        <html>
            <head>
                <meta charset="UTF-8">
                <meta name="viewport" content="width=device-width, initial-scale=1.0">
            </head>
            <body style="margin: 0; padding: 0; font-family: 'Segoe UI', Tahoma, Geneva, Verdana, sans-serif; background-color: #f5f7fa;">
                <div style="max-width: 650px; margin: 40px auto; background: white; border-radius: 16px; overflow: hidden; box-shadow: 0 4px 20px rgba(0,0,0,0.1);">
                    
                    <!-- Success Header -->
                    <div style="background: linear-gradient(135deg, #00b894 0%, #00cec9 100%); padding: 45px 30px; text-align: center;">
                        <div style="font-size: 4rem; margin-bottom: 15px;">✅</div>
                        <h1 style="margin: 0; color: white; font-size: 2rem; text-shadow: 0 2px 10px rgba(0,0,0,0.2);">
                            Kaydınız Onaylandı!
                        </h1>
                    </div>
                    
                    <!-- Content -->
                    <div style="padding: 40px 35px;">
                        <h2 style="margin: 0 0 15px 0; color: #2c3e50; font-size: 1.5rem;">
                            Merhaba {participant_name}! 👋
                        </h2>
                        
                        <p style="margin: 0 0 25px 0; font-size: 1.05rem; color: #555; line-height: 1.8;">
                            <strong style="color: #00b894;">{activity_title}</strong> etkinliğine katılım başvurunuz onaylandı! Sizi aramızda görmekten mutluluk duyacağız. 🎉
                        </p>
                        
                        <!-- Event Details Card -->
                        <div style="background: linear-gradient(135deg, rgba(0, 184, 148, 0.1), rgba(0, 206, 201, 0.1)); border-radius: 12px; padding: 25px; margin: 30px 0; border-left: 4px solid #00b894;">
                            <h3 style="margin: 0 0 20px 0; color: #00b894; font-size: 1.3rem;">
                                📋 Etkinlik Detayları
                            </h3>
                            
                            <div style="margin-bottom: 15px;">
                                <span style="color: #7f8c8d; font-size: 0.9rem; font-weight: 600; text-transform: uppercase; letter-spacing: 0.5px;">ETKİNLİK</span>
                                <p style="margin: 5px 0 0 0; color: #2c3e50; font-size: 1.1rem; font-weight: 600;">
                                    {activity_title}
                                </p>
                            </div>
                            
                            <div style="margin-bottom: 15px;">
                                <span style="color: #7f8c8d; font-size: 0.9rem; font-weight: 600; text-transform: uppercase; letter-spacing: 0.5px;">📅 TARİH & SAAT</span>
                                <p style="margin: 5px 0 0 0; color: #2c3e50; font-size: 1.1rem; font-weight: 600;">
                                    {activity_date}
                                </p>
                            </div>
                            
                            <div style="margin-bottom: 0;">
                                <span style="color: #7f8c8d; font-size: 0.9rem; font-weight: 600; text-transform: uppercase; letter-spacing: 0.5px;">📍 KONUM</span>
                                <p style="margin: 5px 0 0 0; color: #2c3e50; font-size: 1.1rem; font-weight: 600;">
                                    {activity_location}
                                </p>
                            </div>
                        </div>
                        
                        <!-- Important Notes -->
                        <div style="background: #fff3cd; border: 2px solid #ffc107; border-radius: 12px; padding: 20px; margin: 25px 0;">
                            <h4 style="margin: 0 0 12px 0; color: #856404; font-size: 1.1rem;">
                                ⚠️ Önemli Notlar
                            </h4>
                            <ul style="margin: 0; padding-left: 20px; color: #856404;">
                                <li style="margin-bottom: 8px; line-height: 1.6;">Lütfen etkinliğe zamanında gelmeyi unutmayın</li>
                                <li style="margin-bottom: 8px; line-height: 1.6;">Gerekli malzemelerinizi önceden hazırlayın</li>
                                <li style="margin-bottom: 0; line-height: 1.6;">Katılamayacaksanız mutlaka bildirin</li>
                            </ul>
                        </div>
                        
                        <!-- CTA -->
                        <div style="text-align: center; margin: 35px 0;">
                            <a href="https://fikirogrencitoplulugu.org.tr/activities" 
                               style="display: inline-block; background: linear-gradient(135deg, #00b894 0%, #00cec9 100%); color: white; text-decoration: none; padding: 16px 40px; border-radius: 30px; font-size: 1.1rem; font-weight: 600; box-shadow: 0 4px 15px rgba(0, 184, 148, 0.4);">
                                📅 Etkinliklerimi Görüntüle
                            </a>
                        </div>
                        
                        <!-- Motivation -->
                        <div style="text-align: center; margin: 30px 0; padding: 20px; background: linear-gradient(135deg, rgba(0, 184, 148, 0.1), rgba(0, 206, 201, 0.1)); border-radius: 12px;">
                            <p style="margin: 0; font-size: 1.1rem; color: #00b894; font-weight: 600;">
                                🌟 Sizi etkinlikte görmek için sabırsızlanıyoruz! 🌟
                            </p>
                        </div>
                    </div>
                    
                    <!-- Footer -->
                    <div style="background: linear-gradient(to right, #2c3e50, #34495e); padding: 25px 30px; text-align: center;">
                        <p style="margin: 0 0 8px 0; font-size: 0.95rem; color: #ecf0f1; font-weight: 500;">
                            © 2024-2025 FİKİR Öğrenci Topluluğu
                        </p>
                        <p style="margin: 0; font-size: 0.85rem; color: #95a5a6;">
                            Fırat İlim İrfan ve Kültür Derneği
                        </p>
                    </div>
                    
                    {unsubscribe_footer}
                    
                </div>
            </body>
        </html>
        """
        
        return send_email_via_smtp(participant_email, subject, html_content)
    except Exception as e:
        logger.error(f"❌ Activity approved email gönderme hatası: {e}")
        return False

def send_activity_reminder_emails():
    """Yarın gerçekleşecek etkinlikler için katılımcılara hatırlatma emaili gönder"""
    try:
        from ..models.event import Activity
        from ..extensions import db
        
        tomorrow = (datetime.now() + timedelta(days=1)).date()
        
        activities = Activity.query.filter(
            db.func.date(Activity.date) == tomorrow,
            Activity.status == 'active'
        ).all()
        
        if not activities:
            logger.info("📌 Yarın gerçekleşecek etkinlik bulunamadı")
            return
        
        for activity in activities:
            participants = ActivityParticipant.query.filter_by(
                activity_id=activity.id,
                status='approved'
            ).all()
            
            if not participants:
                continue
            
            logger.info(f"📌 {activity.title} için {len(participants)} katılımcıya email gönderiliyor...")
            emails_sent = 0
            
            for participant in participants:
                try:
                    formatted_date = format_turkish_date(activity.date)
                    
                    subject = f"⏰ HATIRLATMA: {activity.title} - Yarın!"
                    html_content = f"""
                    <!DOCTYPE html>
                    <html>
                        <head>
                            <meta charset="UTF-8">
                            <meta name="viewport" content="width=device-width, initial-scale=1.0">
                        </head>
                        <body style="margin: 0; padding: 0; font-family: 'Segoe UI', Tahoma, Geneva, Verdana, sans-serif; background: linear-gradient(135deg, #667eea 0%, #764ba2 100%); padding: 40px 20px;">
                            
                            <div style="max-width: 700px; margin: 0 auto; background: white; border-radius: 20px; overflow: hidden; box-shadow: 0 10px 40px rgba(0,0,0,0.2);">
                                
                                <!-- Alarm Header -->
                                <div style="background: linear-gradient(135deg, #e74c3c 0%, #c0392b 100%); padding: 50px 30px; text-align: center; position: relative;">
                                    <div style="font-size: 5rem; margin-bottom: 20px; animation: pulse 2s infinite;">⏰</div>
                                    <h1 style="margin: 0; color: white; font-size: 2.5rem; text-shadow: 0 3px 10px rgba(0,0,0,0.3); font-weight: 800; letter-spacing: 1px;">
                                        HATIRLATMA!
                                    </h1>
                                    <p style="margin: 15px 0 0 0; color: rgba(255,255,255,0.95); font-size: 1.3rem; font-weight: 600; text-shadow: 0 2px 5px rgba(0,0,0,0.2);">
                                        Etkinliğinize 24 Saat Kaldı
                                    </p>
                                </div>
                                
                                <!-- Content -->
                                <div style="padding: 45px 35px;">
                                    
                                    <h2 style="margin: 0 0 25px 0; color: #2c3e50; font-size: 1.8rem; text-align: center; font-weight: 700;">
                                        Merhaba {participant.name}! 👋
                                    </h2>
                                    
                                    <p style="margin: 0 0 30px 0; font-size: 1.15rem; color: #555; line-height: 1.9; text-align: center; font-weight: 500;">
                                        Kayıt olduğunuz <strong style="color: #e74c3c;">{activity.title}</strong> etkinliği <strong style="color: #e74c3c;">YARIN</strong> gerçekleşecek! 🎯
                                    </p>
                                    
                                    <!-- Event Info Card -->
                                    <div style="background: linear-gradient(135deg, #ffffff 0%, #f8f9fa 100%); border-radius: 16px; padding: 0; margin: 30px 0; box-shadow: 0 8px 25px rgba(0,0,0,0.1); border: 3px solid #e74c3c;">
                                        
                                        <!-- Card Header -->
                                        <div style="background: linear-gradient(135deg, #e74c3c 0%, #c0392b 100%); padding: 20px 25px; border-radius: 13px 13px 0 0;">
                                            <h3 style="margin: 0; color: white; font-size: 1.4rem; font-weight: 700; text-align: center; text-shadow: 0 2px 4px rgba(0,0,0,0.2);">
                                                🎯 ETKİNLİK BİLGİLERİ
                                            </h3>
                                        </div>
                                        
                                        <!-- Card Body -->
                                        <div style="padding: 30px 25px;">
                                            
                                            <!-- Title -->
                                            <div style="background: linear-gradient(135deg, rgba(52, 152, 219, 0.1), rgba(41, 128, 185, 0.1)); border-radius: 10px; padding: 18px 20px; margin-bottom: 15px; border-left: 5px solid #3498db;">
                                                <div style="font-weight: 600; color: #7f8c8d; font-size: 0.9rem; margin-bottom: 6px; text-transform: uppercase; letter-spacing: 1px;">ETKİNLİK ADI</div>
                                                <div style="font-size: 1.35rem; color: #2c3e50; font-weight: 700; line-height: 1.4;">{activity.title}</div>
                                            </div>
                                            
                                            <!-- Date & Time -->
                                            <table style="width: 100%; margin-bottom: 15px; border-collapse: collapse;">
                                                <tr>
                                                    <td style="padding: 15px 10px;">
                                                        <span style="font-size: 2rem;">📅</span>
                                                    </td>
                                                    <td style="padding: 15px 10px;">
                                                        <div style="font-weight: 600; color: #7f8c8d; font-size: 0.9rem; margin-bottom: 4px;">TARİH & SAAT</div>
                                                        <div style="font-size: 1.15rem; color: #2c3e50; font-weight: 600;">{formatted_date}</div>
                                                    </td>
                                                </tr>
                                            </table>
                                            
                                            <!-- Location -->
                                            <table style="width: 100%; border-collapse: collapse;">
                                                <tr>
                                                    <td style="padding: 15px 10px;">
                                                        <span style="font-size: 2rem;">📍</span>
                                                    </td>
                                                    <td style="padding: 15px 10px;">
                                                        <div style="font-weight: 600; color: #7f8c8d; font-size: 0.9rem; margin-bottom: 4px;">KONUM</div>
                                                        <div style="font-size: 1.15rem; color: #2c3e50; font-weight: 600;">{activity.location}</div>
                                                    </td>
                                                </tr>
                                            </table>
                                        </div>
                                    </div>
                                    
                                    <!-- Description -->
                                    <div style="background: #f8f9fa; border-radius: 12px; padding: 20px; margin: 25px 0; border-left: 4px solid #3498db;">
                                        <h3 style="margin: 0 0 12px 0; color: #2c3e50; font-size: 1.1rem; display: flex; align-items: center;">
                                            <span style="font-size: 1.4rem; margin-right: 10px;">📝</span> Etkinlik Detayları
                                        </h3>
                                        <p style="margin: 0; font-size: 1rem; color: #555; line-height: 1.7;">
                                            {activity.description}
                                        </p>
                                    </div>
                                    
                                    <!-- Preparation Warning -->
                                    <div style="background: linear-gradient(135deg, #3498db 0%, #2980b9 100%); border-radius: 12px; padding: 25px; margin: 30px 0; text-align: center; box-shadow: 0 4px 15px rgba(52, 152, 219, 0.3); color: white;">
                                        <div style="font-size: 2.5rem; margin-bottom: 12px;">✅</div>
                                        <h3 style="margin: 0 0 10px 0; font-size: 1.3rem; text-shadow: 0 2px 4px rgba(0,0,0,0.2);">Hazırlıklarınızı Tamamlayın!</h3>
                                        <p style="margin: 0; font-size: 1rem; line-height: 1.6; text-shadow: 0 1px 2px rgba(0,0,0,0.1);">
                                            ✓ Gerekli malzemeleri hazırlayın<br>
                                            ✓ Saatinde yola çıkmayı unutmayın<br>
                                            ✓ Konumu önceden kontrol edin
                                        </p>
                                    </div>
                                    
                                    <!-- Important Warning -->
                                    <div style="background: linear-gradient(135deg, #fff5f5 0%, #ffe9e9 100%); border: 2px solid #e74c3c; border-radius: 12px; padding: 25px; margin: 25px 0; box-shadow: 0 2px 10px rgba(231, 76, 60, 0.2);">
                                        <div style="display: flex; align-items: flex-start;">
                                            <span style="font-size: 2.5rem; margin-right: 15px; line-height: 1; flex-shrink: 0;">⚠️</span>
                                            <div>
                                                <h3 style="margin: 0 0 12px 0; color: #c92a2a; font-size: 1.2rem; font-weight: 700;">ÖNEMLİ: Katılamayacak mısınız?</h3>
                                                <p style="margin: 0 0 10px 0; font-size: 1rem; color: #c92a2a; line-height: 1.7; font-weight: 500;">
                                                    Eğer son dakika bir durumdan dolayı etkinliğe <strong>KATILAMAYACAKSANIZ</strong>, lütfen derhal yetkililere bildirin!
                                                </p>
                                                <div style="background: white; padding: 15px; border-radius: 8px; margin-top: 12px; border-left: 3px solid #e74c3c;">
                                                    <p style="margin: 0; font-size: 0.95rem; color: #e03131; line-height: 1.6;">
                                                        ✓ <strong>Mazaretli çıkarma</strong> talebi için yönetim ekibi ile iletişime geçin<br>
                                                        ✓ <strong>Zamanında bildirim</strong> katılım puanınızı etkilemez<br>
                                                        ✓ <strong>Kontenjan başka katılımcılara</strong> açılabilir<br>
                                                        ✓ <strong>Son dakika iptali</strong> diğer katılımcıları mağdur eder
                                                    </p>
                                                </div>
                                            </div>
                                        </div>
                                    </div>
                                    
                                    <!-- Reminder Info -->
                                    <div style="background: linear-gradient(135deg, rgba(52, 152, 219, 0.1), rgba(41, 128, 185, 0.1)); border: 2px solid #3498db; border-radius: 12px; padding: 20px; margin: 25px 0;">
                                        <table style="width: 100%; border-collapse: collapse;">
                                            <tr>
                                                <td style="padding: 8px 0; font-weight: 600; color: #3498db; width: 40%;">📌 Email Gönderim:</td>
                                                <td style="padding: 8px 0; color: #2c3e50;">{datetime.now().strftime('%d %B %Y, %H:%M')}</td>
                                            </tr>
                                            <tr>
                                                <td style="padding: 8px 0; font-weight: 600; color: #3498db;">⏰ Hatırlatma Süresi:</td>
                                                <td style="padding: 8px 0; color: #2c3e50;">Etkinliğe 24 saat kaldı</td>
                                            </tr>
                                            <tr>
                                                <td style="padding: 8px 0; font-weight: 600; color: #3498db;">✅ Beklenen Katılım:</td>
                                                <td style="padding: 8px 0; color: #27ae60; font-weight: 600;">✓ Onaylı</td>
                                            </tr>
                                        </table>
                                    </div>
                                    
                                    <!-- Motivation -->
                                    <div style="text-align: center; margin: 35px 0 25px 0; padding: 25px; background: linear-gradient(135deg, rgba(52, 152, 219, 0.1), rgba(41, 128, 185, 0.1)); border-radius: 12px;">
                                        <p style="margin: 0; font-size: 1.15rem; color: #3498db; font-weight: 600; line-height: 1.7;">
                                            🌟 Sizi etkinlikte görmek için sabırsızlanıyoruz! 🌟
                                        </p>
                                    </div>
                                    
                                    <!-- Footer Signature -->
                                    <div style="border-top: 2px solid #e9ecef; padding-top: 25px; margin-top: 35px; text-align: center;">
                                        <p style="margin: 0 0 8px 0; font-size: 1.05rem; color: #2c3e50; font-weight: 600;">
                                            FİKİR Öğrenci Topluluğu
                                        </p>
                                        <p style="margin: 0 0 8px 0; font-size: 0.95rem; color: #7f8c8d; font-weight: 500;">
                                            Fırat İlim İrfan ve Kültür Derneği
                                        </p>
                                        <p style="margin: 0; font-size: 0.85rem; color: #95a5a6;">
                                            🤖 Otomatik Hatırlatma Sistemi
                                        </p>
                                    </div>
                                    
                                </div>
                                
                                <!-- Footer -->
                                <div style="background: linear-gradient(to right, #2c3e50, #34495e); padding: 25px 30px; border-top: 3px solid #3498db; text-align: center;">
                                    <p style="margin: 0 0 8px 0; font-size: 0.9rem; color: #ecf0f1; font-weight: 500;">© 2024-2025 FİKİR Öğrenci Topluluğu</p>
                                    <p style="margin: 0; font-size: 0.8rem; color: #95a5a6;">Tüm hakları saklıdır | Bu email katıldığınız etkinlik için gönderilmiştir</p>
                                </div>
                                
                            </div>
                        </body>
                    </html>
                    """
                    
                    result = send_email_via_smtp(participant.email, subject, html_content)
                    if result:
                        emails_sent += 1
                        logger.info(f"✅ Hatırlatma emaili gönderildi: {participant.email}")
                    else:
                        logger.error(f"❌ Hatırlatma emaili gönderilemedi: {participant.email} - SMTP hatası")
                except Exception as e:
                    logger.error(f"❌ Email gönderme başarısız ({participant.email}): {e}")
                    import traceback
                    logger.error(traceback.format_exc())
            
            logger.info(f"📌 {emails_sent}/{len(participants)} katılımcıya hatırlatma emaili gönderildi: {activity.title}")
            
    except Exception as e:
        logger.info(f"❌ Etkinlik hatırlatması gönderme hatası: {e}")
        import traceback
        logger.error(traceback.format_exc())


def send_verification_email(user_email: str, code: str) -> bool:
    """Email doğrulama kodu gönder (OTP stil - 6 haneli kod)"""
    try:
        subject = "🔑 FİKİR Öğrenci Topluluğu - Doğrulama Kodunuz"
        html_content = f"""
        <!DOCTYPE html>
        <html>
        <head>
            <meta charset="UTF-8">
            <meta name="viewport" content="width=device-width, initial-scale=1.0">
        </head>
        <body style="margin: 0; padding: 0; font-family: 'Segoe UI', Tahoma, Geneva, Verdana, sans-serif; background-color: #f5f7fa;">
            <div style="max-width: 600px; margin: 40px auto; background-color: #ffffff; border-radius: 16px; overflow: hidden; box-shadow: 0 4px 20px rgba(0,0,0,0.1);">
                
                <!-- Header -->
                <div style="background: linear-gradient(135deg, #1f4e3d 0%, #2d6a4f 100%); padding: 40px 30px; text-align: center;">
                    <div style="font-size: 3.5rem; margin-bottom: 15px;">🔑</div>
                    <h1 style="margin: 0; color: #ffffff; font-size: 1.8rem; text-shadow: 0 2px 10px rgba(0,0,0,0.2);">
                        E-posta Doğrulama
                    </h1>
                    <p style="margin: 10px 0 0 0; color: rgba(255,255,255,0.9); font-size: 1rem;">
                        Hesabınızı aktifleştirmek için kodu kullanın
                    </p>
                </div>
                
                <!-- Content -->
                <div style="padding: 40px 35px;">
                    <p style="font-size: 1.05rem; color: #2c3e50; margin-bottom: 20px; text-align: center;">
                        Merhaba! FİKİR Öğrenci Topluluğu'na kayıt olduğunuz için teşekkürler.
                    </p>
                    
                    <p style="font-size: 1rem; color: #555; margin-bottom: 30px; line-height: 1.7; text-align: center;">
                        Hesabınızı doğrulamak için aşağıdaki kodu uygulamada girin:
                    </p>
                    
                    <!-- OTP Code Box -->
                    <div style="background: linear-gradient(135deg, rgba(31, 78, 61, 0.05), rgba(45, 106, 79, 0.05)); border: 3px solid #1f4e3d; border-radius: 12px; padding: 35px 30px; text-align: center; margin: 30px 0;">
                        <div style="font-size: 0.85rem; color: #666; margin-bottom: 12px; font-weight: 600; text-transform: uppercase; letter-spacing: 1px;">
                            DOĞRULAMA KODU
                        </div>
                        <div style="font-size: 2.8rem; font-weight: bold; color: #1f4e3d; letter-spacing: 10px; font-family: 'Courier New', monospace; margin: 15px 0;">
                            {code}
                        </div>
                        <div style="font-size: 0.9rem; color: #999; margin-top: 12px; display: flex; align-items: center; justify-content: center;">
                            <span style="font-size: 1.2rem; margin-right: 8px;">⏰</span>
                            <span>24 saat geçerlidir</span>
                        </div>
                    </div>
                    
                    <!-- Info Box -->
                    <div style="background: #f8f9fa; border-radius: 8px; padding: 20px; margin: 25px 0;">
                        <p style="margin: 0; font-size: 0.9rem; color: #666; line-height: 1.7;">
                            💡 <strong>Not:</strong> Bu kodu kimseyle paylaşmayın. Eğer bu kayıt işlemini siz yapmadıysanız, bu e-postayı görmezden gelebilirsiniz.
                        </p>
                    </div>
                    
                    <!-- Support -->
                    <div style="margin-top: 30px; padding-top: 20px; border-top: 2px solid #e9ecef; text-align: center;">
                        <p style="margin: 0; font-size: 0.85rem; color: #888;">
                            Sorun mu yaşıyorsunuz? <a href="mailto:destek@fikirogrencitoplulugu.org.tr" style="color: #1f4e3d; text-decoration: none; font-weight: 600;">Destek Ekibi</a>
                        </p>
                    </div>
                </div>
                
                <!-- Footer -->
                <div style="background: linear-gradient(to right, #1f4e3d, #2d6a4f); padding: 25px 30px; text-align: center;">
                    <p style="margin: 0 0 8px 0; font-size: 0.95rem; color: #ffffff; font-weight: 500;">
                        FİKİR Öğrenci Topluluğu
                    </p>
                    <p style="margin: 0; font-size: 0.85rem; color: rgba(255,255,255,0.8);">
                        Fırat İlim İrfan ve Kültür Topluluğu © 2025
                    </p>
                </div>
                
            </div>
        </body>
        </html>
        """
        
        return send_email_via_smtp(user_email, subject, html_content)
    except Exception as e:
        logger.error(f"❌ Verification email gönderme hatası: {e}")
        return False


def send_verification_link_email(user_email: str, token: str) -> bool:
    """Email doğrulama linki gönder (Premium tasarım)"""
    try:
        # Link ana site domain'i (Frontend) üzerinden gidecek
        frontend_url = _get_public_base_url()
        link = f"{frontend_url}/auth/verify-email?token={token}"
        
        subject = "📧 FİKİR Öğrenci Topluluğu - Hesabınızı Aktifleştirin"
        html_content = f"""
        <!DOCTYPE html>
        <html>
        <head>
            <meta charset="UTF-8">
            <meta name="viewport" content="width=device-width, initial-scale=1.0">
            <title>E-posta Doğrulama</title>
        </head>
        <body style="margin: 0; padding: 0; font-family: 'Inter', -apple-system, BlinkMacSystemFont, 'Segoe UI', Roboto, sans-serif; background-color: #f8fafc; color: #1e293b;">
            <div style="max-width: 600px; margin: 40px auto; background-color: #ffffff; border-radius: 24px; overflow: hidden; box-shadow: 0 20px 25px -5px rgba(0, 0, 0, 0.1), 0 10px 10px -5px rgba(0, 0, 0, 0.04);">
                
                <!-- Hero Header -->
                <div style="background: linear-gradient(135deg, #059669 0%, #10b981 100%); padding: 60px 40px; text-align: center; position: relative;">
                    <div style="background: rgba(255, 255, 255, 0.2); width: 88px; height: 88px; border-radius: 24px; margin: 0 auto 24px; display: flex; align-items: center; justify-content: center; font-size: 42px; backdrop-filter: blur(8px);">
                        ✨
                    </div>
                    <h1 style="margin: 0; color: #ffffff; font-size: 2.25rem; font-weight: 800; letter-spacing: -0.025em; line-height: 1.2;">
                        Aramıza Hoş Geldin!
                    </h1>
                    <p style="margin: 12px 0 0 0; color: rgba(255, 255, 255, 0.9); font-size: 1.125rem; font-weight: 500;">
                        FİKİR Öğrenci Topluluğu'na son bir adım kaldı
                    </p>
                </div>
                
                <!-- Main Body -->
                <div style="padding: 48px 40px; text-align: center;">
                    <h2 style="color: #065f46; margin: 0 0 16px 0; font-size: 1.5rem; font-weight: 700;">E-posta Adresinizi Doğrulayın</h2>
                    <p style="color: #475569; font-size: 1.05rem; line-height: 1.6; margin: 0 0 40px 0;">
                        Topluluğumuzun bir parçası olduğun için çok mutluyuz. Hesabını aktifleştirmek, etkinliklerimize katılmak ve projelerde yer almak için aşağıdaki butona tıkla.
                    </p>
                    
                    <!-- Action Button -->
                    <div style="margin: 40px 0;">
                        <a href="{link}" style="display: inline-block; background-color: #10b981; color: #ffffff; padding: 20px 48px; text-decoration: none; border-radius: 16px; font-size: 1.125rem; font-weight: 700; box-shadow: 0 10px 15px -3px rgba(16, 185, 129, 0.3); transition: transform 0.2s ease;">
                            Hesabımı Doğrula
                        </a>
                    </div>
                    
                    <div style="margin-top: 40px; padding: 20px; background-color: #f0fdf4; border-radius: 16px; display: inline-block;">
                        <p style="margin: 0; color: #166534; font-size: 0.875rem; font-weight: 600;">
                            ⏰ Bu bağlantı 24 saat boyunca geçerlidir.
                        </p>
                    </div>

                    <!-- Manual Link Section -->
                    <div style="margin-top: 48px; padding-top: 32px; border-top: 1px solid #f1f5f9; text-align: left;">
                        <p style="color: #64748b; font-size: 0.875rem; margin-bottom: 12px; font-weight: 500;">
                            Buton çalışmıyorsa aşağıdaki linki tarayıcına yapıştırabilirsin:
                        </p>
                        <div style="background-color: #f8fafc; border: 1px solid #e2e8f0; border-radius: 12px; padding: 12px 16px; word-break: break-all;">
                            <a href="{link}" style="color: #10b981; font-size: 0.8125rem; text-decoration: none; font-family: monospace;">{link}</a>
                        </div>
                    </div>
                </div>
                
                <!-- Footer -->
                <div style="background-color: #f8fafc; padding: 40px; text-align: center; border-top: 1px solid #f1f5f9;">
                    <div style="margin-bottom: 24px;">
                        <p style="margin: 0 0 4px 0; font-size: 1rem; color: #0f172a; font-weight: 700;">
                            FİKİR Öğrenci Topluluğu
                        </p>
                        <p style="margin: 0; font-size: 0.875rem; color: #64748b; font-weight: 500;">
                            Geleceği Birlikte Şekillendiriyoruz
                        </p>
                    </div>
                    
                    <div style="font-size: 0.75rem; color: #94a3b8; line-height: 1.5;">
                        Fırat İlim İrfan ve Kültür Topluluğu<br>
                        © 2025 Tüm Hakları Saklıdır
                    </div>
                </div>
            </div>
            
            <div style="text-align: center; margin-top: 32px; padding-bottom: 48px; max-width: 600px; margin-left: auto; margin-right: auto; padding-left: 20px; padding-right: 20px;">
                <p style="color: #94a3b8; font-size: 0.8125rem; line-height: 1.5; margin: 0;">
                    Eğer bu kaydı sen yapmadıysan bu e-postayı güvenle görmezden gelebilirsin. Başkası yanlışlıkla senin e-posta adresini girmiş olabilir.
                </p>
            </div>
        </body>
        </html>
        """
        
        return send_email_via_smtp(user_email, subject, html_content)
    except Exception as e:
        logger.error(f"❌ Verification link email gönderme hatası: {e}")
        return False


def send_password_reset_email(user_email: str, token: str, frontend_url: str = None) -> bool:
    """Şifre sıfırlama emaili gönder (critical - notification kontrolü yok)"""
    try:
        if frontend_url:
            link = f"{frontend_url}?token={token}"
        else:
            base_url = _get_public_base_url()
            link = f"{base_url}/reset-password?token={token}"
        
        subject = "🔐 FİKİR Öğrenci Topluluğu - Şifre Sıfırlama"
        html_content = f"""
        <!DOCTYPE html>
        <html>
        <head>
            <meta charset="UTF-8">
            <meta name="viewport" content="width=device-width, initial-scale=1.0">
        </head>
        <body style="margin: 0; padding: 0; font-family: 'Segoe UI', Tahoma, Geneva, Verdana, sans-serif; background-color: #f9f7f2;">
            <div style="max-width: 600px; margin: 40px auto; background-color: #ffffff; border: 1px solid #e0d6c2; border-radius: 8px; overflow: hidden; box-shadow: 0 4px 15px rgba(0,0,0,0.05);">
                <div style="height: 8px; background: linear-gradient(90deg, #b93a3a, #d4af37, #b93a3a);"></div>
                <div style="padding: 40px;">
                    <div style="text-align: center; margin-bottom: 30px;">
                        <h2 style="color: #b93a3a; margin: 0; font-size: 26px; font-weight: normal; border-bottom: 2px solid #f0e6d2; display: inline-block; padding-bottom: 10px;">
                            Şifre Yenileme Talebi
                        </h2>
                    </div>
                    <p style="color: #555; font-size: 16px; line-height: 1.6; text-align: center; margin-bottom: 20px;">
                        Değerli Üyemiz,
                    </p>
                    <p style="color: #555; font-size: 16px; line-height: 1.6; text-align: center;">
                        Hesabınız için bir şifre sıfırlama talebinde bulundunuz. Güvenliğiniz bizim için emanettir. Aşağıdaki butonu kullanarak yeni şifrenizi belirleyebilirsiniz.
                    </p>
                    <div style="text-align: center; margin: 35px 0;">
                        <a href="{link}" style="background-color: #b93a3a; color: #ffffff; padding: 14px 30px; text-decoration: none; border-radius: 50px; font-size: 16px; font-weight: bold; border: 1px solid #b93a3a; display: inline-block;">
                            Yeni Şifre Belirle
                        </a>
                    </div>
                    <p style="color: #777; font-size: 14px; text-align: center; font-style: italic;">
                        Bu talebi siz yapmadıysanız, bu e-postayı görmezden gelebilirsiniz. Hesabınız güvendedir.
                    </p>
                    <div style="border-top: 1px solid #eee; margin-top: 30px; padding-top: 20px; text-align: center;">
                        <p style="font-size: 12px; color: #999;">
                            Bağlantı çalışmıyorsa:<br>
                            <a href="{link}" style="color: #d4af37; text-decoration: none; word-break: break-all;">{link}</a>
                        </p>
                        <p style="font-size: 12px; color: #999; margin-top: 15px;">
                            Fikir Öğrenci Topluluğu © 2025
                        </p>
                    </div>
                </div>
            </div>
        </body>
        </html>
        """
        
        return send_email_via_smtp(user_email, subject, html_content)
    except Exception as e:
        logger.error(f"❌ Password reset email gönderme hatası: {e}")
        return False


def send_password_change_verification_email(user_email: str, user_name: str, verification_code: str) -> bool:
    """Şifre değiştirme doğrulama kodu emaili gönder (critical - notification kontrolü yok)"""
    try:
        subject = "🔐 FİKİR Öğrenci Topluluğu - Şifre Değiştirme Doğrulama"
        
        html_content = f"""
        <!DOCTYPE html>
        <html>
        <head>
            <meta charset="UTF-8">
            <meta name="viewport" content="width=device-width, initial-scale=1.0">
        </head>
        <body style="margin: 0; padding: 0; font-family: 'Segoe UI', Tahoma, Geneva, Verdana, sans-serif; background-color: #f9f7f2;">
            <div style="max-width: 600px; margin: 40px auto; background-color: #ffffff; border: 1px solid #e0d6c2; border-radius: 8px; overflow: hidden; box-shadow: 0 4px 15px rgba(0,0,0,0.05);">
                <div style="height: 8px; background: linear-gradient(90deg, #b93a3a, #d4af37, #b93a3a);"></div>
                <div style="padding: 40px;">
                    <div style="text-align: center; margin-bottom: 30px;">
                        <div style="font-size: 3rem; margin-bottom: 15px;">🔐</div>
                        <h2 style="color: #b93a3a; margin: 0; font-size: 24px; font-weight: normal; border-bottom: 2px solid #f0e6d2; display: inline-block; padding-bottom: 10px;">
                            Şifre Değiştirme Doğrulama
                        </h2>
                    </div>
                    <p style="color: #555; font-size: 16px; line-height: 1.6; text-align: center; margin-bottom: 20px;">
                        Merhaba <strong>{user_name}</strong>,
                    </p>
                    <p style="color: #555; font-size: 16px; line-height: 1.6; text-align: center;">
                        Hesabınızın şifresini değiştirmek için doğrulama kodu talebinde bulundunuz. Güvenliğiniz için bu kodu kimseyle paylaşmayın.
                    </p>
                    
                    <!-- Verification Code Box -->
                    <div style="background: linear-gradient(135deg, rgba(185, 58, 58, 0.05), rgba(212, 175, 55, 0.05)); border: 3px solid #b93a3a; border-radius: 12px; padding: 35px 30px; text-align: center; margin: 30px 0;">
                        <div style="font-size: 0.85rem; color: #666; margin-bottom: 12px; font-weight: 600; text-transform: uppercase; letter-spacing: 1px;">
                            DOĞRULAMA KODU
                        </div>
                        <div style="font-size: 2.8rem; font-weight: bold; color: #b93a3a; letter-spacing: 10px; font-family: 'Courier New', monospace; margin: 15px 0;">
                            {verification_code}
                        </div>
                        <div style="font-size: 0.9rem; color: #999; margin-top: 12px;">
                            ⏰ 5 dakika geçerlidir
                        </div>
                    </div>
                    
                    <!-- Security Warning -->
                    <div style="background: linear-gradient(135deg, #fff3cd 0%, #ffe9a6 100%); border-left: 4px solid #ffc107; padding: 20px; border-radius: 8px; margin: 30px 0;">
                        <div style="display: flex; align-items: flex-start;">
                            <span style="font-size: 1.5rem; margin-right: 12px;">⚠️</span>
                            <div>
                                <p style="margin: 0 0 10px 0; font-size: 0.95rem; color: #856404; font-weight: 600;">
                                    Güvenlik Uyarısı
                                </p>
                                <p style="margin: 0; font-size: 0.9rem; color: #856404; line-height: 1.6;">
                                    Bu kodu <strong>kimseyle paylaşmayın</strong>! Eğer bu işlemi siz yapmadıysanız, derhal hesabınızı kontrol edin.
                                </p>
                            </div>
                        </div>
                    </div>
                    
                    <p style="color: #777; font-size: 14px; text-align: center; font-style: italic; margin-top: 30px;">
                        Bu talebi siz yapmadıysanız, bu e-postayı görmezden gelebilirsiniz.
                    </p>
                    
                    <div style="border-top: 1px solid #eee; margin-top: 30px; padding-top: 20px; text-align: center;">
                        <p style="font-size: 12px; color: #999;">
                            Fikir Öğrenci Topluluğu &copy; 2025
                        </p>
                    </div>
                </div>
            </div>
        </body>
        </html>
        """
        
        return send_email_via_smtp(user_email, subject, html_content)
    except Exception as e:
        logger.error(f"❌ Password change verification email gönderme hatası: {e}")
        return False


def send_activity_postponed_email(email: str, name: str, activity_title: str, reason: str, old_date: str, old_time: str, new_date: str, new_time: str, location: str, user_id: int = None) -> bool:
    """Etkinlik ertelendiğinde email gönder"""
    try:
        unsubscribe_footer = get_unsubscribe_footer_html(user_id) if user_id else ""
        
        subject = f"📅 FİKİR Öğrenci Topluluğu - Etkinlik Tarih Değişikliği: {activity_title}"
        html_content = f"""
        <!DOCTYPE html>
        <html>
        <head>
            <meta charset="UTF-8">
            <meta name="viewport" content="width=device-width, initial-scale=1.0">
        </head>
        <body style="margin: 0; padding: 20px; font-family: 'Segoe UI', Tahoma, Geneva, Verdana, sans-serif; background: linear-gradient(135deg, #f39c12 0%, #e67e22 100%);">
            <div style="max-width: 650px; margin: 0 auto; background: white; border-radius: 16px; overflow: hidden; box-shadow: 0 10px 40px rgba(0,0,0,0.3);">
                <div style="background: linear-gradient(to right, #2c3e50, #34495e); padding: 25px 30px; border-top: 3px solid #f39c12; text-align: center;">
                    <p style="margin: 0 0 8px 0; font-size: 0.9rem; color: #ecf0f1; font-weight: 500;">&copy; 2024-2025 FİKİR Öğrenci Topluluğu</p>
                    <p style="margin: 0; font-size: 0.8rem; color: #95a5a6;">Tüm hakları saklıdır</p>
                </div>
                
                <div style="padding: 40px 30px; color: #2c3e50;">
                    <p style="font-size: 1.15rem; margin-top: 0; margin-bottom: 25px; color: #2c3e50;">
                        Sayın <strong style="color: #f39c12; font-size: 1.2rem;">{name}</strong>,
                    </p>
                    <p style="font-size: 1.05rem; margin-bottom: 30px; line-height: 1.8; color: #34495e;">
                        <strong>"{activity_title}"</strong> etkinliği <strong style="color: #e67e22;">yeni bir tarihe ertelenmiştir</strong>. Lütfen aşağıdaki yeni tarih ve saat bilgilerini not ediniz.
                    </p>
                    <div style="background: linear-gradient(135deg, rgba(243, 156, 18, 0.1) 0%, rgba(230, 126, 34, 0.1) 100%); border: 2px solid #f39c12; border-radius: 12px; padding: 25px; margin: 30px 0;">
                        <h3 style="margin: 0 0 15px 0; color: #f39c12; font-size: 1.3rem; font-weight: 600;">Erteleme Gerekçesi</h3>
                        <div style="background: white; padding: 18px; border-radius: 8px; border-left: 4px solid #f39c12;">
                            <p style="margin: 0; font-size: 1.05rem; color: #2c3e50; line-height: 1.7; font-style: italic;">"{reason}"</p>
                        </div>
                    </div>
                    <div style="background: linear-gradient(to right, #fee, #fdd); border-radius: 12px; padding: 25px; margin: 25px 0; border: 1px solid #f5c6cb;">
                        <h4 style="margin: 0 0 15px 0; color: #721c24; font-size: 1.1rem;">❌ Eski Tarih ve Saat</h4>
                        <table style="width: 100%; border-collapse: collapse;">
                            <tr style="border-bottom: 1px solid #f5c6cb;">
                                <td style="padding: 10px 0; font-weight: 600; color: #856404; width: 35%;">📅 Eski Tarih:</td>
                                <td style="padding: 10px 0; color: #721c24; text-decoration: line-through;">{old_date}</td>
                            </tr>
                            <tr>
                                <td style="padding: 10px 0; font-weight: 600; color: #856404;">🕐 Eski Saat:</td>
                                <td style="padding: 10px 0; color: #721c24; text-decoration: line-through;">{old_time}</td>
                            </tr>
                        </table>
                    </div>
                    <div style="background: linear-gradient(to right, #d4edda, #c3e6cb); border-radius: 12px; padding: 25px; margin: 25px 0; border: 2px solid #28a745;">
                        <h4 style="margin: 0 0 15px 0; color: #155724; font-size: 1.2rem;">✅ Yeni Tarih ve Saat</h4>
                        <table style="width: 100%; border-collapse: collapse;">
                            <tr style="border-bottom: 2px solid #28a745;">
                                <td style="padding: 12px 0; font-weight: 600; color: #155724; width: 35%;">📅 Yeni Tarih:</td>
                                <td style="padding: 12px 0; color: #155724; font-weight: 700; font-size: 1.1rem;">{new_date}</td>
                            </tr>
                            <tr style="border-bottom: 2px solid #28a745;">
                                <td style="padding: 12px 0; font-weight: 600; color: #155724;">🕐 Yeni Saat:</td>
                                <td style="padding: 12px 0; color: #155724; font-weight: 700; font-size: 1.1rem;">{new_time}</td>
                            </tr>
                            <tr>
                                <td style="padding: 12px 0; font-weight: 600; color: #155724;">📍 Konum:</td>
                                <td style="padding: 12px 0; color: #155724; font-weight: 600;">{location}</td>
                            </tr>
                        </table>
                    </div>
                    {unsubscribe_footer}
                </div>
                <div style="background: linear-gradient(to right, #2c3e50, #34495e); padding: 25px 30px; border-top: 3px solid #f39c12; text-align: center;">
                    <p style="margin: 0 0 8px 0; font-size: 0.9rem; color: #ecf0f1; font-weight: 500;">&copy; 2024-2025 FİKİR Öğrenci Topluluğu</p>
                    <p style="margin: 0; font-size: 0.8rem; color: #95a5a6;">Tüm hakları saklıdır</p>
                </div>
            </div>
        </body>
        </html>
        """
        
        return send_email_via_smtp(email, subject, html_content)
    except Exception as e:
        logger.error(f"❌ Activity postponed email gönderme hatası: {e}")
        import traceback
        logger.error(traceback.format_exc())
        return False


def send_activity_cancelled_email(email: str, name: str, activity_title: str, activity_date: str, 
                                  activity_time: str, activity_location: str, cancel_reason: str, 
                                  cancelled_by_name: str, user_id: int = None) -> bool:
    """İptal edilen etkinlik için email gönder"""
    try:
        unsubscribe_footer = get_unsubscribe_footer_html(user_id) if user_id else ""
        
        subject = f"🚫 FİKİR Öğrenci Topluluğu - Etkinlik Bildirimi: {activity_title}"
        html_content = f"""
        <!DOCTYPE html>
        <html>
        <head>
            <meta charset="UTF-8">
            <meta name="viewport" content="width=device-width, initial-scale=1.0">
        </head>
        <body style="margin: 0; padding: 20px; font-family: 'Segoe UI', Tahoma, Geneva, Verdana, sans-serif; background: linear-gradient(135deg, #eb3349 0%, #f45c43 100%);">
            <div style="max-width: 650px; margin: 0 auto; background: white; border-radius: 16px; overflow: hidden; box-shadow: 0 10px 40px rgba(0,0,0,0.3);">
                <div style="background: linear-gradient(135deg, #e74c3c 0%, #c0392b 100%); padding: 40px 30px; text-align: center; color: white;">
                    <div style="font-size: 4rem; margin-bottom: 15px;">❌</div>
                    <h1 style="margin: 0; font-size: 2rem; font-weight: 700;">ETKİNLİK İPTAL EDİLDİ</h1>
                    <p style="margin: 10px 0 0 0; font-size: 1rem; opacity: 0.95;">Önemli Bilgilendirme</p>
                </div>
                <div style="padding: 40px 30px; color: #2c3e50;">
                    <p style="font-size: 1.15rem; margin-top: 0; margin-bottom: 25px; color: #2c3e50;">
                        Sayın <strong style="color: #e74c3c; font-size: 1.2rem;">{name}</strong>,
                    </p>
                    <p style="font-size: 1.05rem; margin-bottom: 30px; line-height: 1.8; color: #34495e;">
                        Maalesef katılmayı planladığınız etkinlik yönetim tarafından iptal edilmiştir. Detaylı bilgiler aşağıdadır:
                    </p>
                    <div style="background: linear-gradient(135deg, #fff5f5 0%, #ffe9e9 100%); border: 2px solid #e74c3c; border-radius: 12px; padding: 25px; margin: 30px 0;">
                        <h3 style="margin: 0 0 15px 0; color: #e74c3c; font-size: 1.3rem; font-weight: 600;">🎯 İptal Edilen Etkinlik</h3>
                        <div style="background: white; padding: 20px; border-radius: 8px; border-left: 4px solid #e74c3c;">
                            <table style="width: 100%; border-collapse: collapse;">
                                <tr style="border-bottom: 1px solid #ffe9e9;">
                                    <td style="padding: 12px 0; font-weight: 600; color: #e74c3c; width: 30%;">📋 Etkinlik Adı:</td>
                                    <td style="padding: 12px 0; color: #2c3e50; font-weight: 600; font-size: 1.05rem;">{activity_title}</td>
                                </tr>
                                <tr style="border-bottom: 1px solid #ffe9e9;">
                                    <td style="padding: 12px 0; font-weight: 600; color: #e74c3c;">📅 Tarih:</td>
                                    <td style="padding: 12px 0; color: #2c3e50;">{activity_date}</td>
                                </tr>
                                <tr style="border-bottom: 1px solid #ffe9e9;">
                                    <td style="padding: 12px 0; font-weight: 600; color: #e74c3c;">🕐 Saat:</td>
                                    <td style="padding: 12px 0; color: #2c3e50;">{activity_time}</td>
                                </tr>
                                <tr>
                                    <td style="padding: 12px 0; font-weight: 600; color: #e74c3c;">📍 Konum:</td>
                                    <td style="padding: 12px 0; color: #2c3e50;">{activity_location}</td>
                                </tr>
                            </table>
                        </div>
                    </div>
                    <div style="background: linear-gradient(135deg, rgba(231, 76, 60, 0.1) 0%, rgba(192, 57, 43, 0.1) 100%); border: 2px solid #c0392b; border-radius: 12px; padding: 25px; margin: 30px 0;">
                        <h3 style="margin: 0 0 15px 0; color: #c0392b; font-size: 1.3rem; font-weight: 600;">📝 İptal Gerekçesi</h3>
                        <div style="background: white; padding: 18px; border-radius: 8px; border-left: 4px solid #c0392b;">
                            <p style="margin: 0; font-size: 1.05rem; color: #2c3e50; line-height: 1.7; font-style: italic;">"{cancel_reason}"</p>
                        </div>
                    </div>
                    <div style="background: linear-gradient(135deg, #d4edda 0%, #c3e6cb 100%); border: 2px solid #28a745; border-radius: 12px; padding: 20px; margin: 30px 0;">
                        <h4 style="margin: 0 0 10px 0; color: #155724; font-size: 1.1rem;">Sizin için Önemli</h4>
                        <p style="margin: 0; font-size: 1rem; color: #155724; line-height: 1.7;">
                            ✅ Bu iptal mazeret olarak kayıtlarınıza geçmiştir<br>
                            ✅ Katılım puanınızı etkilemeyecektir<br>
                            ✅ Herhangi bir yaptırım uygulanmayacaktır<br>
                            ✅ Diğer etkinliklere normal şekilde katılabilirsiniz
                        </p>
                    </div>
                    {unsubscribe_footer}
                </div>
                <div style="background: linear-gradient(to right, #2c3e50, #34495e); padding: 25px 30px; border-top: 3px solid #e74c3c; text-align: center;">
                    <p style="margin: 0 0 8px 0; font-size: 0.9rem; color: #ecf0f1; font-weight: 500;">© 2024-2025 FİKİR Öğrenci Topluluğu</p>
                    <p style="margin: 0; font-size: 0.8rem; color: #95a5a6;">Tüm hakları saklıdır</p>
                </div>
            </div>
        </body>
        </html>
        """
        
        return send_email_via_smtp(email, subject, html_content)
    except Exception as e:
        logger.error(f"❌ Activity cancelled email gönderme hatası: {e}")
        import traceback
        logger.error(traceback.format_exc())
        return False


def send_participant_removed_email(email: str, name: str, activity_title: str, reason: str, user_id: int = None) -> bool:
    """Katılımcı çıkarıldığında mazaretli email gönder"""
    try:
        unsubscribe_footer = get_unsubscribe_footer_html(user_id) if user_id else ""
        islem_tarihi = format_turkish_date(datetime.now().date(), include_day=False) + f", {datetime.now().strftime('%H:%M')}"
        
        subject = f"🔔 FİKİR Öğrenci Topluluğu - Katılım Güncelleme: {activity_title}"
        html_content = f"""
        <!DOCTYPE html>
        <html>
        <head>
            <meta charset="UTF-8">
            <meta name="viewport" content="width=device-width, initial-scale=1.0">
        </head>
        <body style="margin: 0; padding: 20px; font-family: 'Segoe UI', Tahoma, Geneva, Verdana, sans-serif; background: linear-gradient(135deg, #f39c12 0%, #e67e22 100%);">
            <div style="max-width: 650px; margin: 0 auto; background: white; border-radius: 16px; overflow: hidden; box-shadow: 0 10px 40px rgba(0,0,0,0.3);">
                <div style="background: linear-gradient(135deg, #e67e22 0%, #d35400 100%); padding: 40px 30px; text-align: center; color: white;">
                    <div style="font-size: 4rem; margin-bottom: 15px;">⚠️</div>
                    <h1 style="margin: 0; font-size: 2rem; font-weight: 700;">KATILIM İPTAL BİLDİRİMİ</h1>
                    <p style="margin: 10px 0 0 0; font-size: 1rem; opacity: 0.95;">Yönetim Kararı</p>
                </div>
                <div style="padding: 40px 30px; color: #2c3e50;">
                    <p style="font-size: 1.15rem; margin-top: 0; margin-bottom: 25px; color: #2c3e50;">
                        Sayın <strong style="color: #e67e22; font-size: 1.2rem;">{name}</strong>,
                    </p>
                    <p style="font-size: 1.05rem; margin-bottom: 30px; line-height: 1.8; color: #34495e;">
                        <strong>"{activity_title}"</strong> etkinliğine katılımınız, aşağıda belirtilen sebeplerden dolayı yönetim tarafından iptal edilmiştir:
                    </p>
                    <div style="background: linear-gradient(135deg, rgba(230, 126, 34, 0.1) 0%, rgba(211, 84, 0, 0.1) 100%); border: 2px solid #e67e22; border-radius: 12px; padding: 25px; margin: 30px 0;">
                        <h3 style="margin: 0 0 15px 0; color: #e67e22; font-size: 1.3rem; font-weight: 600;">🔔 Çıkarılma Sebebi</h3>
                        <div style="background: white; padding: 18px; border-radius: 8px; border-left: 4px solid #e67e22;">
                            <p style="margin: 0; font-size: 1.05rem; color: #2c3e50; line-height: 1.7; font-weight: 500;">{reason}</p>
                        </div>
                    </div>
                    <div style="background: linear-gradient(to right, #ecf0f1, #ffffff); border-radius: 12px; padding: 25px; margin: 25px 0; border: 1px solid #bdc3c7;">
                        <h4 style="margin: 0 0 15px 0; color: #2c3e50; font-size: 1.1rem;">ℹ️ İşlem Detayları</h4>
                        <table style="width: 100%; border-collapse: collapse;">
                            <tr style="border-bottom: 1px solid #ecf0f1;">
                                <td style="padding: 10px 0; font-weight: 600; color: #7f8c8d; width: 35%;">📅 İşlem Tarihi:</td>
                                <td style="padding: 10px 0; color: #2c3e50;">{islem_tarihi}</td>
                            </tr>
                            <tr style="border-bottom: 1px solid #ecf0f1;">
                                <td style="padding: 10px 0; font-weight: 600; color: #7f8c8d;">🎯 Etkinlik Adı:</td>
                                <td style="padding: 10px 0; color: #2c3e50; font-weight: 500;">{activity_title}</td>
                            </tr>
                            <tr>
                                <td style="padding: 10px 0; font-weight: 600; color: #7f8c8d;">⚠️ Durum:</td>
                                <td style="padding: 10px 0;"><span style="background: #e67e22; color: white; padding: 4px 12px; border-radius: 20px; font-size: 0.9rem; font-weight: 600;">Katılım İptal Edildi</span></td>
                            </tr>
                        </table>
                    </div>
                    {unsubscribe_footer}
                </div>
                <div style="background: linear-gradient(to right, #2c3e50, #34495e); padding: 25px 30px; border-top: 3px solid #e67e22; text-align: center;">
                    <p style="margin: 0 0 8px 0; font-size: 0.9rem; color: #ecf0f1; font-weight: 500;">© 2024-2025 FİKİR Öğrenci Topluluğu</p>
                    <p style="margin: 0; font-size: 0.8rem; color: #95a5a6;">Tüm hakları saklıdır</p>
                </div>
            </div>
        </body>
        </html>
        """
        
        return send_email_via_smtp(email, subject, html_content)
    except Exception as e:
        logger.error(f"❌ Participant removed email gönderme hatası: {e}")
        import traceback
        logger.error(traceback.format_exc())
        return False


def send_new_device_login_email(
    user_email: str, 
    user_name: str, 
    user_id: int,
    device_name: str, 
    client_type: str,
    ip_address: str, 
    location: str = None,
    # ===== YENİ PARAMETRELER =====
    device_info: dict = None,  # {"browser": "Chrome", "os": "Windows", etc}
    geolocation: dict = None,  # {"country": "Türkiye", "city": "İstanbul", etc}
    is_new_device: bool = True,  # Yeni cihaz mı?
    previous_sessions_count: int = 0,  # Önceki oturum sayısı
) -> bool:
    """
    Yeni cihaz girişi yapıldığında kullanıcıya detaylı bildirim emaili gönder
    
    Args:
        user_email: Kullanıcı emaili
        user_name: Kullanıcı adı
        user_id: Kullanıcı ID'si
        device_name: Cihaz adı (eg. "Chrome 120 • Windows 11")
        client_type: "mobile" veya "web"
        ip_address: IP adresi
        location: Konum (görüntüleme için)
        device_info: {browser, browser_version, os, os_version, device_type, etc}
        geolocation: {country, city, isp, etc}
        is_new_device: Bu cihazdan ilk giriş mi?
        previous_sessions_count: Kullanıcının önceki oturum sayısı
    
    Returns:
        bool: Email gönderildi mi?
    """
    try:
        from backend.services.device_detection_service import get_device_name
        from backend.services.geolocation_service import format_location_display
        
        unsubscribe_footer = get_unsubscribe_footer_html(user_id)
        
        # ===== İKON VE LABEL AYARLA =====
        device_type = device_info.get('device_type', 'unknown') if device_info else 'unknown'
        browser = device_info.get('browser', 'Bilinmeyen') if device_info else 'Bilinmeyen'
        os = device_info.get('os', 'Bilinmeyen') if device_info else 'Bilinmeyen'
        
        platform_icon = {
            'phone': '📱',
            'tablet': '📲',
            'desktop': '🖥️',
            'unknown': '💻'
        }.get(device_type, '💻')
        
        country = geolocation.get('country', 'Bilinmiyor') if geolocation else 'Bilinmiyor'
        city = geolocation.get('city', '') if geolocation else ''
        isp = geolocation.get('isp', '') if geolocation else ''
        is_vpn = geolocation.get('is_vpn', False) if geolocation else False
        
        location_display = format_location_display(geolocation) if geolocation else location or 'Bilinmiyor'
        
        # Maskelenmiş IP (güvenlik için)
        ip_parts = ip_address.split('.')
        if len(ip_parts) == 4:
            masked_ip = f"{ip_parts[0]}.{ip_parts[1]}.***.**"
        else:
            masked_ip = ip_address[-12:] if len(ip_address) > 12 else ip_address
        
        login_time = format_turkish_date(datetime.now(timezone.utc))
        
        # ===== DURUM METNI =====
        if is_new_device and previous_sessions_count > 0:
            device_status = "🆕 <strong style='color: #e74c3c;'>YENİ CİHAZ</strong>"
            device_desc = "Hesabınıza bu cihazdan ilk kez giriş yapıldı"
        elif is_new_device:
            device_status = "🆕 <strong style='color: #e74c3c;'>İLK GİRİŞ</strong>"
            device_desc = "Bu hesaba ilk kez giriş yapıldı"
        else:
            device_status = "✓ Tanıdık Cihaz"
            device_desc = f"Bu cihazdan daha önce {previous_sessions_count} kez giriş yapılmıştır"
        
        # VPN uyarısı
        vpn_warning = ""
        if is_vpn:
            vpn_warning = """
            <div style="background: #ffe6e6; border-left: 4px solid #e74c3c; border-radius: 8px; padding: 15px; margin: 15px 0; font-size: 0.9rem; color: #c0392b;">
                <strong>🔍 VPN/Proxy Algılandı:</strong> Bu giriş bir VPN veya proxy üzerinden yapılmış olabilir.
            </div>
            """
        
        # ===== DINAMIK URL'LER (Client Type'a göre) =====
        if client_type == 'quran_api':
            # quran_api (React frontend)
            devices_url = "https://api.fikirogrencitoplulugu.org.tr/profil/cihazlar"
            security_url = "https://api.fikirogrencitoplulugu.org.tr/profil/guvenlik"
        elif client_type == 'mobile' or client_type == 'web':
            # Mobile app veya web dashboard
            devices_url = "https://fikirogrencitoplulugu.org.tr/profil/cihazlar"
            security_url = "https://fikirogrencitoplulugu.org.tr/profil/guvenlik"
        else:
            # Varsayılan: quran_api
            devices_url = "https://api.fikirogrencitoplulugu.org.tr/profil/cihazlar"
            security_url = "https://api.fikirogrencitoplulugu.org.tr/profil/guvenlik"
        
        subject = f"🔐 Yeni Cihaz Girişi — {device_name or 'Bilinmeyen Cihaz'}"
        
        html_content = f"""
        <!DOCTYPE html>
        <html lang="tr">
            <head>
                <meta charset="UTF-8">
                <meta name="viewport" content="width=device-width, initial-scale=1.0">
                <title>Yeni Cihaz Girişi Bildirimi</title>
            </head>
            <body style="margin: 0; padding: 0; font-family: -apple-system, BlinkMacSystemFont, 'Segoe UI', Roboto, 'Helvetica Neue', Arial, sans-serif; background-color: #f5f7fa; line-height: 1.6;">
                <div style="max-width: 680px; margin: 20px auto; background: white; border-radius: 12px; overflow: hidden; box-shadow: 0 2px 8px rgba(0,0,0,0.08);">

                    <!-- Header -->
                    <div style="background: linear-gradient(135deg, #e74c3c 0%, #c0392b 100%); padding: 40px 30px; text-align: center; color: white;">
                        <div style="font-size: 3rem; margin-bottom: 10px;">🔐</div>
                        <h1 style="margin: 0 0 8px 0; font-size: 24px; font-weight: 700;">Yeni Cihaz Girişi</h1>
                        <p style="margin: 0; font-size: 14px; opacity: 0.95;">
                            Hesabınıza yeni bir cihazdan giriş yapıldı. Lütfen ayrıntıları kontrol edin.
                        </p>
                    </div>

                    <!-- Main Content -->
                    <div style="padding: 30px;">
                        
                        <!-- Greeting -->
                        <p style="margin: 0 0 25px 0; font-size: 15px; color: #2c3e50;">
                            Merhaba <strong>{user_name}</strong>,
                        </p>

                        <!-- Device Status Banner -->
                        <div style="background: linear-gradient(135deg, #f8f9fa 0%, #e9ecef 100%); border-left: 4px solid #3498db; border-radius: 8px; padding: 20px; margin: 0 0 25px 0;">
                            <div style="margin: 0 0 8px 0; font-size: 16px;">
                                {device_status}
                            </div>
                            <div style="color: #555; font-size: 13px;">
                                {device_desc}
                            </div>
                        </div>

                        <!-- Device Details Card -->
                        <div style="background: #f8f9fa; border: 1px solid #e9ecef; border-radius: 10px; padding: 0; margin: 0 0 20px 0; overflow: hidden;">
                            <div style="background: #e9ecef; padding: 15px 20px; font-weight: 600; color: #2c3e50; font-size: 13px; text-transform: uppercase; letter-spacing: 0.5px;">
                                📊 CİHAZ BİLGİLERİ
                            </div>
                            <div style="padding: 20px;">
                                <table style="width: 100%; border-collapse: collapse;">
                                    <!-- Device Type -->
                                    <tr>
                                        <td style="padding: 12px 0; color: #7f8c8d; font-size: 13px; width: 35%; font-weight: 500;">
                                            {platform_icon} Cihaz Tipi
                                        </td>
                                        <td style="padding: 12px 0; color: #2c3e50; font-size: 14px; font-weight: 600;">
                                            {device_type.upper() if device_type != 'unknown' else 'Bilinmeyen'}
                                        </td>
                                    </tr>
                                    
                                    <!-- Browser & Version -->
                                    <tr>
                                        <td style="padding: 12px 0; color: #7f8c8d; font-size: 13px; border-top: 1px solid #ecf0f1; font-weight: 500;">
                                            🌐 Tarayıcı
                                        </td>
                                        <td style="padding: 12px 0; color: #2c3e50; font-size: 14px; font-weight: 600; border-top: 1px solid #ecf0f1;">
                                            {browser}
                                            {device_info.get('browser_version', '') and f" v{device_info.get('browser_version')}"}
                                        </td>
                                    </tr>
                                    
                                    <!-- OS -->
                                    <tr>
                                        <td style="padding: 12px 0; color: #7f8c8d; font-size: 13px; border-top: 1px solid #ecf0f1; font-weight: 500;">
                                            ⚙️ İşletim Sistemi
                                        </td>
                                        <td style="padding: 12px 0; color: #2c3e50; font-size: 14px; font-weight: 600; border-top: 1px solid #ecf0f1;">
                                            {os}
                                            {device_info.get('os_version', '') and f" {device_info.get('os_version')}"}
                                        </td>
                                    </tr>
                                    
                                    <!-- Full Device Name -->
                                    <tr>
                                        <td style="padding: 12px 0; color: #7f8c8d; font-size: 13px; border-top: 1px solid #ecf0f1; font-weight: 500;">
                                            💻 Tam Ad
                                        </td>
                                        <td style="padding: 12px 0; color: #2c3e50; font-size: 13px; font-weight: 500; border-top: 1px solid #ecf0f1; word-break: break-word;">
                                            {device_name or 'Bilinmeyen Cihaz'}
                                        </td>
                                    </tr>
                                </table>
                            </div>
                        </div>

                        <!-- Network Details Card -->
                        <div style="background: #f8f9fa; border: 1px solid #e9ecef; border-radius: 10px; padding: 0; margin: 0 0 20px 0; overflow: hidden;">
                            <div style="background: #e9ecef; padding: 15px 20px; font-weight: 600; color: #2c3e50; font-size: 13px; text-transform: uppercase; letter-spacing: 0.5px;">
                                🌍 AĞ BİLGİLERİ
                            </div>
                            <div style="padding: 20px;">
                                <table style="width: 100%; border-collapse: collapse;">
                                    <!-- IP -->
                                    <tr>
                                        <td style="padding: 12px 0; color: #7f8c8d; font-size: 13px; width: 35%; font-weight: 500;">
                                            🔢 IP Adresi
                                        </td>
                                        <td style="padding: 12px 0; color: #2c3e50; font-size: 14px; font-weight: 600; font-family: 'Courier New', monospace;">
                                            {masked_ip}
                                        </td>
                                    </tr>
                                    
                                    <!-- Location -->
                                    <tr>
                                        <td style="padding: 12px 0; color: #7f8c8d; font-size: 13px; border-top: 1px solid #ecf0f1; font-weight: 500;">
                                            📍 Konum
                                        </td>
                                        <td style="padding: 12px 0; color: #2c3e50; font-size: 14px; font-weight: 600; border-top: 1px solid #ecf0f1;">
                                            {location_display}
                                        </td>
                                    </tr>
                                    
                                    <!-- ISP (if available) -->
                                    {f'<tr><td style="padding: 12px 0; color: #7f8c8d; font-size: 13px; border-top: 1px solid #ecf0f1; font-weight: 500;">📡 İnternet Sağlayıcı</td><td style="padding: 12px 0; color: #2c3e50; font-size: 14px; font-weight: 600; border-top: 1px solid #ecf0f1;">{isp}</td></tr>' if isp else ''}
                                    
                                    <!-- Time -->
                                    <tr>
                                        <td style="padding: 12px 0; color: #7f8c8d; font-size: 13px; border-top: 1px solid #ecf0f1; font-weight: 500;">
                                            🕐 Saat
                                        </td>
                                        <td style="padding: 12px 0; color: #2c3e50; font-size: 14px; font-weight: 600; border-top: 1px solid #ecf0f1;">
                                            {login_time}
                                        </td>
                                    </tr>
                                </table>
                            </div>
                        </div>

                        {vpn_warning}

                        <!-- Security Alert -->
                        <div style="background: #fef5e7; border-left: 4px solid #f39c12; border-radius: 8px; padding: 20px; margin: 20px 0;">
                            <h4 style="margin: 0 0 10px 0; color: #d68910; font-size: 14px; font-weight: 600;">
                                ⚠️ Bu siz değilseniz
                            </h4>
                            <p style="margin: 0 0 8px 0; color: #7d6608; font-size: 13px; line-height: 1.6;">
                                Eğer bu giriş size ait değilse, lütfen derhal bu adımları izleyin:
                            </p>
                            <ol style="margin: 8px 0 0 0; padding-left: 20px; color: #7d6608; font-size: 13px;">
                                <li style="margin: 5px 0;">Şifrenizi hemen değiştirin</li>
                                <li style="margin: 5px 0;">Hesap ayarlarından "Cihazlar & Oturumlar" bölümünü kontrol edin</li>
                                <li style="margin: 5px 0;">Tanınmadığını düşündüğünüz cihazları çıkış yapın</li>
                                <li style="margin: 5px 0;">Bundan sonra benzer girişler için iki adımlı doğrulamayı etkinleştirin</li>
                            </ol>
                        </div>

                        <!-- Action Buttons -->
                        <div style="margin: 25px 0; text-align: center;">
                            <table style="width: 100%; border-collapse: collapse;">
                                <tr>
                                    <td style="padding: 0 5px; width: 50%;">
                                        <a href="{devices_url}" style="display: inline-block; padding: 12px 24px; background: linear-gradient(135deg, #667eea 0%, #764ba2 100%); color: white; text-decoration: none; border-radius: 6px; font-weight: 600; font-size: 14px;">
                                            Cihazları Yönet
                                        </a>
                                    </td>
                                    <td style="padding: 0 5px; width: 50%;">
                                        <a href="{security_url}" style="display: inline-block; padding: 12px 24px; background: #95a5a6; color: white; text-decoration: none; border-radius: 6px; font-weight: 600; font-size: 14px;">
                                            Güvenlik Ayarları
                                        </a>
                                    </td>
                                </tr>
                            </table>
                        </div>

                        <!-- Contact Info -->
                        <div style="margin-top: 30px; padding-top: 20px; border-top: 2px solid #ecf0f1;">
                            <p style="margin: 0; font-size: 12px; color: #888;">
                                <strong>Sorularınız mı var?</strong><br>
                                📧 <a href="mailto:support@fikirogrencitoplulugu.org.tr" style="color: #667eea; text-decoration: none;">support@fikirogrencitoplulugu.org.tr</a><br>
                                💬 <a href="https://fikirogrencitoplulugu.org.tr/help" style="color: #667eea; text-decoration: none;">Yardım Merkezi</a>
                            </p>
                        </div>
                    </div>

                    <!-- Footer -->
                    <div style="background: linear-gradient(to right, #2c3e50, #34495e); padding: 25px 30px; text-align: center;">
                        <p style="margin: 0 0 8px 0; font-size: 12px; color: #ecf0f1; font-weight: 500;">
                            © 2024-2025 FİKİR Öğrenci Topluluğu
                        </p>
                        <p style="margin: 0 0 12px 0; font-size: 11px; color: #95a5a6;">
                            "Bilim ve imanın ışığıyla eğitim"
                        </p>
                        {unsubscribe_footer}
                    </div>
                </div>
            </body>
        </html>
        """

        success = send_email_via_smtp(user_email, subject, html_content, user_id=user_id)
        
        if success:
            logger.info(f"✅ New device login email gönderildi: {user_email} → {device_name}")
        else:
            logger.warning(f"⚠️ New device login email gönderilemedi: {user_email}")
        
        return success
        
    except Exception as e:
        logger.error(f"❌ New device login email gönderme hatası: {e}")
        import traceback
        logger.error(traceback.format_exc())
        return False


def send_mass_incident_email(title: str, message: str, incident_type: str = 'info') -> dict:
    """Tüm kullanıcılara olay (incident) bildirimi gönder"""
    try:
        from ..models.user import User
        from ..extensions import db
        
        # Sadece API hizmetine kayıtlı (API anahtarı olan) kullanıcıları filtrele
        users = User.query.filter(
            User.is_active == True,
            User.email_notifications_enabled == True,
            User.api_key.isnot(None)
        ).all()
        if not users:
            return {"success": True, "sent_count": 0}

        subject = f"⚠️ BİLDİRİM: {title}"
        sent_count = 0
        for user in users:
            try:
                unsubscribe_footer = get_unsubscribe_footer_html(user.id)
                html_content = f"<h2>{title}</h2><p>{message}</p>{unsubscribe_footer}"
                if send_email_via_smtp(user.email, subject, html_content, user.id):
                    sent_count += 1
            except: pass

        return {"success": True, "sent_count": sent_count, "total_users": len(users)}
    except Exception as e:
        logger.error(f"❌ Mass incident email gönderme hatası: {e}")
        return {"success": False, "error": str(e)}

def send_rate_limit_notification_email(user_email: str, username: str, user_id: int, new_limit_min: int, new_limit_hour: int, reason: str) -> bool:
    """Rate limit artışı bildirimi emaili gönder (Theme: FİKİR Official)"""
    try:
        unsubscribe_footer = get_unsubscribe_footer_html(user_id)
        base_url = _get_public_base_url()
        profile_url = f"{base_url}/profile"
        
        subject = "🚀 FİKİR Quran API - Limitleriniz Artırıldı!"
        
        html_content = f"""
        <!DOCTYPE html>
        <html>
        <head>
            <meta charset="UTF-8">
            <meta name="viewport" content="width=device-width, initial-scale=1.0">
        </head>
        <body style="margin: 0; padding: 0; font-family: 'Segoe UI', Tahoma, Geneva, Verdana, sans-serif; background-color: #f9f7f2;">
            <div style="max-width: 600px; margin: 40px auto; background-color: #ffffff; border: 1px solid #e0d6c2; border-radius: 8px; overflow: hidden; box-shadow: 0 4px 15px rgba(0,0,0,0.05);">
                <div style="height: 8px; background: linear-gradient(90deg, #b93a3a, #d4af37, #b93a3a);"></div>
                <div style="padding: 40px;">
                    <div style="text-align: center; margin-bottom: 30px;">
                        <h2 style="color: #b93a3a; margin: 0; font-size: 26px; font-weight: normal; border-bottom: 2px solid #f0e6d2; display: inline-block; padding-bottom: 10px;">
                            Limit Artırımı Bildirimi
                        </h2>
                    </div>
                    
                    <p style="color: #555; font-size: 16px; line-height: 1.6; text-align: center; margin-bottom: 20px;">
                        Tebrikler <strong>{username}</strong>!
                    </p>
                    
                    <p style="color: #555; font-size: 16px; line-height: 1.6; text-align: center;">
                        FİKİR Quran API kullanımınız ve topluluğumuza katkılarınız sayesinde kullanım limitleriniz yükseltilmiştir.
                    </p>
                    
                    <div style="background: #fdfaf3; border: 1px solid #f0e6d2; padding: 25px; border-radius: 12px; margin: 30px 0;">
                        <p style="margin: 0 0 10px 0; color: #b93a3a; font-weight: bold; font-size: 14px; text-transform: uppercase; letter-spacing: 1px;">Yeni Limitleriniz:</p>
                        <div style="display: flex; flex-direction: column; gap: 10px;">
                            <p style="margin: 5px 0; color: #444; font-size: 15px;">
                                <span style="color: #d4af37;">⚡</span> <strong>Dakikalık:</strong> {new_limit_min} istek
                            </p>
                            <p style="margin: 5px 0; color: #444; font-size: 15px;">
                                <span style="color: #d4af37;">📅</span> <strong>Saatlik:</strong> {new_limit_hour if new_limit_hour > 0 else 'Sınırsız'} istek
                            </p>
                            <p style="margin: 5px 0; color: #444; font-size: 15px;">
                                <span style="color: #d4af37;">ℹ️</span> <strong>Neden:</strong> {reason}
                            </p>
                        </div>
                    </div>

                    <div style="text-align: center; margin: 35px 0;">
                        <a href="{profile_url}" style="background-color: #b93a3a; color: #ffffff; padding: 14px 30px; text-decoration: none; border-radius: 50px; font-size: 16px; font-weight: bold; border: 1px solid #b93a3a; display: inline-block;">
                            Profili Görüntüle
                        </a>
                    </div>

                    <p style="color: #777; font-size: 14px; text-align: center; font-style: italic;">
                        Limitleriniz profil sayfanızdaki API kullanımı bölümünde her zaman güncel olarak takip edilebilir.
                    </p>

                    <div style="border-top: 1px solid #eee; margin-top: 30px; padding-top: 20px; text-align: center;">
                        <p style="font-size: 12px; color: #999;">
                            Fikir Öğrenci Topluluğu © 2024-2025
                        </p>
                        {unsubscribe_footer}
                    </div>
                </div>
            </div>
        </body>
        </html>
        """
        
        return send_email_via_smtp(user_email, subject, html_content, user_id)
    except Exception as e:
        logger.error(f"❌ Rate limit email gönderme hatası: {e}")
        return False