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
from backend.services.mail_brand import DOLUNAY, FIKIR, current_brand, get_sender_name, get_site_url, uses_brand
from backend.utils.helpers import format_turkish_date
from backend.models.event import ActivityParticipant
from backend.services.email_templates import (
    email_bullet_list,
    email_callout,
    email_code_box,
    email_feature_list,
    email_key_value_table,
    email_paragraph,
    email_quote_box,
    render_email_layout,
)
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
    text = re.sub(r'<style[^>]*>.*?</style>', '', text, flags=re.IGNORECASE | re.DOTALL)
    text = re.sub(r'<head[^>]*>.*?</head>', '', text, flags=re.IGNORECASE | re.DOTALL)
    text = re.sub(r'<div[^>]*data-preheader="true"[^>]*>.*?</div>', '', text, flags=re.IGNORECASE | re.DOTALL)
    text = re.sub(r'<td[^>]*data-plain-ignore="true"[^>]*>.*?</td>', '', text, flags=re.IGNORECASE | re.DOTALL)
    text = re.sub(r'<!--.*?-->', '', text, flags=re.DOTALL)
    text = re.sub(r'<br\s*/?>', '\n', text, flags=re.IGNORECASE)
    text = re.sub(r'</(?:p|div|tr|li|h[1-6])>', '\n', text, flags=re.IGNORECASE)
    text = re.sub(r'</td>\s*<td[^>]*>', ' ', text, flags=re.IGNORECASE)
    text = re.sub(r'<a[^>]+href=["\']([^"\']+)["\'][^>]*>(.*?)</a>', r'\2 (\1)', text, flags=re.IGNORECASE | re.DOTALL)
    text = re.sub(r'<[^>]+>', '', text)
    text = unescape(text)
    text = text.replace('\u200c', '').replace('\xa0', ' ')
    text = '\n'.join(line.strip() for line in text.split('\n'))
    text = re.sub(r'\n{3,}', '\n\n', text)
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


def _send_email_via_resend(
    to_email: str,
    subject: str,
    html_content: str,
    plain_text: str,
    sender_name: str,
    reply_to: str = None,
    inline_images: dict = None,
    user_id: int = None,
) -> bool:
    """
    Resend ile kendi alan adımızdan gönderir (HTTPS, Render'da SMTP kapıları kapalı olsa da çalışır).
    RESEND_API_KEY: yalnızca gönderme izni olan anahtar.
    RESEND_FROM_ADDRESS: Resend'de doğrulanmış alan adındaki gönderen adresi.
    """
    api_key = (os.environ.get("RESEND_API_KEY") or "").strip()
    if not api_key:
        return False

    from_address = (os.environ.get("RESEND_FROM_ADDRESS") or "destek@dolunaydigital.com").strip()
    payload = {
        "from": f"{sender_name} <{from_address}>",
        "to": [to_email],
        "subject": subject,
        "html": html_content,
        "text": plain_text or " ",
    }
    if reply_to:
        payload["reply_to"] = reply_to
    unsubscribe_url = get_unsubscribe_url(user_id)
    if unsubscribe_url:
        payload["headers"] = {"List-Unsubscribe": f"<{unsubscribe_url}>"}
    if inline_images:
        payload["attachments"] = [
            {
                "content": base64.b64encode(image_data).decode("ascii"),
                "filename": f"{cid}.{(mime_type or 'image/jpeg').split('/')[-1]}",
                "content_type": mime_type or "image/jpeg",
                "content_id": cid,
            }
            for cid, (image_data, mime_type) in inline_images.items()
        ]

    # Aynı kimlikle yinelenen istek ikinci kez posta göndermez; bağlantı koparsa güvenle tekrar denenir
    headers = {"Authorization": f"Bearer {api_key}", "Idempotency-Key": str(uuid.uuid4())}
    error = None
    for _ in range(2):
        try:
            resp = requests.post("https://api.resend.com/emails", json=payload, headers=headers, timeout=15)
        except requests.RequestException as e:
            error = type(e).__name__
            continue
        if resp.ok:
            log_mail('SUCCESS', 'Email Resend üzerinden gönderildi', {"email": to_email})
            return True
        error = f"HTTP {resp.status_code}: {(resp.text or '')[:300]}"
        if resp.status_code < 500:
            break

    log_mail('ERROR', 'Resend gönderemedi', {"email": to_email, "error": error})
    return False

