# -*- coding: utf-8 -*-
"""
Event Reminder Service
Etkinlik hatırlatma e-postaları gönderimi için servis.
24 saat ve 12 saat kala katılımcılara e-posta gönderir.
"""

import logging
from datetime import datetime, timedelta
from threading import Thread
from flask import current_app
from backend.services.mail_brand import FIKIR, uses_brand

logger = logging.getLogger(__name__)


@uses_brand(FIKIR)
def send_event_reminder_emails(event, hours_before: int):
    """
    Etkinlik katılımcılarına hatırlatma e-postası gönder.
    
    Args:
        event: Activity model instance
        hours_before: Kaç saat kala (24 veya 12)
    """
    from backend.extensions import db
    from backend.models.event import ActivityParticipant
    from backend.models.user import User
    from backend.services.email_service import send_email_via_smtp, get_unsubscribe_url
    from backend.services.email_templates import (
        email_callout,
        email_key_value_table,
        email_paragraph,
        email_quote_box,
        render_email_layout,
    )
    
    try:
        # Katılımcıları bul
        participants = ActivityParticipant.query.filter_by(
            activity_id=event.id
        ).all()
        
        if not participants:
            logger.info(f"📧 Etkinlik {event.id} için katılımcı yok, e-posta gönderilmedi")
            return
        
        # Kullanıcı ID'lerini topla
        user_ids = [p.user_id for p in participants]
        users = User.query.filter(User.id.in_(user_ids)).all()
        
        sent_count = 0
        for user in users:
            if not user.email:
                continue
            
            try:
                try:
                    unsubscribe_url = get_unsubscribe_url(user.id)
                except Exception:
                    unsubscribe_url = ""

                subject = f"Etkinlik hatırlatması: {event.title}"

                if hours_before == 24:
                    time_text = "yarın"
                    urgency_text = "24 saat sonra"
                elif hours_before == 12:
                    time_text = "bugün"
                    urgency_text = "12 saat sonra"
                else:
                    time_text = "yakında"
                    urgency_text = f"{hours_before} saat sonra"

                event_time = event.event_time or "Belirtilmemiş"
                event_date = event.event_date.strftime("%d.%m.%Y") if event.event_date else "Belirtilmemiş"
                user_name = getattr(user, "name", None) or getattr(user, "full_name", None) or user.username or "Değerli Üye"

                blocks = [
                    email_paragraph(f"Merhaba {user_name},"),
                    email_paragraph(f"Katıldığınız {event.title} etkinliği {time_text} ({urgency_text}) başlıyor."),
                    email_key_value_table([
                        ("Etkinlik", event.title),
                        ("Tarih", event_date),
                        ("Saat", event_time),
                        ("Konum", event.location or "Belirtilmemiş"),
                    ]),
                ]
                if event.description and len(event.description) > 0:
                    desc_snippet = f"{event.description[:300]}{'...' if len(event.description) > 300 else ''}"
                    blocks.append(email_quote_box(desc_snippet, label="Etkinlik hakkında"))
                blocks.append(
                    email_callout(
                        "Etkinliğe zamanında katılmanızı rica ederiz. Programda bir değişiklik olursa sizi yeniden bilgilendireceğiz.",
                        tone="neutral",
                    )
                )

                html_content = render_email_layout(
                    title="Etkinlik hatırlatması",
                    subtitle=f"{event.title} · {urgency_text}",
                    preheader=f"{event.title} etkinliği {urgency_text} başlıyor.",
                    badge=f"{hours_before} saat kala",
                    badge_tone="warning",
                    body_blocks=blocks,
                    support_email="info@fikirogrencitoplulugu.org.tr",
                    unsubscribe_url=unsubscribe_url,
                )

                success = send_email_via_smtp(
                    to_email=user.email,
                    subject=subject,
                    html_content=html_content,
                    user_id=user.id,
                )
                
                if success:
                    sent_count += 1
                    logger.info(f"✅ Etkinlik hatırlatma e-postası gönderildi: {user.email}")
                    
            except Exception as e:
                logger.error(f"❌ Kullanıcı {user.id} için e-posta hatası: {str(e)}")
                continue
        
        logger.info(f"📧 Etkinlik {event.id} için {sent_count}/{len(users)} e-posta gönderildi ({hours_before} saat kala)")
        
    except Exception as e:
        logger.error(f"❌ Etkinlik hatırlatma e-postası gönderme hatası: {str(e)}")


