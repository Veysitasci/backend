from backend.extensions import db
from backend.models.notification import Notification
from backend.models.user import User
import logging

logger = logging.getLogger(__name__)

def create_notification(user_id, title, message, type='system', link=None, data=None):
    """Kullanıcı için veritabanında bildirim oluşturur"""
    try:
        notif = Notification(
            user_id=user_id,
            title=title,
            message=message,
            type=type,
            link=link,
            data=data
        )
        db.session.add(notif)
        db.session.commit()
        return notif
    except Exception as e:
        logger.error(f"Bildirim oluşturma hatası: {e}")
        db.session.rollback()
        return None

def notify_rate_limit_change(user, new_limit_min, new_limit_hour, reason="puan artışı"):
    """Rate limit değişikliği bildirimi ve e-postası"""
    title = "🚀 API Limitleriniz Artırıldı!"
    message = f"Tebrikler! {reason} nedeniyle API kullanım limitleriniz güncellendi. Yeni limitleriniz: Dakikada {new_limit_min} istek, Saatte {new_limit_hour} istek."
    
    # 1. Veritabanı bildirimi
    create_notification(
        user_id=user.id,
        title=title,
        message=message,
        type='rate_limit'
    )
    
    # 2. E-posta gönderimi (Varsa e-posta servisi üzerinden)
    try:
        from backend.services.email_service import send_rate_limit_notification_email
        send_rate_limit_notification_email(
            user_email=user.email,
            username=user.username,
            user_id=user.id,
            new_limit_min=new_limit_min,
            new_limit_hour=new_limit_hour,
            reason=reason
        )
    except Exception as e:
        logger.error(f"Limit artırımı e-postası gönderilemedi: {e}")