def send_email_via_smtp(to_email: str, subject: str, html_content: str, user_id: int = None, inline_images: dict = None) -> bool:
    """
    E-posta gönder:
    - `RESEND_API_KEY` tanımlıysa önce Resend ile kendi alan adımızdan; olmazsa aşağıdaki yolla.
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

    sender_name = get_sender_name()
    reply_to = (os.environ.get("MAIL_REPLY_TO") or "").strip() or None

    # ── Kendi alan adımız (Resend) ──
    if (os.environ.get("RESEND_API_KEY") or "").strip():
        if _send_email_via_resend(
            to_email=to_email,
            subject=subject,
            html_content=html_content,
            plain_text=_html_to_plain_text(html_content),
            sender_name=sender_name,
            reply_to=reply_to,
            inline_images=inline_images,
            user_id=user_id,
        ):
            return True

    # ── Render Free / $0 HTTPS Mail Bridge (Google Apps Script) ──
    if (os.environ.get("GAS_MAIL_WEBHOOK_URL") or "").strip():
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
        sender_name = "Dolunay Digital"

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
            unsub_url = f"{_get_public_base_url()}/api/unsubscribe?token={unsub_token}"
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


def get_portal_url() -> str:
    """Kullanıcının gördüğü site. E-postalardaki sayfa bağlantıları buraya gider."""
    return (os.environ.get("PORTAL_URL") or "https://api.dolunaydigital.com").strip().rstrip("/")

def _get_public_base_url() -> str:
    """
    Bu sunucunun adresi. Yalnızca doğrudan API'ye giden bağlantılarda (abonelikten çıkma gibi)
    kullanılır; kullanıcının açacağı sayfalar için get_portal_url() kullanın.
    """
    return (
        os.environ.get("RENDER_EXTERNAL_URL")
        or os.environ.get("FRONTEND_URL")
        or "https://backend-ayqe.onrender.com"
    ).strip().rstrip("/")


def student_site_action(label: str, path: str = ""):
    """
    Öğrenci sitesine giden düğme. STUDENT_SITE_URL tanımlı değilse None döner ve düğme
    gösterilmez: site yayında değilken kullanıcıyı açılmayan bir sayfaya göndermeyiz.
    """
    base = (os.environ.get("STUDENT_SITE_URL") or "").strip().rstrip("/")
    return (label, f"{base}{path}") if base else None


def get_unsubscribe_url(user_id: int = None) -> str:
    """Kullanıcı için tek tıkla abonelikten çıkma URL'si oluştur"""
    if not user_id:
        return ""
    token = generate_unsubscribe_token(user_id)
    return f"{_get_public_base_url()}/api/unsubscribe?token={token}"


def get_unsubscribe_footer_html(user_id: int = None) -> str:
    """Email için minimal unsubscribe footer HTML'i oluştur (geriye dönük uyumluluk)"""
    unsubscribe_url = get_unsubscribe_url(user_id)
    if unsubscribe_url:
        return (
            '<div style="margin-top:20px;">'
            '<p style="margin:0;font-size:13px;color:#666663;">'
            'Bu bildirimleri almak istemiyorsanız '
            f'<a href="{unsubscribe_url}" style="color:#666663;text-decoration:underline;">bildirimlerden çıkabilirsiniz</a>.'
            '</p></div>'
        )
    return ""


@uses_brand(FIKIR)
def send_welcome_email(user_email: str, user_name: str, user_id: int) -> bool:
    """Yeni üyeye hoş geldin emaili gönder"""
    try:
        subject = "FİKİR Öğrenci Topluluğu'na hoş geldiniz"
        html_content = render_email_layout(
            title="Hoş geldiniz",
            subtitle="FİKİR Öğrenci Topluluğu hesabınız oluşturuldu.",
            preheader="FİKİR Öğrenci Topluluğu'na katıldığınız için teşekkür ederiz.",
            badge="Yeni üyelik",
            badge_tone="brand",
            body_blocks=[
                email_paragraph(f"Merhaba {user_name},"),
                email_paragraph(
                    "FİKİR Öğrenci Topluluğu'na katıldığınız için teşekkür ederiz. "
                    "Bilim, kültür ve sosyal sorumluluk çalışmalarımızı artık tek yerden takip edebilirsiniz."
                ),
                email_feature_list([
                    ("Etkinliklere katılın", "Seminer, atölye ve söyleşilere doğrudan kayıt olun."),
                    ("Projelerde yer alın", "Gönüllülük, ilim ve teknoloji ekiplerine dahil olun."),
                    ("Profilinizi tamamlayın", "İlgi alanlarınızı belirleyerek size uygun duyuruları alın."),
                ]),
            ],
            primary_action=("Hesabımı aç", f"{get_site_url()}/profile"),
            support_email="info@fikirogrencitoplulugu.org.tr",
            unsubscribe_url=get_unsubscribe_url(user_id),
        )
        return send_email_via_smtp(user_email, subject, html_content, user_id=user_id)
    except Exception as e:
        logger.error(f"❌ Welcome email gönderme hatası: {e}")
        return False


