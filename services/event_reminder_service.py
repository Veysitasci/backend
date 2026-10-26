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

logger = logging.getLogger(__name__)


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
    from backend.services.email_service import send_email_via_smtp, get_unsubscribe_footer_html
    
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
                # Unsubscribe footer
                try:
                    unsubscribe_footer = get_unsubscribe_footer_html(user.id)
                except:
                    unsubscribe_footer = ""
                
                # E-posta içeriği
                subject = f"📅 Etkinlik Hatırlatması: {event.title}"
                
                if hours_before == 24:
                    time_text = "yarın"
                    urgency_text = "24 saat sonra"
                    urgency_emoji = "⏰"
                elif hours_before == 12:
                    time_text = "bugün"
                    urgency_text = "12 saat sonra"
                    urgency_emoji = "🔔"
                else:
                    time_text = "yakında"
                    urgency_text = f"{hours_before} saat sonra"
                    urgency_emoji = "⚡"
                
                # Event time formatting
                event_time = event.event_time or "Belirtilmemiş"
                event_date = event.event_date.strftime("%d.%m.%Y") if event.event_date else "Belirtilmemiş"
                user_name = user.name or user.username or "Değerli Üye"
                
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
                            <div style="background: linear-gradient(135deg, #f39c12 0%, #e74c3c 100%); padding: 45px 30px; text-align: center;">
                                <div style="font-size: 4rem; margin-bottom: 15px;">{urgency_emoji}</div>
                                <h1 style="margin: 0; color: white; font-size: 2rem; text-shadow: 0 2px 10px rgba(0,0,0,0.2);">
                                    Etkinlik Hatırlatması
                                </h1>
                                <p style="margin: 15px 0 0 0; color: rgba(255,255,255,0.95); font-size: 1.1rem; font-weight: 500;">
                                    Katıldığınız etkinlik {time_text} başlıyor!
                                </p>
                            </div>
                            
                            <!-- Content -->
                            <div style="padding: 40px 35px;">
                                <h2 style="margin: 0 0 20px 0; color: #2c3e50; font-size: 1.5rem;">
                                    Merhaba {user_name}! 👋
                                </h2>
                                
                                <!-- Urgency Box -->
                                <div style="background: linear-gradient(135deg, rgba(243, 156, 18, 0.15), rgba(231, 76, 60, 0.15)); border-radius: 12px; padding: 20px; margin: 25px 0; text-align: center; border: 2px dashed #f39c12;">
                                    <p style="margin: 0; font-size: 1.3rem; font-weight: 700; color: #e74c3c;">
                                        ⏰ Etkinlik {urgency_text} başlayacak!
                                    </p>
                                </div>
                                
                                <!-- Event Card -->
                                <div style="background: linear-gradient(135deg, rgba(52, 152, 219, 0.1), rgba(155, 89, 182, 0.1)); border-radius: 12px; padding: 25px; margin: 25px 0;">
                                    <h3 style="margin: 0 0 20px 0; color: #3498db; font-size: 1.4rem;">
                                        📅 {event.title}
                                    </h3>
                                    
                                    <div style="margin-bottom: 15px;">
                                        <div style="display: inline-block; width: 35px; height: 35px; background: #3498db; border-radius: 50%; text-align: center; line-height: 35px; margin-right: 12px; vertical-align: middle;">
                                            <span style="color: white; font-size: 1rem;">📆</span>
                                        </div>
                                        <span style="color: #2c3e50; font-size: 1rem; font-weight: 600;">Tarih:</span>
                                        <span style="color: #555; font-size: 1rem; margin-left: 8px;">{event_date}</span>
                                    </div>
                                    
                                    <div style="margin-bottom: 15px;">
                                        <div style="display: inline-block; width: 35px; height: 35px; background: #9b59b6; border-radius: 50%; text-align: center; line-height: 35px; margin-right: 12px; vertical-align: middle;">
                                            <span style="color: white; font-size: 1rem;">🕐</span>
                                        </div>
                                        <span style="color: #2c3e50; font-size: 1rem; font-weight: 600;">Saat:</span>
                                        <span style="color: #555; font-size: 1rem; margin-left: 8px;">{event_time}</span>
                                    </div>
                                    
                                    <div style="margin-bottom: {'15px' if event.description else '0'};">
                                        <div style="display: inline-block; width: 35px; height: 35px; background: #e74c3c; border-radius: 50%; text-align: center; line-height: 35px; margin-right: 12px; vertical-align: middle;">
                                            <span style="color: white; font-size: 1rem;">📍</span>
                                        </div>
                                        <span style="color: #2c3e50; font-size: 1rem; font-weight: 600;">Konum:</span>
                                        <span style="color: #555; font-size: 1rem; margin-left: 8px;">{event.location or 'Belirtilmemiş'}</span>
                                    </div>
                                    
                                    {f'''<div style="margin-top: 20px; padding-top: 15px; border-top: 1px solid rgba(0,0,0,0.1);">
                                        <p style="margin: 0; color: #666; font-size: 0.95rem; line-height: 1.7;">
                                            📝 {event.description[:300]}{'...' if len(event.description) > 300 else ''}
                                        </p>
                                    </div>''' if event.description and len(event.description) > 0 else ''}
                                </div>
                                
                                <!-- Info Box -->
                                <div style="background: #f8f9fa; border-left: 4px solid #3498db; border-radius: 8px; padding: 20px; margin: 30px 0;">
                                    <h4 style="margin: 0 0 12px 0; color: #3498db; font-size: 1.1rem;">
                                        💡 Hatırlatma
                                    </h4>
                                    <p style="margin: 0; color: #555; font-size: 0.95rem; line-height: 1.7;">
                                        Etkinliğe zamanında katılmanızı önemle rica ederiz. Herhangi bir değişiklik durumunda sizi tekrar bilgilendireceğiz.
                                    </p>
                                </div>
                                
                                <!-- Contact -->
                                <div style="margin-top: 35px; padding-top: 25px; border-top: 2px solid #e9ecef;">
                                    <p style="margin: 0 0 10px 0; font-size: 0.95rem; color: #666; line-height: 1.7;">
                                        Sorularınız için bizimle iletişime geçebilirsiniz.
                                    </p>
                                    <p style="margin: 0; font-size: 0.9rem; color: #888;">
                                        📧 <a href="mailto:info@fikirogrencitoplulugu.org.tr" style="color: #3498db; text-decoration: none;">info@fikirogrencitoplulugu.org.tr</a>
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
                
                # E-posta gönder
                success = send_email_via_smtp(
                    to_email=user.email,
                    subject=subject,
                    html_content=html_content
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
