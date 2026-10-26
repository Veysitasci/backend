# -*- coding: utf-8 -*-
"""
User Routes - Fixed and Enhanced
Düzeltmeler:
- user.stats relationship problemi çözüldü
- UserStats yoksa otomatik oluşturuluyor
- Profile update endpoint güçlendirildi
- Daha iyi error handling
"""
from flask import Blueprint, request, jsonify, g
from datetime import datetime
from backend.extensions import db, limiter
from backend.models.user import User, UserStats, ApiPermission
from backend.utils.decorators import token_required, developer_token_required
try:
    from backend.utils.bot_auth import telegram_bot_only
    from backend.services.telegram_service import send_telegram_message, escape_markdown
except ImportError:
    from utils.bot_auth import telegram_bot_only
    from services.telegram_service import send_telegram_message, escape_markdown
from backend.utils.gamification import award_badge
from backend.utils.helpers import is_strong_password
from backend.models.tasbih import UserTasbih, TasbihSession
from backend.models.hatim import HatimPart
from backend.models.feedback import Feedback, BugReport
from backend.models.event import EventParticipant
from backend.models.device import DeviceToken
import os
import logging
import base64
from backend.services.email_service import send_email_via_smtp

logger = logging.getLogger(__name__)
user_bp = Blueprint('user_bp', __name__, url_prefix='/api')


@user_bp.before_request
def update_telegram_activity():
    # Sadece telegram uç noktalarında ve istek kimliklendirilmişse aktiviteyi güncelle
    if 'telegram' in request.path:
        try:
            from backend.models.user import User
            from backend.extensions import db
            from datetime import datetime

            # Sadece doğrulanmış bot istekleri veya oturumu olan kullanıcılar için güncelle
            is_bot = getattr(g, 'is_bot_request', False)
            current_user = getattr(g, 'current_user', None)

            if is_bot or current_user:
                data = request.get_json(silent=True) or {} if request.is_json else (request.form or {})
                telegram_id = data.get('telegram_id')

                user = None
                if telegram_id:
                    user = User.query.filter_by(telegram_id=str(telegram_id).strip()).first()
                elif current_user and getattr(current_user, 'id', None):
                    user = User.query.get(current_user.id)

                if user:
                    user.last_telegram_activity_at = datetime.utcnow()
                    db.session.commit()
                    logger.debug(f"[TELEGRAM ACTIVITY] Updated last_telegram_activity_at for user {user.username}")
        except Exception as e:
            logger.error(f"[TELEGRAM ACTIVITY] Error updating activity: {e}")


def _process_user_urls(user_data, base_url):
    """Profil resmi URL'sini absolute hale getir, geçersiz değerleri temizle"""
    for key in ('profileImage', 'profile_picture'):
        val = user_data.get(key)
        if not val or (isinstance(val, str) and val.strip() == ''):
            user_data[key] = None
        elif isinstance(val, str) and val.startswith('/'):
            user_data[key] = f"{base_url.rstrip('/')}{val}"
    return user_data


def ensure_user_stats(user):
    """
    Kullanıcının UserStats kaydını kontrol et ve yoksa oluştur
    ✅ FIX: Relationship yerine manuel query kullanarak circular import'tan kaçın
    """
    user_stats = UserStats.query.filter_by(user_id=user.id).first()
    
    if not user_stats:
        # Verify user exists in database before creating UserStats
        # This helps catch foreign key constraint issues early
        user_check = db.session.get(User, user.id)
        if not user_check:
            raise ValueError(f"User with ID {user.id} does not exist in database")
        
        try:
            user_stats = UserStats(user_id=user.id)
            db.session.add(user_stats)
            db.session.flush()
            logger.info(f"UserStats created for user {user.id}")
        except Exception as e:
            db.session.rollback()
            # Check if it's a foreign key constraint error
            error_str = str(e)
            if "foreign key" in error_str.lower() or "user_id_fkey" in error_str.lower():
                logger.error(f"Foreign key constraint error creating UserStats for user {user.id}: {e}")
                logger.error("This may indicate a database schema mismatch. The foreign key constraint may be pointing to the wrong table name.")
                # Try to verify user exists by querying directly
                user_exists = User.query.filter_by(id=user.id).first()
                if user_exists:
                    logger.error(f"User {user.id} exists in 'users' table, but foreign key constraint may be pointing to 'user' table instead.")
                raise ValueError(f"Database schema mismatch: Foreign key constraint error. User exists but constraint may be misconfigured.")
            raise
    
    return user_stats


def ensure_api_permissions(user_id):
    """
    Kullanıcının ApiPermission kaydını kontrol et ve yoksa oluştur
    """
    perm = ApiPermission.query.filter_by(user_id=user_id).first()
    if not perm:
        try:
            perm = ApiPermission(user_id=user_id)
            db.session.add(perm)
            db.session.flush()
            logger.info(f"ApiPermission created for user {user_id}")
        except Exception as e:
            db.session.rollback()
            logger.error(f"Error creating ApiPermission for user {user_id}: {e}")
            raise
    return perm


@user_bp.route("/user/me", methods=["GET"])
@token_required
def get_current_user(current_user):
    """
    Kullanıcının profil, istatistik ve tercihlerini tek seferde getirir
    Headers: Authorization: Bearer <token>
    Returns: { id, username, email, stats, preferences, ... }
    """
    try:
        user = current_user
        
        if not user:
            return jsonify({"message": "Kullanıcı bulunamadı"}), 404

        # Kullanıcı temel verileri
        user_data = user.to_dict(include_private=True)
        
        # ✅ FIX: Manuel query ile UserStats'ı al
        user_stats = UserStats.query.filter_by(user_id=user.id).first()
        
        if user_stats:
            # İstatistikler - Hem temel hem detaylı verileri birleştir
            stats_dict = user_stats.to_dict()
            user_data['stats'] = {
                **stats_dict,
                'streak': user.streak_count,
                'totalReads': user.total_reads,
                # Puan sistemi: Okuma * 10 + Seri * 5
                'points': (user.total_reads * 10) + (user.streak_count * 5),
            }
            
            # Gizlilik tercihleri
            user_data['preferences'] = {
                'isBioVisible': bool(user_stats.is_bio_visible),
                'isLocationVisible': bool(user_stats.is_location_visible),
                'isNameVisible': bool(user_stats.is_name_visible),
                'isUsernameVisible': bool(user_stats.is_username_visible),
                'isBirthDateVisible': bool(user_stats.is_birth_date_visible),
                'allowEmails': bool(user_stats.allow_emails),
                'isOnlineVisible': bool(user_stats.is_online_visible),
                'isPrivate': bool(user_stats.is_private)
            }
        else:
            # UserStats yoksa varsayılanlar
            user_data['stats'] = {
                'streak': 0,
                'totalReads': 0,
                'points': 0
            }
            user_data['preferences'] = {
                'isBioVisible': True,
                'isLocationVisible': True,
                'isNameVisible': True,
                'isUsernameVisible': True,
                'isBirthDateVisible': False,
                'allowEmails': False,
                'isOnlineVisible': True,
                'isPrivate': False
            }

        # API kullanım istatistikleri + rate limit bilgisi
        try:
            from backend.models.user import ApiPermission, ApiRequestLog
            from sqlalchemy import func as sqlfunc
            from datetime import datetime as _dt, timedelta as _td

            perm = ApiPermission.query.filter_by(user_id=user.id).first()
            # Dinamik limitleri al (rozet sayısına göre)
            lim_min, lim_hour = user.get_current_limits()
            
            # Eğer manuel bir izin (perm) tanımlanmışsa onu kullan (üstünlük manuel izinde)
            if perm and perm.rate_limit_per_minute:
                lim_min = perm.rate_limit_per_minute
            if perm and perm.rate_limit_per_hour:
                lim_hour = perm.rate_limit_per_hour

            EXCLUDE = '/api/user/me'
            now = _dt.utcnow()
            base_q = ApiRequestLog.query.filter(
                ApiRequestLog.user_id == user.id,
                ApiRequestLog.endpoint != EXCLUDE
            )
            cur_min  = base_q.filter(ApiRequestLog.created_at >= now - _td(minutes=1)).count()
            cur_hour = base_q.filter(ApiRequestLog.created_at >= now - _td(hours=1)).count()
            total    = base_q.count()

            pct_min  = 0 if lim_min  == 0 else min(round(cur_min  / lim_min  * 100), 100)
            pct_hour = 0 if lim_hour == 0 else min(round(cur_hour / lim_hour * 100), 100)

            last_req = base_q.order_by(ApiRequestLog.created_at.desc()).first()

            # Başarı oranı ve ortalama gecikme
            recent_all = base_q.order_by(ApiRequestLog.created_at.desc()).limit(100).all()
            success_count = sum(1 for r in recent_all if r.status_code and r.status_code < 400)
            success_rate  = round((success_count / len(recent_all)) * 100, 1) if recent_all else 100.0
            latencies     = [r.response_time_ms for r in recent_all if r.response_time_ms is not None]
            avg_latency   = round(sum(latencies) / len(latencies), 1) if latencies else 0.0

            # 14 günlük trafik verisi
            daily = []
            for i in range(13, -1, -1):
                day_start = (now - _td(days=i)).replace(hour=0, minute=0, second=0, microsecond=0)
                day_end   = day_start + _td(days=1)
                cnt = ApiRequestLog.query.filter(
                    ApiRequestLog.user_id == user.id,
                    ApiRequestLog.endpoint != EXCLUDE,
                    ApiRequestLog.created_at >= day_start,
                    ApiRequestLog.created_at <  day_end,
                ).count()
                daily.append({'date': day_start.strftime('%d %b'), 'requests': cnt})

            # Son 15 istek
            recent_15 = base_q.order_by(ApiRequestLog.created_at.desc()).limit(15).all()
            recent_requests = [{
                'endpoint': r.endpoint,
                'method':   r.method,
                'status':   r.status_code,
                'duration': r.response_time_ms,
                'time':     r.created_at.isoformat() if r.created_at else None,
            } for r in recent_15]

            user_data['api_usage'] = {
                'requests_per_minute': {'current': cur_min,  'limit': lim_min,  'percentage': pct_min},
                'requests_per_hour':   {'current': cur_hour, 'limit': lim_hour, 'percentage': pct_hour},
                'total_requests':  total,
                'last_request_at': last_req.created_at.isoformat() if last_req else None,
                'success_rate':    success_rate,
                'avg_latency':     avg_latency,
                'traffic_data':    daily,
                'recent_requests': recent_requests,
            }
        except Exception as usage_err:
            logger.warning(f"api_usage block error: {usage_err}")
            user_data['api_usage'] = {
                'requests_per_minute': {'current': 0, 'limit': 100,  'percentage': 0},
                'requests_per_hour':   {'current': 0, 'limit': 1000, 'percentage': 0},
                'total_requests': 0,
                'last_request_at': None,
                'success_rate':    100.0,
                'avg_latency':     0.0,
                'traffic_data':    [],
                'recent_requests': [],
            }
            # Fallback durumunda bile dinamik limitleri göstermeyi dene
            try:
                d_min, d_hour = user.get_current_limits()
                user_data['api_usage']['requests_per_minute']['limit'] = d_min
                user_data['api_usage']['requests_per_hour']['limit'] = d_hour
            except: pass

        # 🚀 Rozet ve Oyunlaştırma Verileri (Yeni rozet kontrolü)
        from backend.models.user import UserBadge, Badge
        new_badges_list = []
        user_badges = UserBadge.query.filter_by(user_id=user.id, is_celebrated=False).all()
        for ub in user_badges:
            badge = Badge.query.get(ub.badge_id)
            if badge:
                new_badges_list.append(badge.to_dict())
            ub.is_celebrated = True # Kutlandı işaretle
        
        if user_badges:
            try:
                from backend.extensions import db
                db.session.commit()
            except:
                db.session.rollback()

        user_data['new_badges'] = new_badges_list
        user_data['total_badges'] = UserBadge.query.filter_by(user_id=user.id).count()

        # URL'leri absolute hale getir
        user_data = _process_user_urls(user_data, request.url_root)

        return jsonify(user_data), 200
        
    except Exception as e:
        logger.error(f"Get current user error: {e}")
        return jsonify({"message": "Veri alınırken hata oluştu"}), 500