@uses_brand(FIKIR)
def send_activity_approved_email(participant_email: str, participant_name: str, activity_title: str, activity_date: str, activity_location: str, user_id: int) -> bool:
    """Etkinlik onay emaili gönder"""
    try:
        subject = f"Etkinlik kaydınız onaylandı: {activity_title}"
        html_content = render_email_layout(
            title="Etkinlik kaydınız onaylandı",
            subtitle=activity_title,
            preheader=f"{activity_title} etkinliğine katılım başvurunuz onaylandı.",
            badge="Onaylandı",
            badge_tone="brand",
            body_blocks=[
                email_paragraph(f"Merhaba {participant_name},"),
                email_paragraph(
                    f"{activity_title} etkinliğine katılım başvurunuz onaylandı. "
                    "Etkinlik detaylarını aşağıda bulabilirsiniz."
                ),
                email_key_value_table([
                    ("Etkinlik", activity_title),
                    ("Tarih ve saat", activity_date),
                    ("Konum", activity_location),
                ]),
                email_bullet_list(
                    [
                        "Etkinliğe zamanında gelmenizi rica ederiz.",
                        "Katılamayacak olursanız kontenjanın açılması için önceden bilgi verin.",
                    ],
                    title="Hatırlatma",
                ),
            ],
            primary_action=student_site_action("Etkinliklerimi görüntüle", "/activities"),
            support_email="info@fikirogrencitoplulugu.org.tr",
            unsubscribe_url=get_unsubscribe_url(user_id),
        )
        return send_email_via_smtp(participant_email, subject, html_content, user_id=user_id)
    except Exception as e:
        logger.error(f"❌ Activity approved email gönderme hatası: {e}")
        return False


@uses_brand(FIKIR)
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
                    subject = f"Hatırlatma: {activity.title} yarın başlıyor"

                    blocks = [
                        email_paragraph(f"Merhaba {participant.name},"),
                        email_paragraph(
                            f"Kayıt olduğunuz {activity.title} etkinliği yarın gerçekleşecektir."
                        ),
                        email_key_value_table([
                            ("Etkinlik", activity.title),
                            ("Tarih ve saat", formatted_date),
                            ("Konum", activity.location),
                            ("Katılım durumu", "Onaylandı"),
                        ]),
                    ]
                    if getattr(activity, 'description', None):
                        blocks.append(email_quote_box(activity.description, label="Etkinlik açıklaması"))
                    blocks.append(
                        email_callout(
                            "Son dakika katılamayacaksanız, kontenjanın başka bir üyeye açılabilmesi için yönetim ekibine bilgi verin.",
                            title="Katılamayacak mısınız?",
                            tone="warning",
                        )
                    )

                    html_content = render_email_layout(
                        title="Etkinliğiniz yarın",
                        subtitle=activity.title,
                        preheader=f"{activity.title} etkinliğine 24 saat kaldı.",
                        badge="Hatırlatma",
                        badge_tone="warning",
                        body_blocks=blocks,
                        footer_note="Bu e-posta katıldığınız etkinlik için otomatik olarak gönderilmiştir.",
                    )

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
        subject = f"{current_brand().name} doğrulama kodunuz: {code}"
        html_content = render_email_layout(
            title="E-posta adresinizi doğrulayın",
            preheader=f"Doğrulama kodunuz: {code} (24 saat geçerlidir)",
            badge="Doğrulama",
            badge_tone="brand",
            body_blocks=[
                email_paragraph("Merhaba,"),
                email_paragraph(
                    f"{current_brand().name} hesabınızı aktifleştirmek için aşağıdaki 6 haneli kodu doğrulama ekranına girin."
                ),
                email_code_box(code, label="Doğrulama kodu", expiry_text="Bu kod 24 saat boyunca geçerlidir."),
            ],
            footer_note="Bu kodu kimseyle paylaşmayın. Kayıt işlemini siz yapmadıysanız bu e-postayı görmezden gelebilirsiniz.",
            support_email="destek@dolunaydigital.com",
        )
        return send_email_via_smtp(user_email, subject, html_content)
    except Exception as e:
        logger.error(f"❌ Verification email gönderme hatası: {e}")
        return False


