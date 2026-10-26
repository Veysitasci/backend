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
from backend.services.email_service import send_email_via_smtp, get_unsubscribe_footer_html, log_mail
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
                        # Unsubscribe footer
                        unsubscribe_footer = ""
                        if user_id:
                            try:
                                unsubscribe_footer = get_unsubscribe_footer_html(user_id)
                            except:
                                pass
                        
                        subject = f"🔔 Rutin Hatırlatması: {routine.title}"
                        
                        # E-posta içeriği (Stylized HTML)
                        html_content = f"""
                        <!DOCTYPE html>
                        <html>
                        <head>
                            <meta charset="UTF-8">
                            <meta name="viewport" content="width=device-width, initial-scale=1.0">
                        </head>
                        <body style="margin: 0; padding: 0; font-family: 'Segoe UI', Tahoma, Geneva, Verdana, sans-serif; background-color: #f5f7fa;">
                            <div style="max-width: 600px; margin: 20px auto; background: white; border-radius: 12px; overflow: hidden; box-shadow: 0 4px 15px rgba(0,0,0,0.05);">
                                <!-- Header -->
                                <div style="background: linear-gradient(135deg, #10b981 0%, #059669 100%); padding: 30px; text-align: center; color: white;">
                                    <div style="font-size: 3rem; margin-bottom: 10px;">📅</div>
                                    <h1 style="margin: 0; font-size: 1.5rem; font-weight: 700;">Rutin Hatırlatması</h1>
                                    <p style="margin: 5px 0 0; opacity: 0.9;">Yarınki rutininiz için hazır mısınız?</p>
                                </div>
                                
                                <!-- Content -->
                                <div style="padding: 30px;">
                                    <p style="font-size: 1rem; color: #374151;">Merhaba <strong>{name}</strong>,</p>
                                    <p style="color: #4b5563; line-height: 1.6;">Katıldığınız <strong>{routine.title}</strong> rutini yarın gerçekleşecektir. Bilgileri aşağıda bulabilirsiniz:</p>
                                    
                                    <div style="background: #f0fdf4; border-left: 4px solid #10b981; padding: 20px; margin: 25px 0; border-radius: 0 8px 8px 0;">
                                        <div style="margin-bottom: 10px;">
                                            <span style="color: #065f46; font-weight: 700;">📅 Tarih:</span>
                                            <span style="color: #064e3b; margin-left: 5px;">{tomorrow_date_str}</span>
                                        </div>
                                        <div style="margin-bottom: 10px;">
                                            <span style="color: #065f46; font-weight: 700;">⏰ Saat:</span>
                                            <span style="color: #064e3b; margin-left: 5px;">{routine.start_time} - {routine.end_time or '...'}</span>
                                        </div>
                                        <div>
                                            <span style="color: #065f46; font-weight: 700;">📍 Konum:</span>
                                            <span style="color: #064e3b; margin-left: 5px;">{routine.location or ('Online' if routine.is_online else 'Belirtilmemiş')}</span>
                                        </div>
                                    </div>
                                    
                                    <p style="color: #4b5563; line-height: 1.6;">Herhangi bir sorunuz olursa bizimle iletişime geçmekten çekinmeyin.</p>
                                    
                                    <div style="margin-top: 30px; padding-top: 20px; border-top: 1px solid #e5e7eb; text-align: center;">
                                        <p style="margin: 0; color: #6b7280; font-size: 0.9rem;">Görüşmek dileğiyle,</p>
                                        <p style="margin: 5px 0 0; color: #10b981; font-weight: 700;">FİKİR Öğrenci Topluluğu</p>
                                    </div>
                                </div>
                                
                                <!-- Footer -->
                                <div style="background: #f9fafb; padding: 20px; text-align: center; font-size: 0.8rem; color: #9ca3af;">
                                    <p style="margin: 0;">© 2024-2025 FİKİR Öğrenci Topluluğu</p>
                                    {unsubscribe_footer}
                                </div>
                            </div>
                        </body>
                        </html>
                        """
                        
                        success = send_email_via_smtp(email, subject, html_content)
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