def check_and_send_reminders():
    """
    Yaklaşan etkinlikler için hatırlatma e-postalarını kontrol et ve gönder.
    Bu fonksiyon bir scheduler tarafından düzenli olarak çağrılmalı.
    """
    from backend.extensions import db
    from backend.models.event import Activity
    
    try:
        now = datetime.now()
        
        # 24 saat sonraki etkinlikler (23-25 saat arası)
        start_24h = now + timedelta(hours=23, minutes=30)
        end_24h = now + timedelta(hours=24, minutes=30)
        
        # 12 saat sonraki etkinlikler (11-13 saat arası)
        start_12h = now + timedelta(hours=11, minutes=30)
        end_12h = now + timedelta(hours=12, minutes=30)
        
        # Bugünün tarihini al
        today = now.date()
        tomorrow = (now + timedelta(days=1)).date()
        
        # 24 saat kala kontrol
        events_24h = Activity.query.filter(
            Activity.is_published == True,
            Activity.event_date == tomorrow
        ).all()
        
        for event in events_24h:
            # Event time'ı parse et
            event_time = event.event_time or "00:00"
            try:
                hour, minute = map(int, event_time.split(':')[:2])
                event_datetime = datetime.combine(event.event_date, datetime.min.time().replace(hour=hour, minute=minute))
                
                # 24 saat kala mı kontrol et
                time_diff = (event_datetime - now).total_seconds() / 3600
                if 23 <= time_diff <= 25:
                    logger.info(f"📧 24 saat kala hatırlatma: {event.title}")
                    send_event_reminder_emails(event, 24)
            except Exception as e:
                logger.error(f"Event time parse hatası: {e}")
        
        # 12 saat kala kontrol
        events_12h = Activity.query.filter(
            Activity.is_published == True,
            Activity.event_date.in_([today, tomorrow])
        ).all()
        
        for event in events_12h:
            event_time = event.event_time or "00:00"
            try:
                hour, minute = map(int, event_time.split(':')[:2])
                event_datetime = datetime.combine(event.event_date, datetime.min.time().replace(hour=hour, minute=minute))
                
                # 12 saat kala mı kontrol et
                time_diff = (event_datetime - now).total_seconds() / 3600
                if 11 <= time_diff <= 13:
                    logger.info(f"📧 12 saat kala hatırlatma: {event.title}")
                    send_event_reminder_emails(event, 12)
            except Exception as e:
                logger.error(f"Event time parse hatası: {e}")
                
    except Exception as e:
        logger.error(f"❌ Hatırlatma kontrolü hatası: {str(e)}")


def start_reminder_scheduler(app):
    """
    Etkinlik hatırlatma scheduler'ını başlat.
    Her 30 dakikada bir çalışır.
    """
    import time
    from threading import Thread
    
    def scheduler_loop():
        with app.app_context():
            while True:
                try:
                    logger.info("🔄 Etkinlik hatırlatma kontrolü başlatılıyor...")
                    check_and_send_reminders()
                except Exception as e:
                    logger.error(f"Scheduler hatası: {e}")
                
                # 30 dakika bekle
                time.sleep(30 * 60)
    
    thread = Thread(target=scheduler_loop, daemon=True)
    thread.start()
    logger.info("✅ Etkinlik hatırlatma scheduler'ı başlatıldı (30 dakikalık aralıklarla)")