def send_verification_link_email(user_email: str, token: str) -> bool:
    """Email doğrulama linki gönder"""
    try:
        frontend_url = _get_public_base_url()
        link = f"{frontend_url}/auth/verify-email?token={token}"

        subject = f"{current_brand().name} hesabınızı doğrulayın"
        html_content = render_email_layout(
            title="E-posta adresinizi doğrulayın",
            preheader=f"{current_brand().name} hesabınızı aktifleştirmek için bağlantıya tıklayın.",
            badge="Hesap onayı",
            badge_tone="brand",
            body_blocks=[
                email_paragraph("Merhaba,"),
                email_paragraph(
                    f"{current_brand().name} hesabınızı aktifleştirmek için aşağıdaki düğmeye dokunun. "
                    "Bağlantı 24 saat boyunca geçerlidir."
                ),
            ],
            primary_action=("Hesabımı doğrula", link),
            fallback_url=link,
            footer_note="Bu kaydı siz yapmadıysanız bu e-postayı güvenle görmezden gelebilirsiniz.",
            support_email="destek@dolunaydigital.com",
        )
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
            link = f"{get_portal_url()}/reset-password?token={token}"

        subject = f"{current_brand().name} şifre sıfırlama talebi"
        html_content = render_email_layout(
            title="Şifrenizi yenileyin",
            preheader=f"{current_brand().name} hesabınız için şifre sıfırlama bağlantısı.",
            badge="Güvenlik",
            badge_tone="neutral",
            body_blocks=[
                email_paragraph("Merhaba,"),
                email_paragraph(
                    "Hesabınız için bir şifre sıfırlama talebi aldık. Yeni şifrenizi belirlemek için aşağıdaki düğmeye dokunun. "
                    "Bağlantı 1 saat boyunca geçerlidir."
                ),
            ],
            primary_action=("Yeni şifre belirle", link),
            fallback_url=link,
            footer_note="Bu talebi siz oluşturmadıysanız bu e-postayı görmezden gelebilirsiniz; şifreniz değişmeyecektir.",
            support_email="destek@dolunaydigital.com",
        )
        return send_email_via_smtp(user_email, subject, html_content)
    except Exception as e:
        logger.error(f"❌ Password reset email gönderme hatası: {e}")
        return False


def send_password_change_verification_email(user_email: str, user_name: str, verification_code: str) -> bool:
    """Şifre değiştirme doğrulama kodu emaili gönder (critical - notification kontrolü yok)"""
    try:
        subject = f"{current_brand().name} şifre değiştirme kodu: {verification_code}"
        html_content = render_email_layout(
            title="Şifre değiştirme doğrulaması",
            preheader=f"Şifre değiştirme kodunuz: {verification_code} (5 dakika geçerlidir)",
            badge="Güvenlik",
            badge_tone="warning",
            body_blocks=[
                email_paragraph(f"Merhaba {user_name},"),
                email_paragraph(
                    "Hesabınızın şifresini değiştirmek için aşağıdaki doğrulama kodunu girin."
                ),
                email_code_box(
                    verification_code,
                    label="Doğrulama kodu",
                    expiry_text="Bu kod 5 dakika boyunca geçerlidir.",
                ),
                email_callout(
                    "Bu kodu kimseyle paylaşmayın. İşlemi siz başlatmadıysanız hesabınızın güvenliğini hemen kontrol edin.",
                    title="Güvenlik notu",
                    tone="warning",
                ),
            ],
            footer_note="Bu talebi siz yapmadıysanız bu e-postayı görmezden gelebilirsiniz.",
            support_email="destek@dolunaydigital.com",
        )
        return send_email_via_smtp(user_email, subject, html_content)
    except Exception as e:
        logger.error(f"❌ Password change verification email gönderme hatası: {e}")
        return False