@user_bp.route("/user/export-data", methods=["GET"])
@token_required
def export_user_data(current_user):
    """
    Kullanıcının tüm verilerini dışa aktarmak için toplu olarak getirir
    Headers: Authorization: Bearer <token>
    Returns: { profile, stats, tasbihs, tasbih_sessions, hatim_parts, feedbacks, bug_reports, event_participations, export_info }
    """
    try:
        user = current_user
        
        if not user:
            return jsonify({"message": "Kullanıcı bulunamadı"}), 404

        from backend.models.tasbih import UserTasbih, TasbihSession
        from backend.models.hatim import HatimPart
        from backend.models.feedback import Feedback, BugReport
        from backend.models.event import EventParticipant

        # 1. Profil Bilgileri
        user_data = user.to_dict(include_private=True)
        
        # 2. İstatistikler
        user_stats = UserStats.query.filter_by(user_id=user.id).first()
        stats_data = user_stats.to_dict() if user_stats else {}
        
        # 3. Tesbih Verileri
        tasbihs = UserTasbih.query.filter_by(user_id=user.id).all()
        sessions = TasbihSession.query.filter_by(user_id=user.id).all()
        
        # 4. Hatim Katılımları (atanan_kullanici username ile eşleşebilir)
        hatim_parts = HatimPart.query.filter_by(atanan_kullanici=user.username).all()
        
        # 5. Geri Bildirimler & Hata Raporları
        feedbacks = Feedback.query.filter_by(user_id=user.id).all()
        bug_reports = BugReport.query.filter_by(user_id=user.id).all()
        
        # 6. Etkinlik Katılımları
        event_participations = EventParticipant.query.filter_by(user_id=user.id).all()
        
        export_data = {
            "profile": user_data,
            "stats": stats_data,
            "tasbihs": [t.to_dict() for t in tasbihs],
            "tasbih_sessions": [s.to_dict() for s in sessions],
            "hatim_parts": [p.to_dict() for p in hatim_parts],
            "feedbacks": [f.to_dict() for f in feedbacks],
            "bug_reports": [b.to_dict() for b in bug_reports],
            "event_participations": [p.to_dict() for p in event_participations],
            "export_info": {
                "date": datetime.utcnow().isoformat(),
                "app_version": "1.0.0",
                "total_items": len(tasbihs) + len(sessions) + len(hatim_parts) + 1
            }
        }
        
        return jsonify(export_data), 200
        
    except Exception as e:
        logger.error(f"Export user data error: {e}")
        return jsonify({"message": f"Veri toplama hatası: {str(e)}"}), 500


@user_bp.route("/user/export-data/email", methods=["POST"])
@token_required
def email_export_user_data(current_user):
    """
    Kullanıcının tüm verilerini derleyip e-posta olarak gönderir
    Headers: Authorization: Bearer <token>
    Returns: { success, message }
    """
    try:
        user = current_user
        if not user:
            return jsonify({"message": "Kullanıcı bulunamadı"}), 404

        if not user.email:
            return jsonify({"message": "Hesabınızda e-posta adresi tanımlı değil"}), 400

        # Verileri topla
        user_data = user.to_dict(include_private=True)
        user_stats = UserStats.query.filter_by(user_id=user.id).first()

        tasbihs = UserTasbih.query.filter_by(user_id=user.id).all()
        sessions = TasbihSession.query.filter_by(user_id=user.id).all()
        hatim_parts = HatimPart.query.filter_by(atanan_kullanici=user.username).all()
        feedbacks = Feedback.query.filter_by(user_id=user.id).all()
        bug_reports = BugReport.query.filter_by(user_id=user.id).all()
        event_participations = EventParticipant.query.filter_by(user_id=user.id).all()

        # İstatistik özetleri — doğrudan model attribute'lerinden oku
        s = user_stats  # kısaltma
        profile_name = f"{user_data.get('firstName', '')} {user_data.get('lastName', '')}".strip() or user.username
        export_date = datetime.utcnow().strftime('%d.%m.%Y %H:%M')

        # Profil avatarı: fotoğraf varsa CID embedding, yoksa baş harf avatarı
        initials = ''.join(w[0].upper() for w in profile_name.split()[:2] if w) or '?'
        avatar_color = user.profile_image_color or '#10B981'
        inline_images = {}

        # DEBUG: Profil fotoğrafı durumunu logla
        has_profile_image = bool(user.profile_image)
        logger.info(f"[EMAIL DEBUG] User {user.id} - has_profile_image: {has_profile_image}")
        if has_profile_image:
            logger.info(f"[EMAIL DEBUG] profile_image starts with: {user.profile_image[:50]}...")

        if user.profile_image and user.profile_image.startswith('data:image'):
            # Base64 data URI'yi parse et: data:image/jpeg;base64,/9j/4AAQ...
            try:
                logger.info(f"[EMAIL DEBUG] Parsing base64 image for user {user.id}")
                header, encoded = user.profile_image.split(',', 1)
                logger.info(f"[EMAIL DEBUG] Header: {header[:30]}..., encoded length: {len(encoded)}")
                mime_type = header.split(';')[0].split(':')[1] if ':' in header else 'image/jpeg'
                logger.info(f"[EMAIL DEBUG] Detected mime_type: {mime_type}")
                image_data = base64.b64decode(encoded)
                logger.info(f"[EMAIL DEBUG] Decoded image size: {len(image_data)} bytes")
                inline_images = {'avatar': (image_data, mime_type)}
                # CID referansı kullan (Gmail/Outlook uyumlu)
                avatar_html = f'<img src="cid:avatar" alt="{initials}" width="80" height="80" style="width:80px;height:80px;border-radius:50%;border:3px solid rgba(255,255,255,0.4);object-fit:cover;display:block;margin:0 auto 12px;" />'
                logger.info(f"[EMAIL DEBUG] Using CID avatar for user {user.id}")
            except Exception as img_err:
                logger.error(f"[EMAIL DEBUG] Profil fotoğrafı parse hatası: {img_err}")
                avatar_html = f'<div style="width:80px;height:80px;border-radius:50%;background:{avatar_color};border:3px solid rgba(255,255,255,0.4);display:flex;align-items:center;justify-content:center;margin:0 auto 12px;"><span style="color:#fff;font-size:28px;font-weight:700;line-height:80px;text-align:center;display:block;width:100%;">{initials}</span></div>'
        else:
            logger.info(f"[EMAIL DEBUG] No valid profile image for user {user.id}, using initials fallback")
            avatar_html = f'<div style="width:80px;height:80px;border-radius:50%;background:{avatar_color};border:3px solid rgba(255,255,255,0.4);display:flex;align-items:center;justify-content:center;margin:0 auto 12px;"><span style="color:#fff;font-size:28px;font-weight:700;line-height:80px;text-align:center;display:block;width:100%;">{initials}</span></div>'

        # HTML email oluştur
        subject = f"FİKİR - Kişisel Veri Raporunuz ({datetime.utcnow().strftime('%d.%m.%Y')})"

        stats_rows = ""
        stat_items = [
            ("Toplam Puan", s.total_points if s else 0),
            ("Günlük Seri", s.current_streak if s else 0),
            ("En Uzun Seri", s.longest_streak if s else 0),
            ("Toplam Tesbih", s.total_tasbih_count if s else 0),
            ("Toplam Dua", s.total_dua_reads if s else 0),
            ("Toplam Namaz", s.prayers_tracked if s else 0),
            ("Vaktinde Kılınan", s.prayers_on_time if s else 0),
            ("Kuran Sayfa", s.quran_pages_read if s else 0),
            ("Toplam Kuran Okuma", s.total_quran_reads if s else 0),
            ("Etkinlik Katılımı", s.activities_joined if s else 0),
            ("Hatim Tamamlama", s.hatim_completed if s else 0),
            ("Kullanım Süresi", f"{(s.total_time_spent or 0) // 60} dk" if s else "0 dk"),
        ]
        for label, value in stat_items:
            stats_rows += f"""
            <tr>
                <td style="padding: 10px 15px; border-bottom: 1px solid #f0f0f0; color: #4a5568;">{label}</td>
                <td style="padding: 10px 15px; border-bottom: 1px solid #f0f0f0; font-weight: 600; color: #1a202c; text-align: right;">{value}</td>
            </tr>"""

        activity_rows = ""
        detail_items = [
            ("Tesbih Kayıtları", len(tasbihs)),
            ("Tesbih Oturumları", len(sessions)),
            ("Hatim Cüzleri", len(hatim_parts)),
            ("Etkinlik Katılımları", len(event_participations)),
            ("Geri Bildirimler", len(feedbacks)),
            ("Hata Raporları", len(bug_reports)),
        ]
        for label, count in detail_items:
            activity_rows += f"""
            <tr>
                <td style="padding: 10px 15px; border-bottom: 1px solid #f0f0f0; color: #4a5568;">{label}</td>
                <td style="padding: 10px 15px; border-bottom: 1px solid #f0f0f0; font-weight: 600; color: #1a202c; text-align: right;">{count}</td>
            </tr>"""

        html_content = f"""
        <!DOCTYPE html>
        <html>
        <head>
            <meta charset="utf-8">
            <style>
                body {{ font-family: 'Segoe UI', Tahoma, Geneva, Verdana, sans-serif; line-height: 1.6; color: #333; background-color: #f4f7f6; margin: 0; padding: 0; }}
                .container {{ max-width: 650px; margin: 30px auto; background-color: #fff; border-radius: 12px; overflow: hidden; box-shadow: 0 4px 15px rgba(0,0,0,0.08); border: 1px solid #eee; }}
                .header {{ background: linear-gradient(135deg, #10b981 0%, #059669 100%); padding: 35px 20px; text-align: center; color: white; }}
                .header h1 {{ margin: 0; font-size: 24px; font-weight: 700; }}
                .header p {{ margin: 8px 0 0; opacity: 0.9; font-size: 14px; }}
                .content {{ padding: 30px; }}
                .section {{ margin-bottom: 25px; }}
                .section-title {{ font-size: 16px; font-weight: 700; color: #1b5e20; margin-bottom: 12px; padding-bottom: 8px; border-bottom: 2px solid #e8f5e9; }}
                table {{ width: 100%; border-collapse: collapse; border-radius: 8px; overflow: hidden; background: #fafafa; }}
                .footer {{ padding: 20px; text-align: center; background-color: #fafafa; border-top: 1px solid #f0f0f0; color: #718096; font-size: 12px; }}
            </style>
        </head>
        <body>
            <div class="container">
                <div class="header">
                    {avatar_html}
                    <h1>Kişisel Veri Raporunuz</h1>
                    <p>{profile_name} &bull; @{user.username}</p>
                </div>
                <div class="content">
                    <div class="section">
                        <div class="section-title">👤 Profil Bilgileri</div>
                        <table>
                            <tr><td style="padding:10px 15px; border-bottom:1px solid #f0f0f0; color:#4a5568;">Ad Soyad</td><td style="padding:10px 15px; border-bottom:1px solid #f0f0f0; font-weight:600; text-align:right;">{profile_name}</td></tr>
                            <tr><td style="padding:10px 15px; border-bottom:1px solid #f0f0f0; color:#4a5568;">Kullanıcı Adı</td><td style="padding:10px 15px; border-bottom:1px solid #f0f0f0; font-weight:600; text-align:right;">@{user.username}</td></tr>
                            <tr><td style="padding:10px 15px; border-bottom:1px solid #f0f0f0; color:#4a5568;">E-posta</td><td style="padding:10px 15px; border-bottom:1px solid #f0f0f0; font-weight:600; text-align:right;">{user.email}</td></tr>
                            <tr><td style="padding:10px 15px; color:#4a5568;">Üniversite</td><td style="padding:10px 15px; font-weight:600; text-align:right;">{user_data.get('university', '-') or '-'}</td></tr>
                        </table>
                    </div>
                    <div class="section">
                        <div class="section-title">📊 İstatistikler</div>
                        <table>{stats_rows}</table>
                    </div>
                    <div class="section">
                        <div class="section-title">📋 Veri Detayları</div>
                        <table>{activity_rows}</table>
                    </div>
                </div>
                <div class="footer">
                    <p>Bu rapor <strong>{export_date}</strong> tarihinde oluşturulmuştur.</p>
                    <p>&copy; {datetime.utcnow().year} Fikir Öğrenci Topluluğu. Tüm hakları saklıdır.</p>
                    <p style="font-size:11px; margin-top:8px; opacity:0.7;">Bu e-posta FİKİR uygulaması üzerinden talep edilmiştir.</p>
                </div>
            </div>
        </body>
        </html>
        """

        success = send_email_via_smtp(user.email, subject, html_content, user.id, inline_images)

        if success:
            logger.info(f"Export data email sent to {user.email}")
            return jsonify({
                "success": True,
                "message": f"Veri raporunuz {user.email} adresine gönderildi."
            }), 200
        else:
            return jsonify({
                "success": False,
                "message": "E-posta gönderilirken bir hata oluştu."
            }), 500

    except Exception as e:
        logger.error(f"Email export user data error: {e}")
        return jsonify({"message": f"E-posta gönderme hatası: {str(e)}"}), 500


