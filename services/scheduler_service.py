import os
from apscheduler.schedulers.background import BackgroundScheduler
from datetime import datetime, timedelta
import logging

from backend.extensions import db
from backend.models.event import Event as Activity, EventParticipant as ActivityParticipant
from backend.models.user import User
from backend.services.email_service import send_email_via_smtp
from backend.utils.helpers import format_turkish_date

logger = logging.getLogger(__name__)

def update_past_activities_status(app):
    """Zamanı geçmiş etkinlikleri kontrol et (status kolonu yok, sadece log)"""
    with app.app_context():
        try:
            from datetime import date
            from sqlalchemy import func
            today = date.today()
            now = datetime.now()
            
            # ✅ Status kolonu yok - event_date'e göre filtrele
            # Gelecek etkinlikleri al (bugün ve sonrası)
            upcoming_activities = Activity.query.filter(
                func.date(Activity.event_date) >= today
            ).all()
            
            past_count = 0
            
            for activity in upcoming_activities:
                try:
                    # ✅ Database columns: event_date, event_time
                    event_date = activity.event_date
                    if isinstance(event_date, datetime):
                        event_date = event_date.date()
                    
                    event_time_str = activity.event_time or '00:00'
                    event_time = datetime.strptime(event_time_str, '%H:%M').time()
                    activity_datetime = datetime.combine(event_date, event_time)
                    
                    # Geçmiş etkinlikleri say (status kolonu yok, sadece log)
                    if activity_datetime < now:
                        past_count += 1
                        # Status kolonu yok, bu yüzden güncelleme yapmıyoruz
                        # Sadece log tutuyoruz
                except (ValueError, AttributeError) as e:
                    logger.warning(f"Error parsing date/time for activity {activity.id}: {e}")
                    continue
            
            if past_count > 0:
                logger.info(f"ℹ️ {past_count} past activities found (status column doesn't exist, no update needed)")
                
        except Exception as e:
            logger.error(f"❌ Error updating past activities: {e}")
            import traceback
            logger.error(traceback.format_exc())
            db.session.rollback()

def send_activity_reminder_emails(app):
    """24 saat içinde başlayacak etkinlikler için hatırlatma emaili gönder"""
    with app.app_context():
        try:
            now = datetime.now()
            time_24h_later = now + timedelta(hours=24)
            today = now.date()
            
            # ✅ Database columns: event_date, reminder_24h_sent
            # Status kolonu yok, event_date'e göre filtrele (gelecek etkinlikler)
            activities = Activity.query.filter(
                Activity.reminder_24h_sent == False,
                Activity.event_date >= today,  # Gelecek etkinlikler
                Activity.event_date == time_24h_later.date()  # 24 saat sonraki etkinlikler
            ).all()

            for activity in activities:
                send_activity_reminder(activity)
                activity.reminder_24h_sent = True
                
            if activities:
                db.session.commit()
                logger.info(f"✅ Sent {len(activities)} reminder emails")
                
        except Exception as e:
            logger.error(f"❌ Error sending reminder emails: {e}")
            import traceback
            logger.error(traceback.format_exc())
            db.session.rollback()