@uses_brand(FIKIR)
def send_activity_postponed_email(email: str, name: str, activity_title: str, reason: str, old_date: str, old_time: str, new_date: str, new_time: str, location: str, user_id: int = None) -> bool:
    """Etkinlik ertelendiğinde email gönder"""
    try:
        subject = f"Etkinlik tarih değişikliği: {activity_title}"
        blocks = [
            email_paragraph(f"Merhaba {name},"),
            email_paragraph(
                f"{activity_title} etkinliği yeni bir tarihe ertelenmiştir. Güncel bilgileri aşağıda bulabilirsiniz."
            ),
            email_key_value_table(
                [
                    ("Yeni tarih", new_date),
                    ("Yeni saat", new_time),
                    ("Konum", location),
                ],
                section_title="Güncel program",
                tone="brand",
            ),
            email_key_value_table(
                [
                    ("Önceki tarih", old_date),
                    ("Önceki saat", old_time),
                ],
                section_title="Önceki program",
                strike_values=True,
            ),
        ]
        if reason:
            blocks.append(email_quote_box(reason, label="Erteleme gerekçesi"))

        html_content = render_email_layout(
            title="Etkinlik tarihi güncellendi",
            subtitle=activity_title,
            preheader=f"{activity_title} yeni tarih: {new_date} {new_time}",
            badge="Ertelendi",
            badge_tone="warning",
            body_blocks=blocks,
            unsubscribe_url=get_unsubscribe_url(user_id),
        )
        return send_email_via_smtp(email, subject, html_content, user_id=user_id)
    except Exception as e:
        logger.error(f"❌ Activity postponed email gönderme hatası: {e}")
        import traceback
        logger.error(traceback.format_exc())
        return False


@uses_brand(FIKIR)
def send_activity_cancelled_email(email: str, name: str, activity_title: str, activity_date: str,
                                  activity_time: str, activity_location: str, cancel_reason: str,
                                  cancelled_by_name: str, user_id: int = None) -> bool:
    """İptal edilen etkinlik için email gönder"""
    try:
        subject = f"Etkinlik iptal edildi: {activity_title}"
        blocks = [
            email_paragraph(f"Merhaba {name},"),
            email_paragraph(
                f"Kayıtlı olduğunuz {activity_title} etkinliği yönetim tarafından iptal edilmiştir."
            ),
            email_key_value_table([
                ("Etkinlik", activity_title),
                ("Tarih", activity_date),
                ("Saat", activity_time),
                ("Konum", activity_location),
            ]),
        ]
        if cancel_reason:
            blocks.append(email_quote_box(cancel_reason, label="İptal gerekçesi"))
        blocks.append(
            email_callout(
                "Bu iptal mazeret olarak kaydedilmiştir; katılım puanınızı etkilemez ve herhangi bir yaptırım uygulanmaz.",
                title="Katılım puanınız etkilenmez",
                tone="brand",
            )
        )

        html_content = render_email_layout(
            title="Etkinlik iptal edildi",
            subtitle=activity_title,
            preheader=f"{activity_title} etkinliği iptal edildi.",
            badge="İptal edildi",
            badge_tone="danger",
            body_blocks=blocks,
            unsubscribe_url=get_unsubscribe_url(user_id),
        )
        return send_email_via_smtp(email, subject, html_content, user_id=user_id)
    except Exception as e:
        logger.error(f"❌ Activity cancelled email gönderme hatası: {e}")
        import traceback
        logger.error(traceback.format_exc())
        return False