@user_bp.route("/user/update", methods=["PUT"])
@token_required
def update_user_profile(current_user):
    """
    Kullanıcı profilini ve ayarlarını günceller
    Headers: Authorization: Bearer <token>
    Body: { username?, firstName?, lastName?, bio?, university?, ... }
    """
    try:
        user = current_user
        
        if not user:
            return jsonify({"message": "Kullanıcı bulunamadı"}), 404

        # ✅ FIX: UserStats'ı sağla
        user_stats = ensure_user_stats(user)

        data = request.get_json()

        # --- 1. Temel Profil Bilgileri ---
        
        # Username güncelleme
        if "username" in data and data["username"]:
            new_username = data["username"].strip()
            
            if len(new_username) < 3:
                return jsonify({"message": "Kullanıcı adı en az 3 karakter olmalı"}), 400
            
            if new_username != user.username:
                existing = User.query.filter_by(username=new_username).first()
                if existing:
                    return jsonify({"message": "Bu kullanıcı adı kullanımda"}), 409
                user.username = new_username
        
        # İsim bilgileri
        if "firstName" in data:
            user.first_name = data["firstName"].strip() if data["firstName"] else None
        if "lastName" in data:
            user.last_name = data["lastName"].strip() if data["lastName"] else None
        
        # Full name (backward compatibility) - Split into first and last if provided
        if "name" in data and data["name"]:
            full_name_input = data["name"].strip()
            name_parts = full_name_input.split(' ', 1)
            user.first_name = name_parts[0]
            if len(name_parts) > 1:
                user.last_name = name_parts[1]
            else:
                user.last_name = ""
        
        # Biyografi
        if "bio" in data:
            bio_text = data["bio"].strip() if data["bio"] else None
            if bio_text and len(bio_text) > 500:
                return jsonify({"message": "Biyografi en fazla 500 karakter olabilir"}), 400
            user.bio = bio_text
        
        # Lokasyon
        if "location" in data:
            user.location = data["location"].strip() if data["location"] else None
            
        # Profil Resmi Rengi
        if "profileImageColor" in data:
            user.profile_image_color = data["profileImageColor"]
        elif "profile_image_color" in data:
            user.profile_image_color = data["profile_image_color"]
            
        # Cinsiyet
        if "gender" in data:
            user.gender = data["gender"]
        
        # --- 2. Eğitim Bilgileri ---
        if "university" in data:
            user.university = data["university"].strip() if data["university"] else None
        if "faculty" in data:
            user.faculty = data["faculty"].strip() if data["faculty"] else None
        if "department" in data:
            user.department = data["department"].strip() if data["department"] else None
        if "classYear" in data:
            user.class_year = data["classYear"].strip() if data["classYear"] else None
        if "studentNo" in data:
            student_no = data["studentNo"].strip() if data["studentNo"] else None
            if student_no:
                # Öğrenci numarası benzersizlik kontrolü
                if student_no != user.student_no:
                    existing = User.query.filter_by(student_no=student_no).first()
                    if existing:
                        return jsonify({"message": "Bu öğrenci numarası zaten kayıtlı"}), 409
            user.student_no = student_no
        
        # --- 3. Kişisel Bilgiler ---
        if "birthDate" in data:
            from datetime import datetime
            try:
                if data["birthDate"]:
                    # YYYY-MM-DD formatında date'e çevir
                    if isinstance(data["birthDate"], str):
                        user.birth_date = datetime.strptime(data["birthDate"], "%Y-%m-%d").date()
                    else:
                        user.birth_date = data["birthDate"]
                else:
                    user.birth_date = None
            except ValueError:
                return jsonify({"message": "Geçersiz tarih formatı (YYYY-MM-DD)"}), 400
        
        # --- 4. Gizlilik Ayarları ---
        def to_int(val):
            """Boolean'ı integer'a çevir (database için)"""
            return 1 if val else 0

        if "isBioVisible" in data:
            user_stats.is_bio_visible = to_int(data["isBioVisible"])
        if "isLocationVisible" in data:
            user_stats.is_location_visible = to_int(data["isLocationVisible"])
        if "isNameVisible" in data:
            user_stats.is_name_visible = to_int(data["isNameVisible"])
        if "isUsernameVisible" in data:
            user_stats.is_username_visible = to_int(data["isUsernameVisible"])
        if "isBirthDateVisible" in data:
            user_stats.is_birth_date_visible = to_int(data["isBirthDateVisible"])
        if "allowEmails" in data:
            user_stats.allow_emails = to_int(data["allowEmails"])
        if "isOnlineVisible" in data:
            user_stats.is_online_visible = to_int(data["isOnlineVisible"])
        if "isPrivate" in data:
            user_stats.is_private = to_int(data["isPrivate"])
        
        # --- 5. Bildirim Ayarları (User tablosunda) ---
        if "emailNotificationsEnabled" in data:
            user.email_notifications_enabled = bool(data["emailNotificationsEnabled"])
        if "privateProfile" in data:
            user.private_profile = bool(data["privateProfile"])
            # Sync with UserStats
            user_stats.is_private = 1 if user.private_profile else 0

        # Sync back if isPrivate key was used but privateProfile wasn't (e.g. from legacy clients)
        if "isPrivate" in data and "privateProfile" not in data:
             user.private_profile = bool(user_stats.is_private)

        # --- 6. 2FA Ayarları ---
        if "two_fa_method" in data:
            method = str(data["two_fa_method"]).strip().lower()
            if method in ["email", "telegram", "push"]:
                if method == "telegram" and not user.telegram_id:
                    return jsonify({"message": "Telegram 2FA'yı seçebilmek için önce Telegram hesabınızı bağlamalısınız."}), 400
                user.two_fa_method = method
        elif "twoFaMethod" in data:
            method = str(data["twoFaMethod"]).strip().lower()
            if method in ["email", "telegram", "push"]:
                if method == "telegram" and not user.telegram_id:
                    return jsonify({"message": "Telegram 2FA'yı seçebilmek için önce Telegram hesabınızı bağlamalısınız."}), 400
                user.two_fa_method = method

        db.session.commit()
        
        # Güncel veriyi dön
        user_response = user.to_dict(include_private=True)
        user_response['preferences'] = {
            'isBioVisible': bool(user_stats.is_bio_visible),
            'isLocationVisible': bool(user_stats.is_location_visible),
            'isNameVisible': bool(user_stats.is_name_visible),
            'isUsernameVisible': bool(user_stats.is_username_visible),
            'isBirthDateVisible': bool(user_stats.is_birth_date_visible),
            'allowEmails': bool(user_stats.allow_emails),
            'isOnlineVisible': bool(user_stats.is_online_visible),
            'isPrivate': bool(user_stats.is_private)
        }

        # URL'leri absolute hale getir
        user_response = _process_user_urls(user_response, request.url_root)

        logger.info(f"Profile updated for user {user.username}")
        return jsonify({
            "message": "Profil başarıyla güncellendi",
            "user": user_response
        }), 200

    except Exception as e:
        db.session.rollback()
        logger.error(f"Profile update error: {e}")
        return jsonify({"message": "Profil güncellenirken hata oluştu"}), 500


@user_bp.route('/user/change-password', methods=['PUT', 'POST'])
@token_required
def change_password(current_user):
    """
    Şifre değiştir (mevcut şifre gerekli)
    Headers: Authorization: Bearer <token>
    Body: { "currentPassword": "old123", "newPassword": "new456" }
    """
    try:
        user = current_user
        
        if not user:
            return jsonify({'message': 'Kullanıcı bulunamadı'}), 404

        data = request.get_json()
        current_password = data.get('currentPassword')
        new_password = data.get('newPassword')

        # Şifresi olan kullanıcılar için mevcut şifre zorunlu
        if user.has_password:
            if not current_password:
                return jsonify({'message': 'Mevcut şifrenizi girmeniz gerekiyor'}), 400
            if not user.check_password(current_password):
                return jsonify({'message': 'Mevcut şifre hatalı'}), 403
        
        if not new_password:
            return jsonify({'message': 'Yeni şifre gerekli'}), 400

        # Yeni şifre güvenlik kontrolü
        if not is_strong_password(new_password):
            return jsonify({
                'message': 'Yeni şifre en az 8 karakter olmalı ve büyük harf, küçük harf ve rakam içermelidir'
            }), 400
        
        # Yeni şifre eski ile aynı olamaz
        if user.check_password(new_password):
            return jsonify({'message': 'Yeni şifre mevcut şifre ile aynı olamaz'}), 400

        # Şifreyi güncelle
        user.set_password(new_password)
        db.session.commit()
        
        logger.info(f"Password changed for user {user.username}")
        return jsonify({'message': 'Şifre başarıyla değiştirildi'}), 200
        
    except Exception as e:
        db.session.rollback()
        logger.error(f"Change password error: {e}")
        return jsonify({'message': 'Şifre değiştirilirken hata oluştu'}), 500


@user_bp.route('/user/request-delete-2fa', methods=['POST'])
@token_required
def request_delete_2fa(current_user):
    """Hesap silme işlemi için doğrulama kodu gönder (Her zaman izin verilir)"""
    try:
        from backend.services.two_factor_service import initiate_2fa
        result = initiate_2fa(current_user.id, current_user.email, current_user.full_name or current_user.username)
        status = 200 if result['success'] else 500
        return jsonify(result), status
    except Exception as e:
        logger.error(f'Request delete 2FA error: {e}')
        return jsonify({'message': 'Hata oluştu'}), 500


@user_bp.route('/user/delete', methods=['DELETE'])
@token_required
def delete_account(current_user):
    """
    Hesabı sil (şifre + captcha + opsiyonel 2FA doğrulamalı)
    Body: { "password", "scope": "quran_api"|"full",
            "captcha_session_id", "captcha_code", "two_fa_code" (2FA aktifse) }
    """
    try:
        user = current_user

        if not user:
            return jsonify({'message': 'Kullanıcı bulunamadı'}), 404

        data = request.get_json() or {}
        password = data.get('password')
        scope = data.get('scope', 'full')  # 'quran_api' | 'full'
        captcha_session_id = data.get('captcha_session_id')
        captcha_code = data.get('captcha_code')
        two_fa_code = data.get('two_fa_code')

        if user.has_password:
            if not password:
                return jsonify({'message': 'Şifre gerekli'}), 400
            # Şifreyi doğrula
            if not user.check_password(password):
                return jsonify({'message': 'Şifre hatalı. Hesap silinemedi.'}), 403

        if not captcha_session_id or not captcha_code:
            return jsonify({'message': 'CAPTCHA doğrulaması gerekli'}), 400

        # CAPTCHA doğrula
        from backend.services.captcha_service import verify_captcha
        if not verify_captcha(captcha_session_id, captcha_code):
            return jsonify({'message': 'CAPTCHA kodu hatalı'}), 400

        # Doğrulama kodu kontrolü (Email kodu her durumda zorunlu)
        if not two_fa_code:
            return jsonify({'message': 'E-posta doğrulama kodu gerekli'}), 400
        from backend.services.two_factor_service import verify_2fa_code
        if not verify_2fa_code(user.id, two_fa_code):
            return jsonify({'message': 'Doğrulama kodu hatalı veya süresi dolmuş'}), 400

        username = user.username
        email = user.email
        user_id = user.id

        # ── KAPSAM: sadece Quran API erişimini iptal et ──────────────────
        if scope == 'quran_api':
            from sqlalchemy import text
            # Analytics loglarını temizle (Tablo yoksa hata verme)
            try:
                db.session.execute(text("DELETE FROM api_request_log WHERE user_id = :uid"), {'uid': user_id})
            except Exception as e:
                db.session.rollback()
                logger.warning(f"Could not clean api_request_log: {e}")
            
            # Yetkileri sil
            try:
                perm = ApiPermission.query.filter_by(user_id=user_id).first()
                if perm:
                    db.session.delete(perm)
            except Exception as e:
                db.session.rollback()
                logger.warning(f"Could not clean api_permission: {e}")
                
            user.api_key = None
            db.session.commit()
            logger.info(f'Quran API access revoked: {username} ({email})')
            return jsonify({'message': 'Quran API erişiminiz başarıyla kaldırıldı'}), 200

        # ── KAPSAM: tam hesap silme ───────────────────────────────────────
        # SİLME İŞLEMLERİ: Foreign Key kısıtlamalarına takılmamak için ilişkili tabloları temizle
        from sqlalchemy import text
        
        # 1. Silinecek Tablolar (user_id bazlı)
        tables_to_delete = [
            "device_tokens", "user_session", "user_stats", "user_activity_log",
            "leaderboard", "leaderboard_history", "user_book", "user_qada",
            "user_qada_daily", "user_prayer_daily", "user_tasbih", "tasbih_session",
            "user_badge", "hatim_join_request", "event_participants", 
            "routine_participants", "question_votes", "question_comments", 
            "questions", "feedbacks", "event_photo_favorites", "event_photo_comments",
            "api_request_log", "api_permission"
        ]
        
        for table in tables_to_delete:
            try:
                db.session.execute(text(f"DELETE FROM {table} WHERE user_id = :uid"), {'uid': user_id})
                db.session.commit()
            except Exception as e:
                db.session.rollback()
                logger.warning(f"Could not clean table {table}: {e}")

        # 2. Güncellenecek Tablolar (user_id NULL yapılacak)
        updates = [
            ("hatim_part", "atanan_kullanici_id"),
            ("events", "created_by"),
            ("routines", "created_by"),
            ("announcements", "created_by")
        ]
        
        for table, col in updates:
            try:
                if table == "hatim_part":
                    db.session.execute(text(f"UPDATE {table} SET atanan_kullanici = NULL, atanan_kullanici_id = NULL, durum = 'Boş', alinma_tarihi = NULL, okunma_tarihi = NULL WHERE atanan_kullanici_id = :uid"), {'uid': str(user_id)})
                else:
                    db.session.execute(text(f"UPDATE {table} SET {col} = NULL WHERE {col} = :uid"), {'uid': user_id})
                db.session.commit()
            except Exception as e:
                db.session.rollback()
                logger.warning(f"Could not update table {table}: {e}")
        
        # Kullanıcıyı sil
        db.session.delete(user)
        db.session.commit()
        
        logger.info(f"Account deleted: {username} ({email})")
        return jsonify({'message': 'Hesabınız başarıyla silindi'}), 200
        
    except Exception as e:
        db.session.rollback()
        logger.error(f"Delete account error: {e}")
        return jsonify({'message': 'Hesap silinirken hata oluştu'}), 500


