# -*- coding: utf-8 -*-
"""
2FA (Two-Factor Authentication) Service
İki Faktörlü Doğrulama Servisi
"""
import logging
import random
import os
from datetime import datetime, timedelta, timezone
from typing import Optional, Dict, Tuple
from backend.services.email_service import send_email_via_smtp

logger = logging.getLogger(__name__)

import random
def generate_2fa_code() -> str:
    """6 haneli 2FA kodu oluştur"""
    return str(random.randint(100000, 999999))

# 2FA kodu için in-memory cache (Artık veritabanı kullanılıyor)
# two_factor_cache = {} # Deprecated


def store_2fa_code(user_id: int, code: str) -> None:
    """2FA kodu kaydet (5 dakika geçerli)"""
    from backend.models.user import TemporaryCode
    from backend.extensions import db
    
    # Eski varsa sil
    TemporaryCode.query.filter_by(identifier=str(user_id), type='2fa').delete()
    
    expiry = datetime.now(timezone.utc) + timedelta(minutes=5)
    new_code = TemporaryCode(
        identifier=str(user_id),
        code=code,
        type='2fa',
        expires_at=expiry
    )
    db.session.add(new_code)
    db.session.commit()
    
    logger.info(f'[2FA] Kod oluşturuldu - User: {user_id}, Süre: 5 dakika')


def verify_2fa_code(user_id: int, code: str) -> bool:
    """2FA kodunu doğrula"""
    from backend.models.user import TemporaryCode
    from backend.extensions import db
    
    # Veritabanından kodu bul
    cached = TemporaryCode.query.filter_by(identifier=str(user_id), type='2fa').first()
    
    if not cached:
        logger.warning(f'[2FA] Kod bulunamadı - User: {user_id}')
        return False
    
    if cached.is_expired():
        db.session.delete(cached)
        db.session.commit()
        logger.warning(f'[2FA] Kod süresi dolmuş - User: {user_id}')
        return False
    
    is_valid = cached.code == code.strip()
    
    if is_valid:
        db.session.delete(cached)
        db.session.commit()
        logger.info(f'[2FA] Kod doğrulandı - User: {user_id}')
    else:
        logger.warning(f'[2FA] Kod yanlış - User: {user_id}')
    
    return is_valid


def send_2fa_email(email: str, name: str, code: str) -> bool:
    """2FA email gönder"""
    from backend.services.email_templates import (
        email_callout,
        email_code_box,
        email_paragraph,
        render_email_layout,
    )
    from backend.services.mail_brand import current_brand

    logger.info(f'[2FA] Email gönderiliyor - {email}')

    html = render_email_layout(
        title='Giriş doğrulama kodunuz',
        preheader=f'İki faktörlü doğrulama kodunuz: {code} (5 dakika geçerlidir)',
        badge='Güvenlik',
        badge_tone='brand',
        body_blocks=[
            email_paragraph(f'Merhaba {name},'),
            email_paragraph('Hesabınıza giriş yapmak için aşağıdaki 6 haneli doğrulama kodunu kullanın.'),
            email_code_box(code, label='Doğrulama kodu', expiry_text='Bu kod 5 dakika boyunca geçerlidir.'),
            email_callout(
                'Bu kodu kimseyle paylaşmayın. Giriş denemesini siz başlatmadıysanız şifrenizi hemen değiştirin.',
                title='Güvenlik notu',
                tone='warning',
            ),
        ],
        footer_note='Giriş yapmaya çalışmadıysanız bu e-postayı görmezden gelebilirsiniz.',
        support_email='destek@dolunaydigital.com',
    )

    try:
        result = send_email_via_smtp(
            email,
            f'{current_brand().name} giriş doğrulama kodunuz: {code}',
            html
        )
        
        if result:
            logger.info(f'✅ [2FA] Email gönderildi - {email}')
            return True
        else:
            logger.error(f'❌ [2FA] Email gönderilemedi - {email}')
            return False
    except Exception as error:
        logger.error(f'❌ [2FA] Email hatası - {email}: {str(error)}')
        return False


def send_2fa_telegram(telegram_id: str, name: str, code: str, username: str = None, ip_address: str = None, device_name: str = None) -> bool:
    """2FA kodunu Telegram üzerinden gönder"""
    token = os.environ.get('TELEGRAM_BOT_TOKEN')
    if not token:
        logger.error("[2FA] Telegram Bot Token backend .env dosyasında tanımlı değil!")
        return False
        
    url = f"https://api.telegram.org/bot{token}/sendMessage"
    
    # Detaylı ve güvenli mesaj içeriği
    detail_lines = []
    if username:
        detail_lines.append(f"• *Kullanıcı Adı:* `@{username}`")
    if ip_address:
        detail_lines.append(f"• *IP Adresi:* `{ip_address}`")
    if device_name:
        detail_lines.append(f"• *Cihaz / Tarayıcı:* {device_name}")
    detail_lines.append(f"• *Geçerlilik Süresi:* `5 Dakika`")
        
    details_str = "\n".join(detail_lines)
    
    message_text = (
        f"*FİKİR KURAN PORTAL - İKİ FAKTÖRLÜ DOĞRULAMA*\n\n"
        f"*Tek Kullanımlık Güvenlik Kodunuz:*\n"
        f"`{code}`\n\n"
        f"*Talep Detayları:*\n"
        f"{details_str}\n\n"
        f"*Güvenlik Uyarısı:*\n"
        f"Eğer bu giriş denemesini siz yapmadıysanız lütfen bu kodu kimseyle paylaşmayınız ve derhal hesap şifrenizi yenileyiniz."
    )
    
    keyboard = {
        "inline_keyboard": [
            [
                {"text": "🛡️ Portala Git (Modal)", "web_app": {"url": "https://api.fikirogrencitoplulugu.org.tr/profile"}}
            ]
        ]
    }
    
    try:
        import requests
        payload = {
            "chat_id": telegram_id,
            "text": message_text,
            "parse_mode": "Markdown",
            "reply_markup": keyboard
        }
        res = requests.post(url, json=payload, timeout=5)
        if res.status_code == 200:
            logger.info(f"✅ [2FA] Telegram mesajı gönderildi: {telegram_id}")
            return True
        else:
            logger.error(f"❌ [2FA] Telegram mesajı gönderilemedi: {res.status_code} - {res.text}")
            return False
    except Exception as e:
        logger.error(f"❌ [2FA] Telegram mesaj gönderim hatası: {str(e)}")
        return False


