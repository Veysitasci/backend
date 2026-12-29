# -*- coding: utf-8 -*-
"""
Routine Reminder Service
Rutin etkinlikler için hatırlatma e-postaları gönderimi için servis.
"""

import logging
from datetime import datetime, timedelta
from backend.extensions import db
from backend.models.routine import Routine, RoutineParticipant
from backend.models.user import User
from backend.services.email_service import send_email_via_smtp, get_unsubscribe_url, log_mail
from backend.services.email_templates import email_key_value_table, email_paragraph, render_email_layout
from backend.utils.helpers import format_turkish_date

logger = logging.getLogger(__name__)

def send_routine_reminder_emails(app):
    """
    Yarın gerçekleşecek rutinler için katılımcılara hatırlatma e-postası gönder.
    """
    with app.app_context():
        try:
            # Yarının gün numarasını al (0=Pazartesi, 6=Pazar)
            tomorrow = datetime.now() + timedelta(days=1)
            tomorrow_day_of_week = tomorrow.weekday()
            tomorrow_date_str = format_turkish_date(tomorrow, include_day=True)
            
            logger.info(f"🔄 Rutin hatırlatma kontrolü: Yarın ({tomorrow_date_str}, Gün No: {tomorrow_day_of_week})")
            
            # Yarın gerçekleşecek aktif rutinleri bul
            routines = Routine.query.filter_by(
                day_of_week=tomorrow_day_of_week,
                is_active=True
            ).all()
            
            if not routines:
                logger.info("ℹ️ Yarın için aktif rutin bulunamadı.")
                return

            total_sent = 0
            for routine in routines:
                logger.info(f"📧 Rutin için hatırlatma hazırlanıyor: {routine.title} (ID: {routine.id})")
                
                # Aktif katılımcıları bul
                participants = RoutineParticipant.query.filter_by(
                    routine_id=routine.id,
                    status='active'
                ).all()
                
                if not participants:
                    continue
                
                for p in participants:
                    email = None
                    name = "Değerli Katılımcı"
                    user_id = None
                    
                    if p.is_guest:
                        email = p.guest_email
                        name = f"{p.guest_name} {p.guest_surname or ''}".strip()
                    elif p.user_id:
                        user = db.session.get(User, p.user_id)
                        if user and user.email:
                            # Email bildirimleri kapalıysa atla
                            if not user.email_notifications_enabled:
                                continue
                            email = user.email
                            name = user.full_name
                            user_id = user.id
                    
                    if not email:
                        continue
                        
                    try:
                        unsubscribe_url = ""
                        if user_id:
                            try:
                                unsubscribe_url = get_unsubscribe_url(user_id)
                            except Exception:
                                pass

                        subject = f"Rutin hatırlatması: {routine.title}"
                        time_range = f"{routine.start_time} - {routine.end_time}" if routine.end_time else str(routine.start_time)
                        location_str = routine.location or ('Çevrimiçi' if routine.is_online else 'Belirtilmemiş')

                        html_content = render_email_layout(
                            title="Yarınki rutininiz",
                            subtitle=routine.title,
                            preheader=f"{routine.title} yarın {time_range} saatinde gerçekleşecek.",
                            badge="Rutin",
                            badge_tone="brand",
                            body_blocks=[
                                email_paragraph(f"Merhaba {name},"),
                                email_paragraph(f"Katıldığınız {routine.title} rutini yarın gerçekleşecektir."),
                                email_key_value_table([
                                    ("Tarih", tomorrow_date_str),
                                    ("Saat", time_range),
                                    ("Konum", location_str),
                                ]),
                            ],
                            footer_note="Herhangi bir sorunuz olursa bizimle iletişime geçebilirsiniz.",
                            support_email="info@fikirogrencitoplulugu.org.tr",
                            unsubscribe_url=unsubscribe_url,
                        )

                        success = send_email_via_smtp(email, subject, html_content, user_id=user_id)
                        if success:
                            total_sent += 1
                            log_mail('SUCCESS', f'Rutin hatırlatma gönderildi: {routine.title}', {"email": email})
                            
                    except Exception as ex:
                        logger.error(f"❌ Email gönderim hatası ({email}): {ex}")
            
            logger.info(f"✅ Toplam {total_sent} rutin hatırlatma e-postası gönderildi.")
            
        except Exception as e:
            logger.error(f"❌ send_routine_reminder_emails hatası: {e}")
            import traceback
            logger.error(traceback.format_exc())