@user_bp.route('/user/profile-image', methods=['POST'])
@token_required
def upload_profile_image(current_user):
    """
    Profil resmi yükle - Base64 olarak veritabanına kaydeder
    Headers: Authorization: Bearer <token>
    Form-data: profileImage (file)
    """
    try:
        user = current_user
        
        if not user:
            return jsonify({'message': 'Kullanıcı bulunamadı'}), 404

        # Dosya kontrolü
        if 'profileImage' not in request.files:
            return jsonify({'message': 'Dosya bulunamadı'}), 400
        
        file = request.files['profileImage']
        
        if file.filename == '':
            return jsonify({'message': 'Dosya seçilmedi'}), 400
        
        # Dosya uzantısı kontrolü
        import base64
        
        allowed_extensions = {'png', 'jpg', 'jpeg', 'gif', 'webp'}
        file_ext = file.filename.rsplit('.', 1)[1].lower() if '.' in file.filename else None
        
        if not file_ext or file_ext not in allowed_extensions:
            return jsonify({'message': 'Geçersiz dosya formatı. İzin verilenler: png, jpg, jpeg, gif, webp'}), 400
        
        # MIME type belirle
        mime_types = {
            'png': 'image/png',
            'jpg': 'image/jpeg',
            'jpeg': 'image/jpeg',
            'gif': 'image/gif',
            'webp': 'image/webp'
        }
        mime_type = mime_types.get(file_ext, 'image/jpeg')
        
        # Dosyayı oku ve base64'e çevir
        file_data = file.read()
        
        # Dosya boyutu kontrolü (5MB limit)
        if len(file_data) > 5 * 1024 * 1024:
            return jsonify({'message': 'Dosya boyutu 5MB\'dan büyük olamaz'}), 400
        
        base64_data = base64.b64encode(file_data).decode('utf-8')
        
        # Data URI formatında kaydet
        data_uri = f"data:{mime_type};base64,{base64_data}"
        
        # Veritabanına kaydet
        user.profile_image = data_uri
        user.updated_at = datetime.utcnow()
        
        db.session.commit()
        
        logger.info(f"Profile image uploaded (base64) for user {user.username}")
        return jsonify({
            'message': 'Profil resmi başarıyla yüklendi',
            'imageUrl': data_uri,
            'profileImage': data_uri
        }), 200
        
    except Exception as e:
        db.session.rollback()
        logger.error(f"Upload profile image error: {e}")
        import traceback
        traceback.print_exc()
        return jsonify({'message': 'Resim yüklenirken hata oluştu'}), 500


@user_bp.route('/user/profile-image', methods=['DELETE'])
@token_required
def delete_profile_image(current_user):
    """
    Profil resmini sil (veritabanında null yapar)
    Headers: Authorization: Bearer <token>
    """
    try:
        user = current_user
        
        if not user:
            return jsonify({'message': 'Kullanıcı bulunamadı'}), 404

        # Veritabanında resmi temizle
        user.profile_image = None
        user.updated_at = datetime.utcnow()
        
        db.session.commit()
        
        logger.info(f"Profile image deleted for user {user.username}")
        return jsonify({
            'success': True,
            'message': 'Profil resmi başarıyla silindi'
        }), 200
        
    except Exception as e:
        db.session.rollback()
        logger.error(f"Delete profile image error: {e}")
        return jsonify({'message': 'Resim silinirken hata oluştu'}), 500


@user_bp.route('/user/profile/<identifier>', methods=['GET'])
def get_user_public_profile(identifier):
    """
    Başka bir kullanıcının public profilini görüntüle
    Identifier: ID (int) veya Username (str)
    NOT: Gizlilik ayarlarına göre filtrelenir
    """
    try:
        # Identifier tipine göre kullanıcıyı bul
        if identifier.isdigit():
            user = db.session.get(User, int(identifier))
        else:
            user = User.query.filter_by(username=identifier).first()
        
        if not user:
            return jsonify({'message': 'Kullanıcı bulunamadı'}), 404
        
        # Hesap aktif değilse gösterme
        if not user.is_active:
            return jsonify({'message': 'Kullanıcı bulunamadı'}), 404
        
        # UserStats'ı al
        user_stats = UserStats.query.filter_by(user_id=user.id).first()
        
        # Profil private ise ve gizlilik ayarı varsa kısıtlı bilgi dön
        if user.private_profile or (user_stats and user_stats.is_private):
            return jsonify({
                'id': user.id,
                'username': user.username,
                'profileImage': None, # Gizli hesapta resim gizleniyor
                'isPrivate': True,
                'fullName': 'Gizli Hesap',
                'streakCount': 0,
                'totalReads': 0
            }), 200
        
        # Public profil bilgileri
        profile_data = {
            'id': user.id,
            'username': user.username,
            'name': user.full_name if (not user_stats or user_stats.is_name_visible) else None,
            'firstName': user.first_name if (not user_stats or user_stats.is_name_visible) else None,
            'lastName': user.last_name if (not user_stats or user_stats.is_name_visible) else None,
            'fullName': user.full_name or user.username,
            'bio': user.bio if (not user_stats or user_stats.is_bio_visible) else None,
            'location': user.location if (not user_stats or user_stats.is_location_visible) else None,
            'university': user.university,
            'profileImage': user.profile_image,
            'profileImageColor': user.profile_image_color,
            'streakCount': user.streak_count,
            'totalReads': user.total_reads,
            'isPrivate': False,
            'joinDate': user.join_date.isoformat() if user.join_date else None
        }
        
        # None değerleri temizle (bazılarını UI bekleyebilir, o yüzden dikkatli ol)
        return jsonify(profile_data), 200
        
    except Exception as e:
        logger.error(f"Get public profile error: {e}")
        return jsonify({'message': 'Profil alınırken hata oluştu'}), 500


@user_bp.route('/users', methods=['GET'])
def get_all_users():
    """
    Tüm aktif kullanıcıları listele (public profiller)
    Query params: page, limit, search
    """
    try:
        # Pagination
        page = request.args.get('page', 1, type=int)
        limit = request.args.get('limit', 20, type=int)
        search = request.args.get('search', '', type=str)
        
        # Query
        query = User.query.filter_by(is_active=True)
        
        # Search
        if search:
            search_pattern = f"%{search}%"
            query = query.filter(
                (User.username.ilike(search_pattern)) |
                (User.name.ilike(search_pattern)) |
                (User.first_name.ilike(search_pattern)) |
                (User.last_name.ilike(search_pattern))
            )
        
        # Execute with pagination
        total = query.count()
        users = query.offset((page - 1) * limit).limit(limit).all()
        
        # Format response (gizlilik ayarlarına göre)
        users_data = []
        for user in users:
            user_stats = UserStats.query.filter_by(user_id=user.id).first()
            
            # Private profile ise sadece minimum bilgi
            if user.private_profile or (user_stats and user_stats.is_private):
                users_data.append({
                    'id': user.id,
                    'username': user.username if (user_stats and user_stats.is_username_visible) else f"User{user.id}",
                    'profileImage': user.profile_image,
                    'isPrivate': True
                })
            else:
                users_data.append({
                    'id': user.id,
                    'username': user.username,
                    'name': user.full_name if (not user_stats or user_stats.is_name_visible) else None,
                    'profileImage': user.profile_image,
                    'streakCount': user.streak_count,
                    'isPrivate': False
                })
        
        return jsonify({
            'users': users_data,
            'total': total,
            'page': page,
            'limit': limit,
            'totalPages': (total + limit - 1) // limit
        }), 200
        
    except Exception as e:
        logger.error(f"Get all users error: {e}")
        return jsonify({'message': 'Kullanıcılar alınırken hata oluştu'}), 500


@user_bp.route('/user/settings', methods=['GET', 'PUT'])
@token_required
def user_settings(current_user):
    """
    Kullanıcı uygulama ayarlarını getir/güncelle
    GET: Mevcut ayarları döndür
    PUT: Ayarları güncelle
    Body: {
        "prayerNotifications": true,
        "hadisNotifications": true,
        "activityNotifications": true,
        "emailNotifications": true,
        "profileVisible": true,
        "locationVisible": false,
        "birthDateVisible": false,
        "darkMode": true,
        "language": "tr",
        "prayerMethod": "MUS",
        "location": "Istanbul",
        "autoRefresh": true,
        "hapticFeedback": true
    }
    """
    try:
        user = current_user
        
        if not user:
            return jsonify({"message": "Kullanıcı bulunamadı"}), 404

        user_stats = ensure_user_stats(user)

        if request.method == 'GET':
            # Mevcut ayarları döndür
            settings = {
                "prayerNotifications": True,  # Varsayılan
                "hadisNotifications": True,
                "activityNotifications": True,
                "emailNotifications": bool(user.email_notifications_enabled),
                "profileVisible": not bool(user_stats.is_private) if user_stats else True,
                "locationVisible": bool(user_stats.is_location_visible) if user_stats else False,
                "birthDateVisible": bool(user_stats.is_birth_date_visible) if user_stats else False,
                "darkMode": True,  # Varsayılan
                "language": "tr",
                "prayerMethod": "MUS",
                "location": user.location or "Istanbul",
                "autoRefresh": True,
                "hapticFeedback": True,
            }
            return jsonify({"success": True, "settings": settings}), 200

        elif request.method == 'PUT':
            # Ayarları güncelle
            data = request.get_json()
            
            # Bildirim ayarları
            if "emailNotifications" in data:
                user.email_notifications_enabled = bool(data["emailNotifications"])
            
            # Gizlilik ayarları
            if "profileVisible" in data:
                user_stats.is_private = 0 if data["profileVisible"] else 1
                user.private_profile = bool(user_stats.is_private) # Sync
            if "locationVisible" in data:
                user_stats.is_location_visible = 1 if data["locationVisible"] else 0
            if "birthDateVisible" in data:
                user_stats.is_birth_date_visible = 1 if data["birthDateVisible"] else 0
            
            # Lokasyon güncelleme
            if "location" in data:
                user.location = data["location"].strip() if data["location"] else None

            db.session.commit()
            
            logger.info(f"Settings updated for user {user.username}")
            return jsonify({
                "success": True,
                "message": "Ayarlar başarıyla güncellendi"
            }), 200

    except Exception as e:
        db.session.rollback()
        logger.error(f"Settings error: {e}")
        return jsonify({"success": False, "message": "Ayarlar işlenirken hata oluştu"}), 500


@user_bp.route('/user/push-token', methods=['POST'])
@token_required
def save_push_token(current_user):
    """
    Kullanıcının Expo push notification token'ını kaydet
    Headers: Authorization: Bearer <token>
    Body: { "pushToken": "ExponentPushToken[...]", "platform": "ios|android" (opsiyonel) }
    """
    try:
        user = current_user
        
        if not user:
            return jsonify({'message': 'Kullanıcı bulunamadı'}), 404

        data = request.get_json() or {}
        push_token = data.get('pushToken')
        platform = data.get('platform')

        if not push_token:
            return jsonify({'message': 'Push token gerekli'}), 400

        # Token formatı kontrolü
        if not push_token.startswith('ExponentPushToken'):
            return jsonify({'message': 'Geçersiz push token formatı'}), 400

        # 1) User tablosunda ana push token alanını güncelle
        user.push_token = push_token

        # 2) DeviceToken tablosunda upsert + kullanıcıya bağlama (push_2fa fallback için kritik)
        device = DeviceToken.query.filter_by(token=push_token).first()
        if not device:
            device = DeviceToken(token=push_token, user_id=user.id, platform=platform)
            db.session.add(device)
            logger.info(f"[PUSH] New device token linked to user {user.id}: {push_token[:20]}...")
        else:
            device.user_id = user.id
            if platform:
                device.platform = platform
            device.is_active = True
            device.last_seen = datetime.utcnow()
            logger.info(f"[PUSH] Existing device token re-linked to user {user.id}: {push_token[:20]}...")

        db.session.commit()
        
        logger.info(f"Push token saved for user {user.username}")
        return jsonify({
            'success': True,
            'message': 'Push token başarıyla kaydedildi'
        }), 200
        
    except Exception as e:
        db.session.rollback()
        logger.error(f"Save push token error: {e}")
        return jsonify({'success': False, 'message': 'Push token kaydedilirken hata oluştu'}), 500


@user_bp.route('/push/register', methods=['POST'])
def register_device_token():
    """
    Anonim cihaz token'ını kaydet veya güncelle.
    Body: { "pushToken": "ExponentPushToken[...]", "platform": "ios|android" }
    """
    try:
        data = request.get_json()
        push_token = data.get('pushToken')
        platform = data.get('platform')

        if not push_token:
            return jsonify({'message': 'Push token gerekli'}), 400

        if not push_token.startswith('ExponentPushToken'):
            return jsonify({'message': 'Geçersiz push token formatı'}), 400

        # Token daha önce kaydedilmiş mi?
        device = DeviceToken.query.filter_by(token=push_token).first()
        
        if not device:
            device = DeviceToken(token=push_token, platform=platform)
            db.session.add(device)
            logger.info(f"New anonymous device registered: {push_token[:20]}...")
        else:
            device.platform = platform
            device.last_seen = datetime.utcnow()
            logger.info(f"Existing device updated: {push_token[:20]}...")

        db.session.commit()
        
        return jsonify({
            'success': True,
            'message': 'Cihaz başarıyla kaydedildi'
        }), 200
        
    except Exception as e:
        db.session.rollback()
        logger.error(f"Register device token error: {e}")
        return jsonify({'success': False, 'message': 'Cihaz kaydedilirken hata oluştu'}), 500