def send_activity_reminder(activity):
    """Etkinliğe katılmış tüm kullanıcılara hatırlatma emaili gönder"""
    try:
        # ✅ Database column: event_id
        participants = ActivityParticipant.query.filter_by(
            event_id=activity.id, 
            removed=False
        ).all()
        
        if not participants:
            return

        # ✅ Database columns: event_date, event_time
        activity_date_formatted = format_turkish_date(activity.event_date, include_day=True)
        
        subject = f"Etkinlik hatırlatması: {activity.title}"
        from backend.services.email_service import get_unsubscribe_url
        from backend.services.email_templates import email_key_value_table, email_paragraph, render_email_layout

        for participant in participants:
            participant_name = participant.name or participant.guest_name or "Değerli Katılımcı"
            participant_email = participant.email
            participant_user_id = getattr(participant, "user_id", None)

            if participant_email:
                html_content = render_email_layout(
                    title="Etkinliğiniz yarın başlıyor",
                    subtitle=activity.title,
                    preheader=f"{activity.title} etkinliği yarın {activity.event_time} saatinde başlıyor.",
                    badge="Hatırlatma",
                    badge_tone="warning",
                    body_blocks=[
                        email_paragraph(f"Merhaba {participant_name},"),
                        email_paragraph(f"Kayıt olduğunuz {activity.title} etkinliği yarın başlıyor."),
                        email_key_value_table([
                            ("Etkinlik", activity.title),
                            ("Tarih", activity_date_formatted),
                            ("Saat", activity.event_time),
                            ("Konum", activity.location),
                        ]),
                    ],
                    footer_note="Etkinliğe zamanında katılmanızı rica ederiz.",
                    unsubscribe_url=get_unsubscribe_url(participant_user_id) if participant_user_id else None,
                )
                send_email_via_smtp(participant_email, subject, html_content, user_id=participant_user_id)
                
    except Exception as e:
        logger.error(f"❌ Error in send_activity_reminder: {e}")
        import traceback
        logger.error(traceback.format_exc())


def check_telegram_2fa_inactivity(app):
    """5 gündür Telegram'da aktif olmayan kullanıcıların Telegram 2FA'sını e-postaya döndür ve bildir."""
    with app.app_context():
        try:
            from backend.models.user import User
            from backend.extensions import db
            import requests
            
            token = os.environ.get('TELEGRAM_BOT_TOKEN')
            if not token:
                logger.error("[INACTIVITY CHECK] TELEGRAM_BOT_TOKEN is missing!")
                return
                
            five_days_ago = datetime.utcnow() - timedelta(days=5)
            
            # Find users whose two_fa_method is telegram and have not been active for 5 days
            inactive_users = User.query.filter(
                User.telegram_id.isnot(None),
                User.two_fa_method == 'telegram',
                (User.last_telegram_activity_at == None) | (User.last_telegram_activity_at < five_days_ago)
            ).all()
            
            for user in inactive_users:
                logger.info(f"[INACTIVITY CHECK] Reverting Telegram 2FA for user: {user.username}")
                
                # Revert method to email
                user.two_fa_method = 'email'
                
                # Try sending message to Telegram
                try:
                    url = f"https://api.telegram.org/bot{token}/sendMessage"
                    message_text = (
                        "⚠️ *FİKİR - Güvenlik Uyarısı / Security Alert*\n\n"
                        "TR: Telegram hesabınız 5 gündür aktif olmadığından, Telegram 2FA doğrulama yönlendirmeniz güvenlik nedeniyle kapatılmış ve varsayılan olarak E-posta doğrulamasına ('email') geçirilmiştir.\n\n"
                        "EN: Because your Telegram account has been inactive for 5 days, your Telegram 2FA verification forwarding has been turned off for security reasons and reverted to Email verification ('email') by default."
                    )
                    payload = {
                        "chat_id": user.telegram_id,
                        "text": message_text,
                        "parse_mode": "Markdown"
                    }
                    res = requests.post(url, json=payload, timeout=5)
                    if res.status_code == 200:
                        logger.info(f"✅ [INACTIVITY CHECK] Sent notification to user {user.username} via Telegram")
                    else:
                        logger.warning(f"❌ [INACTIVITY CHECK] Failed to send Telegram notification: {res.status_code} - {res.text}")
                except Exception as msg_err:
                    logger.error(f"❌ [INACTIVITY CHECK] Error sending Telegram message: {msg_err}")
                
                # Create an in-app Notification
                try:
                    from backend.models.notification import Notification
                    notif = Notification(
                        user_id=user.id,
                        title="Telegram 2FA Yönlendirmesi Kapatıldı / Telegram 2FA Disabled",
                        message="Telegram hesabınız 5 gündür aktif olmadığından, 2FA doğrulaması E-posta olarak değiştirilmiştir. / Since your Telegram account has been inactive for 5 days, 2FA has been reverted to Email.",
                        type="system",
                        is_read=False
                    )
                    db.session.add(notif)
                except Exception as notif_err:
                    logger.error(f"❌ [INACTIVITY CHECK] Could not create in-app notification: {notif_err}")
            
            if inactive_users:
                db.session.commit()
                logger.info(f"✅ [INACTIVITY CHECK] Reverted Telegram 2FA for {len(inactive_users)} inactive users.")
                
        except Exception as e:
            logger.error(f"❌ [INACTIVITY CHECK] Error during inactivity check: {e}")
            db.session.rollback()