@uses_brand(FIKIR)
def send_participant_removed_email(email: str, name: str, activity_title: str, reason: str, user_id: int = None) -> bool:
    """Katılımcı çıkarıldığında mazaretli email gönder"""
    try:
        islem_tarihi = format_turkish_date(datetime.now().date(), include_day=False) + f", {datetime.now().strftime('%H:%M')}"
        subject = f"Katılım güncellemesi: {activity_title}"

        blocks = [
            email_paragraph(f"Merhaba {name},"),
            email_paragraph(
                f"{activity_title} etkinliğine katılım kaydınız yönetim tarafından iptal edilmiştir."
            ),
        ]
        if reason:
            blocks.append(email_quote_box(reason, label="Gerekçe"))
        blocks.append(
            email_key_value_table([
                ("Etkinlik", activity_title),
                ("İşlem tarihi", islem_tarihi),
                ("Durum", "Katılım iptal edildi"),
            ])
        )

        html_content = render_email_layout(
            title="Etkinlik katılımınız iptal edildi",
            subtitle=activity_title,
            preheader=f"{activity_title} etkinliğindeki katılım kaydınız güncellendi.",
            badge="Güncelleme",
            badge_tone="warning",
            body_blocks=blocks,
            unsubscribe_url=get_unsubscribe_url(user_id),
        )
        return send_email_via_smtp(email, subject, html_content, user_id=user_id)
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
    device_info: dict = None,
    geolocation: dict = None,
    is_new_device: bool = True,
    previous_sessions_count: int = 0,
) -> bool:
    """Yeni cihaz girişi yapıldığında kullanıcıya detaylı bildirim emaili gönder"""
    try:
        from backend.services.geolocation_service import format_location_display

        safe_device_info = device_info or {}
        device_type = safe_device_info.get('device_type', 'unknown')
        browser = safe_device_info.get('browser', 'Bilinmeyen')
        browser_version = safe_device_info.get('browser_version', '')
        os_name = safe_device_info.get('os', 'Bilinmeyen')
        os_version = safe_device_info.get('os_version', '')

        device_type_labels = {
            'phone': 'Telefon',
            'tablet': 'Tablet',
            'desktop': 'Masaüstü',
            'unknown': 'Bilinmeyen',
        }
        device_type_label = device_type_labels.get(device_type, str(device_type))

        browser_display = f"{browser} v{browser_version}".strip() if browser_version else browser
        os_display = f"{os_name} {os_version}".strip() if os_version else os_name

        isp = geolocation.get('isp', '') if geolocation else ''
        is_vpn = geolocation.get('is_vpn', False) if geolocation else False
        location_display = format_location_display(geolocation) if geolocation else (location or 'Bilinmiyor')

        # Maskelenmiş IP (güvenlik için)
        ip_str = ip_address or ''
        ip_parts = ip_str.split('.')
        if len(ip_parts) == 4:
            masked_ip = f"{ip_parts[0]}.{ip_parts[1]}.***.**"
        else:
            masked_ip = ip_str[-12:] if len(ip_str) > 12 else (ip_str or 'Bilinmiyor')

        login_time = format_turkish_date(datetime.now(timezone.utc))

        if is_new_device and previous_sessions_count > 0:
            badge_text = "Yeni cihaz"
            badge_tone = "danger"
            status_desc = "Hesabınıza daha önce görülmemiş bir cihazdan giriş yapıldı."
        elif is_new_device:
            badge_text = "İlk giriş"
            badge_tone = "brand"
            status_desc = "Hesabınıza ilk kez giriş yapıldı."
        else:
            badge_text = "Oturum"
            badge_tone = "neutral"
            status_desc = f"Tanıdık bir cihazdan giriş yapıldı (önceki oturum: {previous_sessions_count})."

        subject = f"Yeni cihaz girişi: {device_name or 'Bilinmeyen cihaz'}"

        blocks = [
            email_paragraph(f"Merhaba {user_name},"),
            email_paragraph(status_desc),
            email_key_value_table(
                [
                    ("Cihaz", device_name or 'Bilinmeyen cihaz'),
                    ("Cihaz tipi", device_type_label),
                    ("Tarayıcı", browser_display),
                    ("İşletim sistemi", os_display),
                ],
                section_title="Cihaz bilgileri",
            ),
            email_key_value_table(
                [
                    ("IP adresi", masked_ip),
                    ("Konum", location_display),
                    ("Sağlayıcı", isp),
                    ("Tarih", login_time),
                ],
                section_title="Bağlantı bilgileri",
                mono_keys={"IP adresi"},
            ),
        ]

        if is_vpn:
            blocks.append(
                email_callout(
                    "Bu giriş bir VPN veya proxy bağlantısı üzerinden yapılmış olabilir.",
                    title="VPN veya proxy algılandı",
                    tone="danger",
                )
            )

        blocks.append(
            email_callout(
                "Bu giriş size ait değilse şifrenizi hemen değiştirin, tanımadığınız oturumları kapatın ve iki faktörlü doğrulamayı etkinleştirin.",
                title="Bu giriş size ait değil mi?",
                tone="warning",
            )
        )

        html_content = render_email_layout(
            title="Yeni cihaz girişi",
            subtitle=device_name or "Bilinmeyen cihaz",
            preheader=f"Hesabınıza {device_name or 'yeni bir cihaz'} üzerinden giriş yapıldı.",
            badge=badge_text,
            badge_tone=badge_tone,
            body_blocks=blocks,
            primary_action=("Cihazlarımı kontrol et", f"{get_site_url()}/profile"),
            support_email="destek@dolunaydigital.com",
            unsubscribe_url=get_unsubscribe_url(user_id),
        )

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