@user_bp.route('/user/permissions', methods=['GET'])
@token_required
def get_user_permissions(current_user):
    """
    Kullanıcının API erişim izinlerini döndür.
    Headers: Authorization: Bearer <token>
    """
    try:
        user = current_user
        if not user:
            return jsonify({"message": "Kullanıcı bulunamadı"}), 404
            
        # API Permissions'ı oluştur veya getir
        perm = ensure_api_permissions(user.id)
        db.session.commit()
        
        return jsonify({
            "success": True,
            "permissions": perm.to_dict()
        }), 200
    except Exception as e:
        logger.error(f"Get permissions error: {e}")
        return jsonify({"message": "İzinler alınırken hata oluştu"}), 500


@user_bp.route('/user/permissions', methods=['PUT'])
@token_required
def update_user_permissions(current_user):
    """
    Kullanıcının API erişim izinlerini günceller.
    Headers: Authorization: Bearer <token>
    Body: {"read": true, "audio": true, "stats": false}
    """
    try:
        user = current_user
        if not user:
            return jsonify({"message": "Kullanıcı bulunamadı"}), 404
            
        data = request.get_json()
        if not data:
            return jsonify({"message": "Geçersiz veri"}), 400
            
        perm = ensure_api_permissions(user.id)
        
        if "read" in data:
            perm.perm_read = bool(data["read"])
        if "audio" in data:
            perm.perm_audio = bool(data["audio"])
        if "stats" in data:
            perm.perm_stats = bool(data["stats"])
            
        db.session.commit()
        
        logger.info(f"API Permissions updated for user {user.username}")
        return jsonify({
            "success": True,
            "message": "İzinler başarıyla güncellendi",
            "permissions": perm.to_dict()
        }), 200
        
    except Exception as e:
        db.session.rollback()
        logger.error(f"Update permissions error: {e}")
        return jsonify({"message": "İzinler güncellenirken hata oluştu"}), 500
        # 32 karakterli güvenli rastgele anahtar oluştur (64 karakter hex) + 'fikir-' prefix
        import secrets
        from backend.models.user import BlacklistedToken
        
        while True:
            api_key = 'fikir-' + secrets.token_hex(32)
            # Hem User tablosunda hem de Kara Listede benzersiz mi?
            exists_in_user = User.query.filter_by(api_key=api_key).first()
            exists_in_blacklist = BlacklistedToken.query.filter_by(token=api_key).first()
            if not exists_in_user and not exists_in_blacklist:
                break
        
        current_user.api_key = api_key
        current_user.api_permissions = {
            'role': 'developer',
            'quran_access': 'full',
            'created_at': datetime.utcnow().isoformat()
        }
        
        db.session.commit()
        
        logger.info(f"API Key generated for user {current_user.username}")
        return jsonify({
            'success': True,
            'message': 'API Key başarıyla oluşturuldu',
            'apiKey': api_key
        }), 200
        
    except Exception as e:
        db.session.rollback()
        logger.error(f"Generate API Key error: {e}")
        return jsonify({'message': 'Anahtar oluşturulurken hata oluştu'}), 500


@user_bp.route('/user/api-key', methods=['DELETE'])
@token_required
def revoke_api_key(current_user):
    """API Key'i iptal eder (siler)"""
    try:
        from backend.models.user import BlacklistedToken
        
        old_token = current_user.api_key
        if old_token:
            # 🚀 KARA LİSTEYE EKLE (Bir daha asla kullanılamasın)
            blacklisted = BlacklistedToken(token=old_token, reason="User revoked")
            db.session.add(blacklisted)

        current_user.api_key = None
        current_user.api_permissions = None
        
        db.session.commit()
        
        logger.info(f"API Key revoked for user {current_user.username}")
        return jsonify({
            'success': True,
            'message': 'API Key başarıyla iptal edildi'
        }), 200
        
    except Exception as e:
        db.session.rollback()
        logger.error(f"Revoke API Key error: {e}")
        return jsonify({'message': 'Anahtar iptal edilirken hata oluştu'}), 500

@user_bp.route('/sessions', methods=['GET'])
@token_required
def get_user_sessions(current_user):
    """
    Kullanıcının aktif cihaz oturumlarını getir
    Headers: Authorization: Bearer <token>
    """
    try:
        from backend.models.user import UserSession
        sessions = UserSession.query.filter_by(user_id=current_user.id, is_active=True).order_by(UserSession.last_active_at.desc()).all()
        
        # Cihazlar listesini gönder:
        session_list = []
        for s in sessions:
            s_dict = s.to_dict()
            s_dict['is_current'] = getattr(request, 'session_id', None) == s.id
            session_list.append(s_dict)
        
        # Giriş geçmişi (son 20 kapatılmış oturum)
        history = UserSession.query.filter_by(
            user_id=current_user.id,
            is_active=False
        ).order_by(UserSession.last_active_at.desc()).limit(20).all()
        history_list = [s.to_dict() for s in history]
            
        return jsonify({
            'success': True,
            'sessions': session_list,
            'login_history': history_list
        }), 200
    except Exception as e:
        logger.error(f"Get sessions error: {e}")
        return jsonify({'message': 'Oturumlar alınırken hata oluştu'}), 500

@user_bp.route('/sessions/<int:session_id>/logout', methods=['POST'])
@token_required
def revoke_user_session(current_user, session_id):
    """
    Belirli bir cihaz oturumunu sonlandır (çıkış yaptır)
    Headers: Authorization: Bearer <token>
    """
    try:
        from backend.models.user import UserSession
        user_session = UserSession.query.filter_by(id=session_id, user_id=current_user.id).first()
        
        if not user_session:
            return jsonify({'message': 'Oturum bulunamadı'}), 404
            
        if not user_session.is_active:
            return jsonify({'message': 'Oturum zaten sonlandırılmış'}), 400
            
        user_session.is_active = False
        db.session.commit()
        
        logger.info(f"Session {session_id} manually revoked by user {current_user.username}")
        return jsonify({
            'success': True,
            'message': 'Cihaz oturumu sonlandırıldı'
        }), 200
        
    except Exception as e:
        db.session.rollback()
        logger.error(f"Revoke session error: {e}")
        return jsonify({'message': 'Oturum sonlandırılırken hata oluştu'}), 500


@user_bp.route('/sessions/revoke-others', methods=['POST'])
@token_required
def revoke_all_other_sessions(current_user):
    """
    Mevcut oturum hariç tüm diğer oturumları sonlandır
    Headers: Authorization: Bearer <token>
    """
    try:
        from backend.models.user import UserSession
        current_session_id = getattr(request, 'session_id', None)
        
        other_sessions = UserSession.query.filter(
            UserSession.user_id == current_user.id,
            UserSession.is_active == True,
            UserSession.id != current_session_id
        ).all()
        
        count = len(other_sessions)
        for s in other_sessions:
            s.is_active = False
        
        db.session.commit()
        
        logger.info(f"User {current_user.username} revoked {count} other sessions")
        return jsonify({
            'success': True,
            'message': f'{count} oturum sonlandırıldı',
            'revoked_count': count
        }), 200
        
    except Exception as e:
        db.session.rollback()
        logger.error(f"Revoke all sessions error: {e}")
        return jsonify({'message': 'Oturumlar sonlandırılırken hata oluştu'}), 500


@user_bp.route('/user/device-limit', methods=['GET', 'PUT', 'PATCH'])
@token_required
def manage_device_limit(current_user):
    """
    Kullanıcının cihaz limitini görüntüle veya güncelle
    GET: Mevcut limiti ve seçenekleri döndür
    PUT/PATCH: Limiti güncelle
    
    Body (PUT/PATCH): { "device_limit": 5 }
    device_limit: 1-20 arası veya 0 (sınırsız)
    """
    try:
        from backend.models.user import UserSession
        
        # Geçerli limit seçenekleri
        valid_limits = [1, 2, 3, 5, 7, 10, 15, 20, 0]  # 0 = sınırsız
        
        if request.method == 'GET':
            # Mevcut aktif cihaz sayısını al
            active_count = UserSession.query.filter_by(
                user_id=current_user.id,
                is_active=True,
                client_type='mobile'
            ).count()
            
            return jsonify({
                'success': True,
                'current_limit': current_user.device_limit or 5,
                'active_devices': active_count,
                'valid_options': valid_limits,
                'option_labels': {
                    1: '1 Cihaz',
                    2: '2 Cihaz', 
                    3: '3 Cihaz',
                    5: '5 Cihaz',
                    7: '7 Cihaz',
                    10: '10 Cihaz',
                    15: '15 Cihaz',
                    20: '20 Cihaz',
                    0: 'Sınırsız'
                }
            }), 200
        
        # PUT veya PATCH - limit güncelle
        data = request.get_json()
        new_limit = data.get('device_limit')
        
        if new_limit is None:
            return jsonify({'success': False, 'message': 'device_limit değeri gerekli'}), 400
        
        # Integer'a çevir
        try:
            new_limit = int(new_limit)
        except (ValueError, TypeError):
            return jsonify({'success': False, 'message': 'Geçersiz limit değeri'}), 400
        
        # Geçerli değer kontrolü
        if new_limit not in valid_limits:
            return jsonify({
                'success': False, 
                'message': f'Geçersiz limit. Geçerli değerler: {valid_limits}'
            }), 400
        
        # Eğer limit düşürülüyorsa ve mevcut cihaz sayısı yeni limiti aşıyorsa
        if new_limit > 0:  # Sınırsız değilse kontrol et
            active_count = UserSession.query.filter_by(
                user_id=current_user.id,
                is_active=True,
                client_type='mobile'
            ).count()
            
            if active_count > new_limit:
                return jsonify({
                    'success': False,
                    'message': f'Mevcut {active_count} aktif cihazınız var. Limiti {new_limit} yapmak için önce {active_count - new_limit} cihazdan çıkış yapmalısınız.',
                    'active_devices': active_count,
                    'requested_limit': new_limit
                }), 409
        
        # Limiti güncelle
        current_user.device_limit = new_limit
        db.session.commit()
        
        logger.info(f"Device limit updated - User: {current_user.username}, New limit: {new_limit}")
        
        return jsonify({
            'success': True,
            'message': f'Cihaz limiti {new_limit if new_limit > 0 else "sınırsız"} olarak güncellendi',
            'device_limit': new_limit
        }), 200
        
    except Exception as e:
        db.session.rollback()
        logger.error(f"Device limit update error: {e}")
        return jsonify({'success': False, 'message': 'İşlem sırasında hata oluştu'}), 500


@user_bp.route('/user/api-key', methods=['POST'])
@token_required
def generate_api_key(current_user):
    """
    Kullanıcı için yeni API key oluştur
    Headers: Authorization: Bearer <token>
    """
    try:
        user = current_user
        
        if not user:
            return jsonify({"message": "Kullanıcı bulunamadı"}), 404

        # Yeni API key oluştur (32 karakter hexadecimal) + 'fikir-' prefix
        import secrets
        new_api_key = 'fikir-' + secrets.token_hex(32)
        
        user.api_key = new_api_key
        
        # Rozet kazandır: Pro Geliştirici
        award_badge(user, 'pro_developer', db)
        
        db.session.commit()
        
        logger.info(f"API key generated for user {user.username}")
        return jsonify({
            "apiKey": new_api_key,
            "message": "API anahtarı başarıyla oluşturuldu"
        }), 201
        
    except Exception as e:
        db.session.rollback()
        logger.error(f"Generate API key error: {e}")
        return jsonify({"message": "API anahtarı oluşturulurken hata oluştu"}), 500


@user_bp.route('/user/api-key', methods=['DELETE'])
@token_required
def delete_api_key(current_user):
    """
    Kullanıcının API key'ini sil (iptal et)
    Headers: Authorization: Bearer <token>
    """
    try:
        user = current_user
        
        if not user:
            return jsonify({"message": "Kullanıcı bulunamadı"}), 404

        user.api_key = None
        db.session.commit()
        
        logger.info(f"API key revoked for user {user.username}")
        return jsonify({
            "message": "API anahtarı başarıyla iptal edildi"
        }), 200
        
    except Exception as e:
        db.session.rollback()
        logger.error(f"Delete API key error: {e}")
        return jsonify({"message": "API anahtarı iptal edilirken hata oluştu"}), 500


