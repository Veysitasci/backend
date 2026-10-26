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
    logger.info(f'[2FA] Email gönderiliyor - {email}')
    
    html = f"""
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
                    <div style="font-size: 3.5rem; margin-bottom: 15px;">🔐</div>
                    <h1 style="margin: 0; color: #ffffff; font-size: 1.8rem; text-shadow: 0 2px 10px rgba(0,0,0,0.2);">
                        İki Faktörlü Doğrulama
                    </h1>
                </div>
                
                <!-- Content -->
                <div style="padding: 40px 35px;">
                    <p style="font-size: 1.05rem; color: #2c3e50; margin-bottom: 20px;">
                        Merhaba <strong style="color: #1f4e3d;">{name}</strong>,
                    </p>
                    
                    <p style="font-size: 1rem; color: #555; margin-bottom: 30px; line-height: 1.7;">
                        Hesabınıza giriş yapabilmek için aşağıdaki doğrulama kodunu kullanın:
                    </p>
                    
                    <!-- 2FA Code Box -->
                    <div style="background: linear-gradient(135deg, rgba(31, 78, 61, 0.05), rgba(45, 106, 79, 0.05)); border: 3px solid #1f4e3d; border-radius: 12px; padding: 35px 30px; text-align: center; margin: 30px 0;">
                        <div style="font-size: 0.85rem; color: #666; margin-bottom: 12px; font-weight: 600; text-transform: uppercase; letter-spacing: 1px;">
                            DOĞRULAMA KODU
                        </div>
                        <div style="font-size: 2.8rem; font-weight: bold; color: #1f4e3d; letter-spacing: 10px; font-family: 'Courier New', monospace; margin: 15px 0;">
                            {code}
                        </div>
                        <div style="font-size: 0.9rem; color: #999; margin-top: 12px; display: flex; align-items: center; justify-content: center;">
                            <span style="font-size: 1.2rem; margin-right: 8px;">⏰</span>
                            <span>5 dakika geçerlidir</span>
                        </div>
                    </div>
                    
                    <!-- Security Warning -->
                    <div style="background: linear-gradient(135deg, #fff3cd 0%, #ffe9a6 100%); border-left: 4px solid #ffc107; padding: 20px; border-radius: 8px; margin: 30px 0;">
                        <div style="display: flex; align-items: flex-start;">
                            <span style="font-size: 1.8rem; margin-right: 12px; line-height: 1;">⚠️</span>
                            <div>
                                <p style="margin: 0 0 10px 0; font-size: 0.95rem; color: #856404; font-weight: 600;">
                                    Güvenlik Uyarısı
                                </p>
                                <p style="margin: 0; font-size: 0.9rem; color: #856404; line-height: 1.6;">
                                    Bu kodu <strong>kimseyle paylaşmayın</strong>! Eğer bu giriş denemesi siz değilseniz, derhal şifrenizi değiştirin.
                                </p>
                            </div>
                        </div>
                    </div>
                    
                    <!-- Info Box -->
                    <div style="background: #f8f9fa; border-radius: 8px; padding: 20px; margin: 25px 0;">
                        <p style="margin: 0; font-size: 0.9rem; color: #666; line-height: 1.7;">
                            💡 <strong>Bilgi:</strong> Eğer giriş yapmaya çalışmadıysanız, bu e-postayı görmezden gelebilirsiniz. Hesabınız güvende.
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
                        Fırat İlim Kültür ve İrfan Topluluğu
                    </p>
                </div>
                
            </div>
        </body>
    </html>
    """
    
    try:
        result = send_email_via_smtp(
            email,
            '🔐 FİKİR - İki Faktörlü Doğrulama Kodu',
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