@uses_brand(DOLUNAY)
def send_mass_incident_email(title: str, message: str, incident_type: str = 'info') -> dict:
    """Tüm kullanıcılara olay (incident) bildirimi gönder"""
    try:
        from ..models.user import User

        # Sadece API hizmetine kayıtlı (API anahtarı olan) kullanıcıları filtrele
        users = User.query.filter(
            User.is_active == True,
            User.email_notifications_enabled == True,
            User.api_key.isnot(None)
        ).all()
        if not users:
            return {"success": True, "sent_count": 0}

        tone_map = {
            'info': ('Duyuru', 'brand'),
            'maintenance': ('Bakım', 'warning'),
            'warning': ('Uyarı', 'warning'),
            'degraded': ('Performans', 'warning'),
            'outage': ('Kesinti', 'danger'),
            'critical': ('Kritik', 'danger'),
            'error': ('Hata', 'danger'),
            'resolved': ('Çözüldü', 'brand'),
        }
        badge_label, badge_tone = tone_map.get((incident_type or 'info').lower(), ('Durum bildirimi', 'neutral'))

        subject = f"Dolunay Digital durum bildirimi: {title}"
        sent_count = 0
        for user in users:
            try:
                greeting = f"Merhaba {user.full_name or user.username}," if (user.full_name or user.username) else "Merhaba,"
                html_content = render_email_layout(
                    title=title,
                    preheader=message[:120] if message else title,
                    badge=badge_label,
                    badge_tone=badge_tone,
                    body_blocks=[
                        email_paragraph(greeting),
                        email_callout(message, tone=badge_tone),
                    ],
                    primary_action=("Durum sayfasını aç", f"{get_portal_url()}/status"),
                    support_email="destek@dolunaydigital.com",
                    unsubscribe_url=get_unsubscribe_url(user.id),
                )
                if send_email_via_smtp(user.email, subject, html_content, user.id):
                    sent_count += 1
            except Exception:
                pass

        return {"success": True, "sent_count": sent_count, "total_users": len(users)}
    except Exception as e:
        logger.error(f"❌ Mass incident email gönderme hatası: {e}")
        return {"success": False, "error": str(e)}


@uses_brand(DOLUNAY)
def send_rate_limit_notification_email(user_email: str, username: str, user_id: int, new_limit_min: int, new_limit_hour: int, reason: str) -> bool:
    """Rate limit artışı bildirimi emaili gönder"""
    try:
        profile_url = f"{get_portal_url()}/profile"

        subject = "Dolunay Digital API limitleriniz güncellendi"
        hour_display = f"{new_limit_hour} istek" if (new_limit_hour and new_limit_hour > 0) else "Sınırsız"

        html_content = render_email_layout(
            title="API limitleriniz artırıldı",
            subtitle="Dolunay Digital Kur'an API",
            preheader=f"Yeni limitiniz: dakikada {new_limit_min} istek.",
            badge="Limit artışı",
            badge_tone="brand",
            body_blocks=[
                email_paragraph(f"Merhaba {username},"),
                email_paragraph(
                    "API kullanımınız doğrultusunda hesabınıza tanımlı istek limitleri yükseltildi."
                ),
                email_key_value_table(
                    [
                        ("Dakikalık limit", f"{new_limit_min} istek"),
                        ("Saatlik limit", hour_display),
                        ("Gerekçe", reason),
                    ],
                    tone="brand",
                ),
            ],
            primary_action=("Profili görüntüle", profile_url),
            footer_note="Güncel kullanım ve limit bilgilerinizi profil sayfanızdaki API bölümünden takip edebilirsiniz.",
            unsubscribe_url=get_unsubscribe_url(user_id),
        )
        return send_email_via_smtp(user_email, subject, html_content, user_id)
    except Exception as e:
        logger.error(f"❌ Rate limit email gönderme hatası: {e}")
        return False