@user_bp.route('/user/api-stats', methods=['GET'])
@token_required
def get_api_usage_stats(current_user):
    """
    Kullanıcının API kullanım istatistiklerini getir
    Son 1 dakika ve son 1 saat içindeki istek sayıları
    Headers: Authorization: Bearer <token>
    """
    try:
        from backend.models.user import ApiRequestLog
        from datetime import datetime, timedelta
        
        user = current_user
        
        if not user:
            return jsonify({"message": "Kullanıcı bulunamadı"}), 404
        
        from sqlalchemy import func

        now = datetime.utcnow()
        one_minute_ago = now - timedelta(minutes=1)
        one_hour_ago   = now - timedelta(hours=1)
        EXCLUDE_PATH   = '/api/user/api-stats'

        base_q = ApiRequestLog.query.filter(
            ApiRequestLog.user_id == user.id,
            ApiRequestLog.endpoint != EXCLUDE_PATH
        )

        # Dakika / saat sayıları
        requests_last_minute = base_q.filter(ApiRequestLog.created_at >= one_minute_ago).count()
        requests_last_hour   = base_q.filter(ApiRequestLog.created_at >= one_hour_ago).count()

        # Toplam
        total_requests = base_q.count()

        # Başarı oranı
        success_count = base_q.filter(ApiRequestLog.status_code < 400).count()
        success_rate  = round((success_count / total_requests * 100), 1) if total_requests > 0 else 100.0

        # Ortalama gecikme
        avg_lat = db.session.query(func.avg(ApiRequestLog.response_time_ms)).filter(
            ApiRequestLog.user_id == user.id,
            ApiRequestLog.endpoint != EXCLUDE_PATH,
            ApiRequestLog.response_time_ms > 0
        ).scalar()
        avg_latency = round(float(avg_lat or 0), 1)

        # Son 14 günlük trafik
        traffic_data = []
        for i in range(13, -1, -1):
            day   = now - timedelta(days=i)
            start = day.replace(hour=0,  minute=0,  second=0,  microsecond=0)
            end   = day.replace(hour=23, minute=59, second=59, microsecond=999999)
            cnt   = base_q.filter(
                ApiRequestLog.created_at >= start,
                ApiRequestLog.created_at <= end
            ).count()
            traffic_data.append({"date": start.strftime("%Y-%m-%d"), "requests": cnt})

        # Son 15 istek (anonimleştirilmiş)
        recent_logs = base_q.order_by(ApiRequestLog.created_at.desc()).limit(15).all()
        recent_requests = [r.to_dict() for r in recent_logs]

        logger.info(f"API stats retrieved for user {user.username}")
        return jsonify({
            "success": True,
            "stats": {
                "requests_per_minute": {
                    "current": requests_last_minute,
                    "limit": 100,
                    "percentage": min(round((requests_last_minute / 100) * 100), 100)
                },
                "requests_per_hour": {
                    "current": requests_last_hour,
                    "limit": 1000,
                    "percentage": min(round((requests_last_hour / 1000) * 100), 100)
                },
                "total_requests":   total_requests,
                "success_rate":     success_rate,
                "avg_latency":      avg_latency,
                "traffic_data":     traffic_data,
                "recent_requests":  recent_requests,
                "last_request_at":  recent_logs[0].created_at.isoformat() if recent_logs else None
            }
        }), 200
        
    except Exception as e:
        logger.error(f"Get API stats error: {e}")
        return jsonify({
            "success": False,
            "message": "API istatistikleri alınırken hata oluştu"
        }), 500


@user_bp.route('/user/gamification', methods=['GET'])
@token_required
def get_user_gamification(current_user):
    """
    Kullanıcının puan detaylarını ve rozetlerini döner
    Headers: Authorization: Bearer <token>
    """
    try:
        from backend.models.user import UserBadge, Badge
        
        user = current_user
        if not user:
            return jsonify({"message": "Kullanıcı bulunamadı"}), 404

        # Kullanıcının rozetlerini getir
        user_badges = UserBadge.query.filter_by(user_id=user.id).all()
        
        # Rozet bilgilerini topla (Kazandığı rozetler)
        earned_badge_ids = [ub.badge_id for ub in user_badges]
        badges_earned = []
        for ub in user_badges:
            badge = Badge.query.get(ub.badge_id)
            if badge:
                b_dict = badge.to_dict()
                b_dict['earnedAt'] = ub.earned_at.isoformat() if ub.earned_at else None
                b_dict['isCelebrated'] = ub.is_celebrated
                badges_earned.append(b_dict)
                
        # Tüm rozetleri getir (kazanılmamışları da göstermek için)
        all_badges_list = Badge.query.all()
        all_badges = []
        for b in all_badges_list:
            b_dict = b.to_dict()
            b_dict['isEarned'] = b.id in earned_badge_ids
            # Kazanılmışsa kutlama durumunu da ekle
            if b_dict['isEarned']:
                ub = next((x for x in user_badges if x.badge_id == b.id), None)
                b_dict['isCelebrated'] = ub.is_celebrated if ub else False
            else:
                b_dict['isCelebrated'] = False
            all_badges.append(b_dict)
        
        # 🚀 Kutlanmamış (yeni kazanılmış) rozetleri bul
        new_badges = []
        for ub in user_badges:
            if not ub.is_celebrated:
                badge = Badge.query.get(ub.badge_id)
                if badge:
                    new_badges.append(badge.to_dict())
                # Hemen kutlandı olarak işaretle (bir sonraki istekte çıkmasın)
                ub.is_celebrated = True
        
        if new_badges:
            try:
                from backend.extensions import db
                db.session.commit()
            except:
                db.session.rollback()

        # Başarı yüzdesi
        progress = round((len(badges_earned) / len(all_badges) * 100)) if all_badges else 0

        logger.info(f"Gamification stats retrieved for user {user.username} ({len(new_badges)} new badges)")
        return jsonify({
            'success': True,
            'new_badges': new_badges, # Frontend bu listeyi görürse kutlama yapar
            'stats': {
                'totalPoints': user.quran_points or 0,
                'dailyPoints': user.quran_points_daily or 0,
                'weeklyPoints': user.quran_points_weekly or 0,
                'monthlyPoints': user.quran_points_monthly or 0,
                'badgeCount': len(badges_earned),
                'totalBadges': len(all_badges),
                'progress': progress
            },
            'badges': {
                'earned': badges_earned,
                'all': all_badges
            }
        }), 200
        
    except Exception as e:
        logger.error(f"Get gamification stats error: {e}")
        return jsonify({
            'success': False, 
            'message': 'Gamifikasyon verileri alınırken hata oluştu',
            'error': str(e)
        }), 500

@user_bp.route('/user/badges/<criteria>/celebrated', methods=['POST'])
@token_required
def mark_badge_celebrated(current_user, criteria):
    """
    Rozetin kutlandığını işaretler (bir daha gösterilmemesi için)
    """
    try:
        from backend.models.user import UserBadge, Badge
        
        badge = Badge.query.filter_by(criteria=criteria).first()
        if not badge:
            return jsonify({"success": False, "message": "Rozet bulunamadı"}), 404
            
        user_badge = UserBadge.query.filter_by(user_id=current_user.id, badge_id=badge.id).first()
        if not user_badge:
            return jsonify({"success": False, "message": "Bu rozet henüz kazanılmamış"}), 400
            
        user_badge.is_celebrated = True
        db.session.commit()
        
        return jsonify({"success": True, "message": "Rozet kutlandı olarak işaretlendi"}), 200
        
    except Exception as e:
        logger.error(f"Mark badge celebrated error: {e}")
        return jsonify({"success": False, "message": str(e)}), 500


@user_bp.route('/user/telegram-otp', methods=['GET', 'POST'])
@limiter.exempt
@token_required
def manage_telegram_otp(current_user):
    """
    GET: Telegram bağlantı durumunu ve aktif/geçerli bir OTP kodu varsa onu döner.
    POST: Yeni bir 6 haneli OTP kodu oluşturur.
    """
    try:
        from backend.extensions import db
        import secrets
        from datetime import datetime, timedelta

        user = current_user
        if not user:
            return jsonify({"success": False, "message": "Kullanıcı bulunamadı"}), 404

        if user.telegram_id:
            return jsonify({
                "success": True,
                "linked": True,
                "telegram_id": user.telegram_id,
                "message": "Telegram hesabınız zaten bağlı."
            }), 200

        if request.method == 'GET':
            # Eğer geçerli bir OTP varsa onu dön, yoksa yeni oluşturma
            now = datetime.utcnow()
            if user.telegram_otp and user.telegram_otp_expires_at and user.telegram_otp_expires_at > now:
                time_left = int((user.telegram_otp_expires_at - now).total_seconds())
                return jsonify({
                    "success": True,
                    "linked": False,
                    "otp": None,
                    "token": user.telegram_otp,
                    "expires_in": time_left,
                    "bot_url": f"https://t.me/fikir_quran_bot?start=auth_{user.telegram_otp}"
                }), 200
            
            # GET method but no active token, return linked status
            return jsonify({
                "success": True,
                "linked": False,
                "otp": None,
                "token": None,
                "expires_in": 0,
                "bot_url": None
            }), 200

        # POST - yeni secure token oluştur
        token = secrets.token_urlsafe(32)
        user.telegram_otp = token
        user.telegram_otp_expires_at = datetime.utcnow() + timedelta(minutes=5)
        
        # IP, UA ve Konum bilgilerini taslak olarak kaydet
        ip = request.headers.get('X-Forwarded-For', request.remote_addr)
        if ip and ',' in ip:
            ip = ip.split(',')[0].strip()
        ua = request.headers.get('User-Agent', 'Unknown')
        
        try:
            from backend.services.geolocation_service import GeolocationService, format_location_display
            loc_data = GeolocationService.get_location_from_ip(ip)
            loc_str = format_location_display(loc_data) or "Bilinmeyen Konum"
        except Exception as ex:
            logger.error(f"GeoIP error: {ex}")
            loc_str = "Bilinmeyen Konum"
            
        browser = "Bilinmeyen Cihaz"
        if "Mobi" in ua:
            browser = "Mobil Cihaz"
        elif "Windows" in ua:
            browser = "Windows PC"
        elif "Macintosh" in ua:
            browser = "Mac PC"
        elif "Linux" in ua:
            browser = "Linux PC"
            
        if "Chrome" in ua:
            browser += " (Chrome)"
        elif "Firefox" in ua:
            browser += " (Firefox)"
        elif "Safari" in ua:
            browser += " (Safari)"
        elif "Edge" in ua:
            browser += " (Edge)"
            
        draft_meta = {
            "ip": ip,
            "ua": ua,
            "location": loc_str,
            "browser": browser,
            "linked_at": datetime.utcnow().isoformat()
        }
        
        perms = user.api_permissions or {}
        perms['telegram_link_draft'] = draft_meta
        user.api_permissions = perms
        
        db.session.commit()

        return jsonify({
            "success": True,
            "linked": False,
            "otp": None,
            "token": token,
            "expires_in": 300,
            "bot_url": f"https://t.me/fikir_quran_bot?start=auth_{token}"
        }), 200

    except Exception as e:
        db.session.rollback()
        logger.error(f"Telegram OTP management error: {e}")
        return jsonify({"success": False, "message": "İşlem sırasında hata oluştu"}), 500


@user_bp.route('/user/unlink-telegram', methods=['POST'])
@token_required
def unlink_telegram(current_user):
    """Telegram hesabının bağlantısını koparır"""
    try:
        from backend.extensions import db

        user = current_user
        if not user:
            return jsonify({"success": False, "message": "Kullanıcı bulunamadı"}), 404

        if not user.telegram_id:
            return jsonify({"success": False, "message": "Bağlı bir Telegram hesabı bulunmamaktadır."}), 400

        user.telegram_id = None
        user.telegram_otp = None
        user.telegram_otp_expires_at = None
        
        # Clear metadata
        perms = user.api_permissions or {}
        perms.pop('telegram_link_meta', None)
        perms.pop('telegram_link_draft', None)
        user.api_permissions = perms
        
        db.session.commit()

        logger.info(f"Telegram account unlinked for user {user.username}")
        return jsonify({
            "success": True,
            "message": "Telegram hesabı başarıyla ayrıldı."
        }), 200

    except Exception as e:
        db.session.rollback()
        logger.error(f"Unlink Telegram error: {e}")
        return jsonify({"success": False, "message": "Bağlantı kesilirken hata oluştu."}), 500


@user_bp.route('/user/telegram-test-connection', methods=['POST'])
@token_required
def telegram_test_connection(current_user):
    try:
        if not current_user.telegram_id:
            return jsonify({"success": False, "message": "Telegram hesabı bağlı değil."}), 400

        # Send test message to user Telegram
        import os
        token_bot = os.environ.get('TELEGRAM_BOT_TOKEN')
        if not token_bot:
            return jsonify({"success": False, "message": "Telegram bot servisi yapılandırılmamış."}), 500

        msg = (
            f"🔔 *Bağlantı Testi*\n\n"
            f"Merhaba {current_user.full_name or current_user.username},\n"
            f"Quran Portal ile Telegram botu arasındaki güvenli bağlantınız aktiftir.\n\n"
            f"🛡️ *2FA ve bildirim almaya hazırsınız.*"
        )
        
        import requests
        url_tg = f"https://api.telegram.org/bot{token_bot}/sendMessage"
        payload_tg = {
            "chat_id": current_user.telegram_id,
            "text": msg,
            "parse_mode": "Markdown"
        }
        res = requests.post(url_tg, json=payload_tg, timeout=5)
        
        if res.status_code == 200:
            return jsonify({"success": True, "message": "Telegram botunuza test mesajı gönderildi."}), 200
        else:
            return jsonify({"success": False, "message": f"Telegram API hatası: {res.status_code}"}), 400

    except Exception as e:
        logger.error(f"Telegram test connection error: {e}")
        return jsonify({"success": False, "message": "Test mesajı gönderilirken bir hata oluştu."}), 500


def _mask_email(email_str):
    """E-postayı maskeler (örn: a***z@domain.com)"""
    if not email_str or '@' not in email_str:
        return ""
    try:
        parts = email_str.split('@')
        name, domain = parts[0], parts[1]
        if len(name) <= 2:
            masked_name = name[0] + "*"
        else:
            masked_name = name[0] + "***" + name[-1]
        return f"{masked_name}@{domain}"
    except Exception:
        return "***@***"