def init_scheduler(app):
    """Background scheduler'ı başlat"""
    try:
        # Timezone uyarısını gidermek için açıkça belirtiyoruz
        scheduler = BackgroundScheduler(daemon=True, timezone='Europe/Istanbul')

        # Otomatik status güncelleme (Her 1 dakikada kontrol et - hızlı feedback)
        scheduler.add_job(
            func=update_past_activities_status,
            args=[app],
            trigger="interval",
            minutes=1,
            id='update_past_activities_job',
            name='Etkinlik Status Güncelleme',
            replace_existing=True
        )

        # Etkinlik Hatırlatması (Her 5 dakikada kontrol et)
        scheduler.add_job(
            func=send_activity_reminder_emails,
            args=[app],
            trigger="interval",
            minutes=5,
            id='activity_reminder_job',
            name='Etkinlik Hatırlatması',
            replace_existing=True
        )

        # Rutin Hatırlatması (Her gün 09:30'da çalışır)
        from backend.services.routine_reminder_service import send_routine_reminder_emails
        scheduler.add_job(
            func=send_routine_reminder_emails,
            args=[app],
            trigger="cron",
            hour=9,
            minute=30,
            id='routine_reminder_job',
            name='Rutin Hatırlatması',
            replace_existing=True
        )

        # Telegram Inactivity Check (Her 1 saatte çalışır)
        scheduler.add_job(
            func=check_telegram_2fa_inactivity,
            args=[app],
            trigger="interval",
            hours=1,
            id='telegram_2fa_inactivity_job',
            name='Telegram 2FA Aktivite Kontrolü',
            replace_existing=True
        )

        # Diyanet Haftalık Senkronizasyon (Pazar 00:00'da çalışır)
        from backend.services.diyanet_scraper import sync_diyanet_prayer_times
        def diyanet_sync_with_context(app):
            with app.app_context():
                sync_diyanet_prayer_times()

        scheduler.add_job(
            func=diyanet_sync_with_context,
            args=[app],
            trigger="cron",
            day_of_week='sun',
            hour=0,
            minute=0,
            id='weekly_diyanet_sync_job',
            name='Diyanet Vakit Senkronizasyonu (Haftalık)',
            replace_existing=True
        )

        # İlk başlatmada namaz vakitlerini çek (startup'ta bir kez)
        def initial_prayer_times_sync(app):
            with app.app_context():
                try:
                    logger.info("🕌 İlk başlatma: Namaz vakitleri çekiliyor...")
                    sync_diyanet_prayer_times()
                    logger.info("✅ İlk başlatma namaz vakitleri senkronizasyonu tamamlandı")
                except Exception as e:
                    logger.error(f"❌ İlk başlatma namaz vakitleri hatası: {e}")

        # Uygulama başlatıldıktan 30 saniye sonra çalıştır (DB hazır olması için)
        scheduler.add_job(
            func=initial_prayer_times_sync,
            args=[app],
            trigger="date",
            run_date=datetime.now(scheduler.timezone) + timedelta(seconds=30),
            id='initial_prayer_sync_job',
            name='İlk Başlatma Namaz Vakitleri',
            replace_existing=True
        )

        scheduler.start()
        logger.info("✅ Scheduler started successfully")

        # Debug: list registered jobs
        jobs = scheduler.get_jobs()
        logger.info(f"📋 [SCHEDULER] Total jobs registered: {len(jobs)}")
        for job in jobs:
            logger.info(f"   📌 Job: {job.id} | Name: {getattr(job, 'name', 'n/a')} | Next run: {job.next_run_time}")
            
    except Exception as e:
        logger.error(f"❌ [ERROR] Scheduler initialization failed: {e}")
        import traceback
        logger.error(traceback.format_exc())