def initiate_2fa(user_id: int, email: str, name: str) -> Dict[str, any]:
    """2FA'yı tetikle, email ve varsa Telegram üzerinden gönder"""
    try:
        from backend.models.user import TemporaryCode, User
        from backend.extensions import db
        
        # Eğer hâlihazırda geçerli bir kod varsa, tekrar göndermeyi sınırlayalım
        existing = TemporaryCode.query.filter_by(identifier=str(user_id), type='2fa').first()
        if existing and not existing.is_expired():
            # Oluşturulma üzerinden 60 saniye geçmemişse engelle
            created_at = existing.created_at.replace(tzinfo=timezone.utc) if existing.created_at.tzinfo is None else existing.created_at
            time_passed = (datetime.now(timezone.utc) - created_at).total_seconds()
            
            if time_passed < 60:
                logger.info(f'[2FA] Yeniden gönderim çok erken - User: {user_id}, Geçen süre: {int(time_passed)}s')
                return {
                    'success': True,
                    'message': 'Doğrulama kodu zaten gönderildi. Yeni kod için 1 dakika beklemeniz gerekir.'
                }
        
        # Kod oluştur
        code = generate_2fa_code()
        
        # Kaydet
        store_2fa_code(user_id, code)
        
        # Kullanıcıyı bulup 2FA yöntemini kontrol edelim
        user = db.session.get(User, user_id)
        telegram_sent = False
        push_sent = False
        email_sent = False

        # Tercih edilen yönteme göre gönderim yap
        method = user.two_fa_method if user else 'email'

        if method == 'telegram' and user and user.telegram_id:
            # Check if user has been inactive for 5 days
            five_days_ago = datetime.utcnow() - timedelta(days=5)
            is_inactive = False
            if user.last_telegram_activity_at is None:
                is_inactive = True
            else:
                last_act = user.last_telegram_activity_at
                if last_act.tzinfo is not None:
                    last_act = last_act.replace(tzinfo=None)
                if last_act < five_days_ago:
                    is_inactive = True

            if is_inactive:
                logger.warning(f"[2FA] User {user.username} Telegram account has been inactive for 5 days. Reverting 2FA method to email.")
                user.two_fa_method = 'email'
                db.session.commit()
                email_sent = send_2fa_email(email, name, code)
                if email_sent:
                    return {
                        'success': True,
                        'message': 'Telegram hesabınız 5 gündür aktif olmadığından 2FA yönteminiz E-posta olarak değiştirildi. Kod e-posta adresinize gönderildi.',
                        'twoFaMethod': 'email'
                    }
                else:
                    return {
                        'success': False,
                        'message': 'Telegram hesabınız aktif değil ve e-posta doğrulama kodu gönderilemedi.'
                    }

            telegram_sent = send_2fa_telegram(user.telegram_id, user.full_name or user.username, code)
            if not telegram_sent:
                logger.warning(f"[2FA] Telegram ile kod gönderilemedi, e-postaya yönlendiriliyor: {user.username}")
                email_sent = send_2fa_email(email, name, code)
        elif method == 'push' and user and user.push_token:
            try:
                from backend.services.notification_service import send_push_notification
                push_res = send_push_notification(
                    user_id=user.id,
                    title="🔐 FİKİR - Giriş Doğrulama Kodu",
                    body=f"Giriş yapmak için doğrulama kodunuz: {code}",
                    data={
                        "type": "2fa_code",
                        "code": code
                    },
                    options={
                        "priority": "high",
                        "channelId": "security"
                    }
                )
                if push_res.get('success'):
                    push_sent = True
                    logger.info(f"✅ [2FA] Push bildirim kodu gönderildi: {user.username}")
                else:
                    logger.warning(f"❌ [2FA] Push bildirim kodu gönderilemedi, e-postaya yönlendiriliyor: {push_res}")
                    email_sent = send_2fa_email(email, name, code)
            except Exception as push_err:
                logger.error(f"❌ [2FA] Push bildirim gönderim hatası: {push_err}")
                email_sent = send_2fa_email(email, name, code)
        else:
            # Varsayılan olarak e-posta gönder
            email_sent = send_2fa_email(email, name, code)

        if email_sent or telegram_sent or push_sent:
            if telegram_sent:
                msg = 'Doğrulama kodu Telegram botumuz üzerinden gönderildi.'
            elif push_sent:
                msg = 'Doğrulama kodu mobil uygulamanıza bildirim olarak gönderildi.'
            else:
                msg = 'Doğrulama kodu e-posta adresinize gönderildi.'
            return {
                'success': True,
                'message': msg,
                'twoFaMethod': method
            }
        else:
            return {
                'success': False,
                'message': 'Doğrulama kodu gönderilemedi. Lütfen daha sonra tekrar deneyin.'
            }
    except Exception as error:
        logger.error(f'❌ [2FA] Başlatma hatası - User: {user_id}, Error: {str(error)}')
        return {
            'success': False,
            'message': 'Bir hata oluştu. Lütfen tekrar deneyin.'
        }