@user_bp.route('/auth/link-telegram-bot', methods=['POST'])
@telegram_bot_only
def link_telegram_bot():
    """
    Telegram Botu tarafından lokal olarak çağrılır. (Cloudflare bypass)
    Body: { "otp": "123456", "telegram_id": "xxx" }
    """
    try:
        from backend.models.user import User
        from backend.extensions import db
        from datetime import datetime

        data = request.get_json() or {}
        otp = str(data.get("otp", "")).strip()
        telegram_id = str(data.get("telegram_id", "")).strip()

        if not otp or not telegram_id:
            return jsonify({"success": False, "message": "OTP kodu ve Telegram ID gereklidir."}), 400

        # OTP ile kullanıcıyı bul
        now = datetime.utcnow()
        user = User.query.filter(
            User.telegram_otp == otp,
            User.telegram_otp_expires_at > now
        ).first()

        if not user:
            return jsonify({"success": False, "message": "Geçersiz veya süresi dolmuş kod."}), 400

        # return verification URL for Quran API portal
        import os
        from flask import current_app
        frontend_url = os.getenv('QURAN_API_URL') or current_app.config.get('QURAN_API_URL', 'https://api.fikirogrencitoplulugu.org.tr')
        verification_url = f"{frontend_url.rstrip('/')}/verify-telegram-device?token={otp}&tg_id={telegram_id}"

        logger.info(f"Telegram link verification requested via bot - User: {user.username}, Telegram ID: {telegram_id}")
        return jsonify({
            "success": True,
            "requires_verification": True,
            "verification_url": verification_url,
            "username": user.username,
            "full_name": user.full_name or user.username,
            "message": "Güvenli bağlantıyı tamamlamak için cihazınızı doğrulayın."
        }), 200

    except Exception as e:
        db.session.rollback()
        logger.error(f"Link Telegram Bot error: {e}")
        return jsonify({"success": False, "message": "Bağlantı işlemi sırasında hata oluştu."}), 500


@user_bp.route('/auth/telegram-device-info', methods=['GET', 'POST'])
def telegram_device_info():
    """Doğrulama ekranında kullanıcıya kimin neyi bağladığını göstermek için ön kontrol"""
    try:
        from backend.models.user import User
        from datetime import datetime

        token = request.args.get('token')
        if not token:
            data = request.get_json(silent=True) or {}
            token = data.get('token')

        if not token:
            return jsonify({"success": False, "message": "Doğrulama belirteci (token) eksik."}), 400

        now = datetime.utcnow()
        user = User.query.filter(
            User.telegram_otp == token,
            User.telegram_otp_expires_at > now
        ).first()

        if not user:
            return jsonify({"success": False, "message": "Geçersiz veya süresi dolmuş eşleştirme bağlantısı."}), 400

        perms = user.api_permissions or {}
        draft = perms.get('telegram_link_draft', {})

        return jsonify({
            "success": True,
            "username": user.username,
            "full_name": user.full_name or user.username,
            "email": _mask_email(user.email),
            "ip": draft.get("ip", ""),
            "browser": draft.get("browser", ""),
            "location": draft.get("location", "")
        }), 200

    except Exception as e:
        logger.error(f"Telegram device info error: {e}")
        return jsonify({"success": False, "message": "Doğrulama bilgileri alınamadı."}), 500


@user_bp.route('/auth/verify-telegram-device', methods=['POST'])
def verify_telegram_device():
    try:
        import os
        from backend.models.user import User
        from backend.extensions import db
        from datetime import datetime
        from backend.services.email_service import send_email_via_smtp

        data = request.get_json() or {}
        token = data.get("token")
        telegram_id = str(data.get("tg_id", "")).strip()

        if not token or not telegram_id:
            return jsonify({"success": False, "message": "Gerekli parametreler eksik."}), 400

        now = datetime.utcnow()
        user = User.query.filter(
            User.telegram_otp == token,
            User.telegram_otp_expires_at > now
        ).first()

        if not user:
            return jsonify({"success": False, "message": "Geçersiz veya süresi dolmuş eşleştirme kodu."}), 400

        # Eşleştirme taslak bilgilerini al
        perms = user.api_permissions or {}
        draft_meta = perms.get('telegram_link_draft')
        if not draft_meta:
            return jsonify({"success": False, "message": "Eşleştirme talebi bulunamadı."}), 400

        # IP ve User-Agent al
        curr_ip = request.headers.get('X-Forwarded-For', request.remote_addr)
        if curr_ip and ',' in curr_ip:
            curr_ip = curr_ip.split(',')[0].strip()
        curr_ua = request.headers.get('User-Agent', '').lower()

        draft_ip = draft_meta.get("ip") or ""
        draft_ua = draft_meta.get("ua", "").lower()

        # OS ve Device eşleştirmesi
        def get_os(ua_str):
            if "android" in ua_str: return "Android"
            if "iphone" in ua_str or "ipad" in ua_str or "ipod" in ua_str: return "iOS"
            if "windows" in ua_str: return "Windows"
            if "macintosh" in ua_str or "mac os" in ua_str: return "macOS"
            if "linux" in ua_str: return "Linux"
            return "Unknown OS"

        draft_os = get_os(draft_ua)
        curr_os = get_os(curr_ua)

        # Geolocation check
        try:
            from backend.services.geolocation_service import GeolocationService
            draft_loc = GeolocationService.get_location_from_ip(draft_ip) or {} if draft_ip else {}
            curr_loc = GeolocationService.get_location_from_ip(curr_ip) or {} if curr_ip else {}
        except Exception:
            draft_loc = {}
            curr_loc = {}

        draft_country = draft_loc.get('country_code') or draft_loc.get('country')
        curr_country = curr_loc.get('country_code') or curr_loc.get('country')

        # Güvenlik eşleştirme mantığı:
        os_match = (draft_os == curr_os) and (draft_os != "Unknown OS")
        draft_parts = draft_ip.split('.') if (draft_ip and '.' in draft_ip) else []
        curr_parts = curr_ip.split('.') if (curr_ip and '.' in curr_ip) else []
        ip_match = (draft_ip == curr_ip and bool(draft_ip)) or (
            len(draft_parts) >= 3 and len(curr_parts) >= 3 and draft_parts[:3] == curr_parts[:3]
        )
        country_match = (draft_country == curr_country) if (draft_country and curr_country) else True

        is_same_device = ip_match or (os_match and country_match)

        if not is_same_device:
            # 1. Telegram botu üzerinden uyarı gönder
            warning_msg = (
                f"⚠️ *Güvenlik Uyarısı!*\n\n"
                f"Hesabınızı Telegram botuna bağlama girişimi *güvenlik kontrolünü geçemedi*.\n\n"
                f"Eşleştirme talebi başlatan cihaz ile doğrulama yapılan cihaz farklı.\n\n"
                f"🖥️ *Talep Cihazı:* {draft_os} ({draft_ip})\n"
                f"📱 *Doğrulama Cihazı:* {curr_os} ({curr_ip})\n\n"
                f"Eğer bu işlemi siz yapmadıysanız lütfen hemen şifrenizi değiştirin!"
            )
            send_telegram_message(telegram_id, warning_msg)

            # 2. Kullanıcıya Email gönder
            email_subject = "⚠️ FİKİR - Şüpheli Telegram Bağlantı Girişimi Engellendi!"
            email_content = (
                f"<h2>Güvenlik Kontrolü Engeli</h2>"
                f"<p>Merhaba {user.full_name or user.username},</p>"
                f"<p>Hesabınızı Telegram botumuza bağlama girişimi, eşleştirme başlatan cihaz ile "
                f"doğrulamayı yapan cihazın uyuşmaması nedeniyle engellenmiştir.</p>"
                f"<ul>"
                f"<li><b>Talep Eden Cihaz:</b> {draft_os} ({draft_ip})</li>"
                f"<li><b>Doğrulayan Cihaz:</b> {curr_os} ({curr_ip})</li>"
                f"</ul>"
                f"<p>Eğer bu işlemi siz gerçekleştirmediyseniz, lütfen hemen hesabınızın şifresini değiştiriniz.</p>"
            )
            if user.email:
                send_email_via_smtp(user.email, email_subject, email_content)

            return jsonify({
                "success": False, 
                "message": "Güvenlik Kontrolü: Eşleştirme işlemi sadece aynı cihaz üzerinden yapılabilir. Farklı cihaz tespit edildi ve engellendi."
            }), 400

        # Eşleştirmeyi tamamla
        user.telegram_id = telegram_id
        user.telegram_otp = None
        user.telegram_otp_expires_at = None

        # metadata kalıcıya taşı
        perms['telegram_link_meta'] = {
            "ip": curr_ip,
            "location": curr_loc.get('city', 'Bilinmeyen Konum'),
            "browser": curr_ua[:100],
            "linked_at": datetime.utcnow().isoformat()
        }
        perms.pop('telegram_link_draft', None)
        user.api_permissions = perms
        db.session.commit()

        # Bot üzerinden başarı mesajı ve zengin butonlar gönder
        portal_url = "https://api.fikirogrencitoplulugu.org.tr"
        success_keyboard = {
            "inline_keyboard": [
                [
                    {"text": "🔔 Bildirimleri Aç", "callback_data": "notify_enable"},
                    {"text": "🔕 Kapalı Kalsın", "callback_data": "notify_disable"}
                ],
                [
                    {"text": "👤 Profilim (Modal)", "web_app": {"url": f"{portal_url}/profile"}},
                    {"text": "📖 Portala Git", "web_app": {"url": portal_url}}
                ],
                [
                    {"text": "✨ Günün Ayeti", "callback_data": "cmd_gunun_ayeti"},
                    {"text": "🕌 Namaz Vakitleri", "callback_data": "cmd_namaz_vakitleri"}
                ],
                [
                    {"text": "⚙️ Bot Ayarları", "callback_data": "cmd_ayarlar"}
                ]
            ]
        }
        success_msg = (
            f"🎉 *Bağlantı Başarıyla Tamamlandı!*\n\n"
            f"Sayın *{escape_markdown(user.full_name or user.username)}*,\n"
            f"FİKİR Kuran API hesabınız Telegram asistanınıza başarıyla bağlandı.\n\n"
            f"🌟 *Artık botun tüm özelliklerini tam yetkiyle kullanabilirsiniz:*\n"
            f"• 👤 Web profiliniz & istatistikleriniz senkronize\n"
            f"• 🔐 2FA Güvenli hesap giriş koruması\n"
            f"• 📖 114 Sure mealleri ve sesli tilavetler\n\n"
            f"🔔 *Bildirim Tercihi:*\n"
            f"Günlük ayet, ezan vakitleri ve güvenlik bildirimlerini Telegram'dan almak ister misiniz?\n"
            f"Aşağıdaki butonlardan seçiminizi yapabilirsiniz:"
        )
        send_telegram_message(telegram_id, success_msg, reply_markup=success_keyboard)

        return jsonify({
            "success": True,
            "message": "Cihazınız başarıyla doğrulandı ve Telegram hesabınız bağlandı."
        }), 200

    except Exception as e:
        logger.error(f"Verify telegram device error: {e}")
        return jsonify({"success": False, "message": "Sistem hatası oluştu."}), 500


@user_bp.route('/auth/telegram-2fa-verify', methods=['POST'])
@telegram_bot_only
def telegram_2fa_verify():
    """
    Telegram botu tarafından 2FA kodunun doğruluğunu test etmek için lokal olarak çağrılır
    Body: { "user_id": 12, "code": "123456" }
    """
    try:
        from backend.services.two_factor_service import verify_2fa_code

        data = request.get_json() or {}
        user_id = data.get("user_id")
        code = str(data.get("code", "")).strip()

        if not user_id or not code:
            return jsonify({"success": False, "message": "Kullanıcı ID ve kod gereklidir."}), 400

        is_valid = verify_2fa_code(int(user_id), code)
        if not is_valid:
            logger.warning(f"[TELEGRAM 2FA] Başarısız 2FA doğrulama denemesi: user_id={user_id}")
        return jsonify({
            "success": is_valid,
            "message": "Kod doğrulandı." if is_valid else "Kod geçersiz veya süresi dolmuş."
        }), 200

    except Exception as e:
        logger.error(f"Telegram 2FA verification error: {e}")
        return jsonify({"success": False, "message": "Doğrulama sırasında hata oluştu."}), 500


@user_bp.route('/auth/telegram-profile', methods=['POST'])
@telegram_bot_only
def get_telegram_profile():
    """
    Telegram botu tarafından lokal olarak çağrılır.
    Body: { "telegram_id": "xxx" }
    """
    try:
        from backend.models.user import User, UserStats
        from backend.extensions import db

        data = request.get_json() or {}
        telegram_id = str(data.get("telegram_id", "")).strip()

        if not telegram_id:
            return jsonify({"success": False, "message": "Telegram ID gereklidir."}), 400

        user = User.query.filter_by(telegram_id=telegram_id).first()

        if not user:
            return jsonify({"success": False, "message": "Bu Telegram hesabına bağlı bir kullanıcı bulunamadı."}), 404

        user_data = user.to_dict(include_private=False)
        # Güvenlik için e-postayı maskele
        user_data['email'] = _mask_email(user.email)
        user_data['is_2fa_enabled'] = getattr(user, 'is_2fa_enabled', False)
        perms = user.api_permissions or {}
        user_data['api_permissions'] = {
            'telegram_notifications': perms.get('telegram_notifications', True),
            'notify_daily_verse': perms.get('notify_daily_verse', True),
            'notify_prayer_times': perms.get('notify_prayer_times', True),
            'notify_security_alerts': perms.get('notify_security_alerts', True),
            'telegram_2fa_login': perms.get('telegram_2fa_login', user.two_fa_method == 'telegram'),
            'telegram_city': perms.get('telegram_city', 'Elazığ')
        }
        
        # 1. Fetch detailed stats from UserStats
        user_stats = UserStats.query.filter_by(user_id=user.id).first()
        if user_stats:
            stats_dict = user_stats.to_dict()
            try:
                stats_dict.update(user_stats.to_full_stats_dict())
            except Exception as e:
                logger.error(f"Error mapping full stats: {e}")
                
            user_data['stats'] = {
                **stats_dict,
                'streak': user.streak_count or 0,
                'totalReads': user.total_reads or 0,
                'points': (user.total_reads * 10) + (user.streak_count * 5) if user.total_reads else 0,
            }
        else:
            user_data['stats'] = {
                'streak': user.streak_count or 0,
                'totalReads': user.total_reads or 0,
                'points': (user.total_reads * 10) + (user.streak_count * 5) if user.total_reads else 0,
                'hatim_completed': 0,
                'pages_read': 0,
                'qada_prayers_completed': 0
            }

        user_data['points'] = user_data['stats']['points']
        user_data['streak_count'] = user.streak_count or 0

        return jsonify({
            "success": True,
            "user": user_data
        }), 200

    except Exception as e:
        logger.error(f"Get Telegram profile error: {e}")
        return jsonify({"success": False, "message": "Profil bilgileri alınırken hata oluştu."}), 500


@user_bp.route('/auth/telegram-update-settings', methods=['POST'])
@telegram_bot_only
def telegram_update_settings():
    """
    Telegram botu tarafından lokal olarak çağrılır.
    Body: { "telegram_id": "xxx", "telegram_notifications": true/false }
    """
    try:
        from backend.models.user import User
        from backend.extensions import db

        data = request.get_json() or {}
        telegram_id = str(data.get("telegram_id", "")).strip()

        if not telegram_id:
            return jsonify({"success": False, "message": "Telegram ID gereklidir."}), 400

        user = User.query.filter_by(telegram_id=telegram_id).first()
        if not user:
            return jsonify({"success": False, "message": "Bu Telegram hesabına bağlı bir kullanıcı bulunamadı."}), 404

        perms = dict(user.api_permissions or {})
        if "telegram_notifications" in data:
            perms['telegram_notifications'] = bool(data["telegram_notifications"])

        if "notify_daily_verse" in data:
            perms['notify_daily_verse'] = bool(data["notify_daily_verse"])

        if "notify_prayer_times" in data:
            perms['notify_prayer_times'] = bool(data["notify_prayer_times"])

        if "notify_security_alerts" in data:
            perms['notify_security_alerts'] = bool(data["notify_security_alerts"])

        if "telegram_city" in data:
            city_val = str(data["telegram_city"]).strip()
            if city_val:
                perms['telegram_city'] = city_val[:50]

        if "telegram_2fa_login" in data:
            t_2fa = bool(data["telegram_2fa_login"])
            perms['telegram_2fa_login'] = t_2fa
            if t_2fa and user.is_2fa_enabled:
                user.two_fa_method = 'telegram'
            elif not t_2fa and user.two_fa_method == 'telegram':
                user.two_fa_method = 'email'

        if "email_notifications" in data:
            user.email_notifications_enabled = bool(data["email_notifications"])

        if "is_2fa_enabled" in data:
            # Güvenlik Kuralı: Bot üzerinden 2FA kapatılamaz!
            requested_2fa = bool(data["is_2fa_enabled"])
            if not requested_2fa and user.is_2fa_enabled:
                return jsonify({
                    "success": False,
                    "message": "Güvenlik gerekçesiyle 2FA bot üzerinden kapatılamaz. Lütfen web profilinizi kullanın."
                }), 400
            user.is_2fa_enabled = requested_2fa
            if user.is_2fa_enabled:
                user.two_fa_method = 'telegram'

        user.api_permissions = perms
        db.session.commit()
        return jsonify({
            "success": True,
            "message": "Ayarlar başarıyla güncellendi.",
            "user": {
                "username": user.username,
                "api_permissions": perms,
                "is_2fa_enabled": user.is_2fa_enabled
            }
        }), 200

    except Exception as e:
        db.session.rollback()
        logger.error(f"Telegram update settings error: {e}")
        return jsonify({"success": False, "message": "Ayarlar güncellenirken hata oluştu."}), 500


@user_bp.route('/auth/unlink-telegram-bot', methods=['POST'])
@telegram_bot_only
def unlink_telegram_bot():
    """
    Telegram Botu tarafından lokal olarak çağrılır. (Cloudflare bypass)
    Body: { "telegram_id": "xxx" }
    """
    try:
        from backend.models.user import User
        from backend.extensions import db

        data = request.get_json() or {}
        telegram_id = str(data.get("telegram_id", "")).strip()

        if not telegram_id:
            return jsonify({"success": False, "message": "Telegram ID gereklidir."}), 400

        user = User.query.filter_by(telegram_id=telegram_id).first()
        if not user:
            return jsonify({"success": False, "message": "Bu Telegram hesabına bağlı bir kullanıcı bulunamadı."}), 404

        user.telegram_id = None
        user.telegram_otp = None
        user.telegram_otp_expires_at = None
        
        # Clear metadata
        perms = user.api_permissions or {}
        perms.pop('telegram_link_meta', None)
        perms.pop('telegram_link_draft', None)
        user.api_permissions = perms
        
        db.session.commit()

        logger.info(f"Telegram account unlinked via bot - User: {user.username}, Telegram ID: {telegram_id}")
        return jsonify({
            "success": True,
            "message": "Telegram hesabı başarıyla ayrıldı."
        }), 200

    except Exception as e:
        db.session.rollback()
        logger.error(f"Unlink Telegram Bot error: {e}")
        return jsonify({"success": False, "message": "Bağlantı kesilemedi."}), 500


@user_bp.route('/auth/telegram-notifications', methods=['POST'])
@telegram_bot_only
def get_telegram_notifications():
    """
    Telegram Botu tarafından lokal olarak çağrılır.
    Body: { "telegram_id": "xxx" }
    """
    try:
        from backend.models.user import User
        from backend.models.notification import Notification

        data = request.get_json() or {}
        telegram_id = str(data.get("telegram_id", "")).strip()

        if not telegram_id:
            return jsonify({"success": False, "message": "Telegram ID gereklidir."}), 400

        user = User.query.filter_by(telegram_id=telegram_id).first()
        if not user:
            return jsonify({"success": False, "message": "Bu Telegram hesabına bağlı bir kullanıcı bulunamadı."}), 404

        notifications = Notification.query.filter_by(user_id=user.id)\
            .order_by(Notification.created_at.desc())\
            .limit(10)\
            .all()

        unread_count = Notification.query.filter_by(user_id=user.id, is_read=False).count()

        return jsonify({
            "success": True,
            "notifications": [n.to_dict() for n in notifications],
            "unread_count": unread_count
        }), 200

    except Exception as e:
        logger.error(f"Get Telegram Notifications error: {e}")
        return jsonify({"success": False, "message": "Bildirimler getirilirken hata oluştu."}), 500


@user_bp.route('/auth/telegram-notifications-read', methods=['POST'])
@telegram_bot_only
def read_all_telegram_notifications():
    """
    Telegram Botu tarafından lokal olarak çağrılır.
    Body: { "telegram_id": "xxx" }
    """
    try:
        from backend.models.user import User
        from backend.models.notification import Notification
        from backend.extensions import db

        data = request.get_json() or {}
        telegram_id = str(data.get("telegram_id", "")).strip()

        if not telegram_id:
            return jsonify({"success": False, "message": "Telegram ID gereklidir."}), 400

        user = User.query.filter_by(telegram_id=telegram_id).first()
        if not user:
            return jsonify({"success": False, "message": "Bu Telegram hesabına bağlı bir kullanıcı bulunamadı."}), 404

        Notification.query.filter_by(user_id=user.id, is_read=False).update({'is_read': True})
        db.session.commit()

        return jsonify({"success": True, "message": "Tüm bildirimler okundu olarak işaretlendi."}), 200

    except Exception as e:
        db.session.rollback()
        logger.error(f"Read Telegram Notifications error: {e}")
        return jsonify({"success": False, "message": "Bildirimler güncellenirken hata oluştu."}), 500


@user_bp.route('/auth/telegram-surveys', methods=['POST'])
@telegram_bot_only
def get_telegram_surveys():
    """
    Telegram Botu tarafından lokal olarak çağrılır.
    Body: { "telegram_id": "xxx", "lang": "tr" }
    """
    try:
        from backend.models.user import User
        from backend.models.survey import Survey, SurveyResponse, SurveyDismissal
        from datetime import datetime, timedelta

        data = request.get_json() or {}
        telegram_id = str(data.get("telegram_id", "")).strip()
        lang = data.get("lang", "tr")

        if not telegram_id:
            return jsonify({"success": False, "message": "Telegram ID gereklidir."}), 400

        user = User.query.filter_by(telegram_id=telegram_id).first()
        if not user:
            return jsonify({"success": False, "message": "Bu Telegram hesabına bağlı bir kullanıcı bulunamadı."}), 404

        # Aktif anketleri bul
        active_surveys = Survey.query.filter_by(is_active=True).all()
        for survey in active_surveys:
            # Kullanıcı bu anketi önceden doldurmuş mu?
            existing_response = SurveyResponse.query.filter_by(
                user_id=user.id, survey_id=survey.id
            ).first()
            
            if existing_response:
                continue
                
            # Erteleme kontrolü
            dismissal = SurveyDismissal.query.filter_by(
                user_id=user.id, survey_id=survey.id
            ).first()
            
            if dismissal:
                if dismissal.is_permanent:
                    continue
                if datetime.utcnow() - dismissal.dismissed_at < timedelta(hours=24):
                    continue

            return jsonify({
                "success": True,
                "survey": survey.to_dict(lang=lang)
            }), 200

        return jsonify({"success": True, "survey": None}), 200

    except Exception as e:
        logger.error(f"Get Telegram Surveys error: {e}")
        return jsonify({"success": False, "message": "Anketler getirilirken hata oluştu."}), 500


@user_bp.route('/auth/telegram-submit-survey', methods=['POST'])
@telegram_bot_only
def submit_telegram_survey():

    """
    Telegram Botu tarafından lokal olarak çağrılır.
    Body: { "telegram_id": "xxx", "survey_id": 1, "answers": {...} }
    """
    try:
        from backend.models.user import User
        from backend.models.survey import Survey, SurveyResponse
        from backend.extensions import db

        data = request.get_json() or {}
        telegram_id = str(data.get("telegram_id", "")).strip()
        survey_id = data.get("survey_id")
        answers = data.get("answers", {})

        if not telegram_id or not survey_id:
            return jsonify({"success": False, "message": "Telegram ID ve Anket ID gereklidir."}), 400

        user = User.query.filter_by(telegram_id=telegram_id).first()
        if not user:
            return jsonify({"success": False, "message": "Bu Telegram hesabına bağlı bir kullanıcı bulunamadı."}), 404

        survey = Survey.query.get(survey_id)
        if not survey or not survey.is_active:
            return jsonify({"success": False, "message": "Anket bulunamadı veya aktif değil."}), 404

        # Önceden doldurulmuş mu?
        existing = SurveyResponse.query.filter_by(user_id=user.id, survey_id=survey_id).first()
        if existing:
            return jsonify({"success": False, "message": "Bu anketi zaten doldurdunuz."}), 400

        # Yanıtı kaydet
        response = SurveyResponse(
            user_id=user.id,
            survey_id=survey.id,
            answers=answers
        )
        db.session.add(response)
        survey.total_responses += 1

        # Ödül
        badge_awarded = False
        if survey.award_badge and survey.badge_name:
            criteria = f"survey_completed_{survey.id}"
            from backend.models.user import Badge
            from backend.utils.gamification import award_badge

            badge = Badge.query.filter_by(criteria=criteria).first()
            if not badge:
                badge = Badge(
                    criteria=criteria,
                    name=survey.badge_name,
                    icon=survey.badge_icon,
                    description=f"{survey.get_title('tr')} anketine katılım rozeti",
                    points=survey.reward_points or 0,
                    category='standard'
                )
                db.session.add(badge)
                db.session.flush()
            else:
                if badge.points != (survey.reward_points or 0):
                    badge.points = survey.reward_points or 0

            awarded = award_badge(user, criteria, db)
            if awarded:
                response.badge_awarded = True
                badge_awarded = True

        db.session.commit()
        return jsonify({
            "success": True,
            "message": "Anket başarıyla gönderildi.",
            "badge_awarded": badge_awarded
        }), 200

    except Exception as e:
        db.session.rollback()
        logger.error(f"Submit Telegram Survey error: {e}")
        return jsonify({"success": False, "message": "Anket gönderilirken hata oluştu."}), 500