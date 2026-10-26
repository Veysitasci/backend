# -*- coding: utf-8 -*-
from flask import Blueprint, request, jsonify, current_app
from backend.extensions import db
from sqlalchemy import and_, or_, func
from backend.models.event import Activity, ActivityParticipant
from backend.models.user import User
from backend.models.other import AdminLog
from backend.models.event_photo import EventPhotoComment, EventPhotoFavorite
from backend.utils.decorators import token_required, admin_required, super_admin_required, token_optional
from backend.utils.helpers import format_turkish_date
# Servisleri import ediyoruz (Artık işi bunlar yapacak)
from backend.services.email_service import (
    send_activity_cancelled_email, 
    send_activity_postponed_email,
    send_participant_removed_email
)
from datetime import datetime, date, timezone
import os
import json
import logging
import threading

logger = logging.getLogger(__name__)

# Prefix all activity routes with /api
activity_bp = Blueprint('activity_bp', __name__, url_prefix='/api')

# ==================== FALİYETLER (ACTİVİTİES) API ====================

@activity_bp.route('/activities', methods=['GET'])
@token_optional
def get_activities(current_user):
    """List all activities."""
    try:
        category = request.args.get('category', None)
        status = request.args.get('status', 'upcoming')

        now = datetime.now()
        today = now.date()
        current_time_str = now.strftime('%H:%M')
        event_time_expr = func.coalesce(func.nullif(Activity.event_time, ''), '00:00')

        if status == 'cancelled':
            query = Activity.query.filter(Activity.is_published.is_(False))
        else:
            query = Activity.query.filter(Activity.is_published.is_(True))

        if category and category != 'tumu':
            query = query.filter_by(category=category)

        if status == 'upcoming':
            query = query.filter(
                or_(
                    Activity.event_date > today,
                    and_(Activity.event_date == today, event_time_expr > current_time_str)
                )
            ).order_by(Activity.event_date.asc(), event_time_expr.asc())
        elif status == 'past':
            query = query.filter(
                or_(
                    Activity.event_date < today,
                    and_(Activity.event_date == today, event_time_expr <= current_time_str)
                )
            ).order_by(Activity.event_date.desc(), event_time_expr.desc())
        elif status == 'cancelled':
            query = query.order_by(Activity.event_date.desc(), event_time_expr.desc())
        else:
            query = query.order_by(Activity.event_date.asc(), event_time_expr.asc())

        activities = query.all()

        # Build the response payload after SQL-side filtering/sorting.
        activities_data = []

        # If the user is logged in, mark registered activities in one query.
        registered_activity_ids = set()
        if current_user:
            registered_activity_ids = {
                row[0]
                for row in db.session.query(ActivityParticipant.event_id)
                .filter(ActivityParticipant.user_id == current_user.id)
                .all()
            }

        for activity in activities:
            data = activity.to_dict()
            if current_user:
                data['is_registered'] = activity.id in registered_activity_ids
                data['is_joined'] = data['is_registered']
            activities_data.append(data)

        logger.info(f"Returned {len(activities_data)} events")

        return jsonify({
            'activities': activities_data,
            'count': len(activities_data)
        }), 200

    except Exception as e:
        logger.error(f"HATA (get_activities): {e}")
        import traceback
        logger.error(traceback.format_exc())
        return jsonify({'message': 'Etkinlikler yuklenirken hata olustu'}), 500


@activity_bp.route('/activities/<int:activity_id>', methods=['GET'])
def get_activity(activity_id):
    """Tek etkinlik detayı"""
    try:
        activity = db.session.get(Activity, activity_id)
        if not activity:
            return jsonify({'message': 'Etkinlik bulunamadı'}), 404
        
        activity_dict = activity.to_dict()
        
        # Katılımcıları çek
        raw_participants = ActivityParticipant.query.filter_by(
            event_id=activity_id,
            status='registered'
        ).all()
        
        # N+1 sorununu önlemek için tüm kullanıcıları tek seferde çek
        user_ids = list({p.user_id for p in raw_participants if p.user_id})
        users_map = {}
        if user_ids:
            users = User.query.filter(User.id.in_(user_ids)).all()
            users_map = {u.id: u for u in users}
            
        participants_list = []
        for p in raw_participants:
            if p.user_id:
                user = users_map.get(p.user_id)
                if user:
                    participants_list.append({
                        'id': user.id,
                        'name': f"{user.first_name or ''} {user.last_name or ''}".strip() or user.username,
                        'image': user.profile_image,
                        'color': user.profile_image_color,
                        'isGuest': False
                    })
            else:
                p_dict = p.to_dict()
                p_dict['name'] = f"{p.guest_name} {p.guest_surname or ''}".strip()
                p_dict['isGuest'] = True
                p_dict['guestFaculty'] = p.guest_faculty
                p_dict['guestSuggestion'] = p.guest_suggestion
                p_dict['hearAboutUs'] = p.hear_about_us
                
                participants_list.append(p_dict)
        
        activity_dict['participants'] = participants_list
        activity_dict['participantCount'] = len(participants_list)
        
        return jsonify(activity_dict), 200
    except Exception as e:
        logger.error(f"HATA (get_activity): {e}")
        return jsonify({'message': 'Hata oluştu'}), 500


@activity_bp.route('/admin/activities', methods=['POST'])
@admin_required
def create_activity(current_user):
    """Yeni etkinlik oluştur"""
    try:
        data = request.get_json()
        required_fields = ['title', 'category', 'description', 'date', 'time', 'location']
        
        if not all(field in data for field in required_fields):
            return jsonify({'message': 'Eksik alanlar var'}), 400
        
        try:
            activity_date = datetime.strptime(data['date'], '%Y-%m-%d').date()
        except ValueError:
            return jsonify({'message': 'Geçersiz tarih formatı'}), 400
        
        # ✅ VERİTABANI KOLONLARI: event_date, event_time, created_by, capacity, registered_count
        activity = Activity(
            title=data['title'],
            category=data['category'],
            description=data['description'],
            event_date=activity_date,  # ✅ Database column
            event_time=data['time'],   # ✅ Database column
            location=data['location'],
            # recurring, image_emoji, color parametreleri Event modelinde yok, kaldırıldı
            capacity=int(data.get('max_participants', 50)),  # ✅ Database column
            registered_count=0,  # ✅ Database column
            poster=data.get('poster'),  # Poster URL veya base64
            created_by=request.user_id,  # ✅ Database column
            is_published=True  # ✅ Etkinlik hemen yayınlansın
        )
        
        db.session.add(activity)
        db.session.commit()
        
        # Tüm kullanıcılara etkinlik bildirimi gönder
        try:
            send_activity_notification(activity)
        except Exception as notif_error:
            logger.error(f"Etkinlik bildirimi gönderme hatası: {notif_error}")
        
        return jsonify({'message': 'Etkinlik oluşturuldu', 'activity': activity.to_dict()}), 201
        
    except Exception as e:
        db.session.rollback()
        logger.error(f"HATA (create_activity): {e}")
        import traceback
        logger.error(traceback.format_exc())
        return jsonify({'message': 'Etkinlik oluşturulurken hata oluştu'}), 500


def send_activity_notification(activity):
    """Tüm aktik kullanıcılara yeni etkinlik bildirimi gönder"""
    try:
        # Push token'ı olan tüm kullanıcıları al
        users_with_tokens = User.query.filter(User.push_token.isnot(None), User.push_token != '').all()
        
        if not users_with_tokens:
            return
            
        import requests
        
        messages = []
        for user in users_with_tokens:
            if user.push_token and user.push_token.startswith('ExponentPushToken'):
                messages.append({
                    "to": user.push_token,
                    "sound": "default",
                    "title": "📅 Yeni Etkinlik!",
                    "body": f"{activity.title} eklendi. Detaylar için tıklayın.",
                    "data": {
                        "type": "activity",
                        "activity_id": activity.id
                    },
                    "priority": "high",
                    "channelId": "fikir_activities_v1"
                })
        
        if messages:
            requests.post(
                'https://exp.host/--/api/v2/push/send',
                json=messages,
                headers={
                    'Accept': 'application/json',
                    'Accept-Encoding': 'gzip, deflate',
                    'Content-Type': 'application/json'
                },
                timeout=10
            )
            logger.info(f"Etkinlik bildirimi {len(messages)} kullanıcıya gönderildi.")
    except Exception as e:
        logger.error(f"Etkinlik bildirim gönderme hatası: {e}")


@activity_bp.route('/admin/activities/<int:activity_id>/cancel', methods=['POST'])
@admin_required
def cancel_activity(current_user, activity_id):
    """Etkinliği iptal et ve servis üzerinden email gönder"""
    try:
        activity = db.session.get(Activity, activity_id)
        if not activity:
            return jsonify({'message': 'Etkinlik bulunamadı'}), 404
        
        data = request.get_json()
        reason = data.get('reason', 'İptal edildi')
        
        activity.status = 'cancelled'
        activity.cancelled_reason = reason
        activity.updated_at = datetime.now(timezone.utc)
        db.session.commit()
        
        # Email gönderimi için verileri hazırla
        participants = ActivityParticipant.query.filter_by(event_id=activity_id).all()  # ✅ event_id (removed kolonu veritabanında yok)
        participant_list = [{'email': p.email, 'name': p.name, 'user_id': p.user_id} for p in participants]
        
        admin_user = db.session.get(User, request.user_id)
        admin_name = admin_user.username if admin_user else "Yönetim"
        
        # Arkaplanda email gönderimi (Servis kullanılarak)
        app_ctx = current_app._get_current_object()
        
        def send_emails_async():
            with app_ctx.app_context():
                for p in participant_list:
                    # Servis fonksiyonunu çağır
                    send_activity_cancelled_email(
                        p['email'], p['name'], activity.title, 
                        format_turkish_date(activity.event_date), activity.event_time,  # ✅ Database columns
                        activity.location, reason, admin_name, p['user_id']
                    )

        threading.Thread(target=send_emails_async).start()
        
        return jsonify({'message': 'Etkinlik iptal edildi, bildirimler gönderiliyor'}), 200
        
    except Exception as e:
        db.session.rollback()
        logger.error(f"HATA (cancel_activity): {e}")
        import traceback
        logger.error(traceback.format_exc())
        return jsonify({'message': 'İşlem başarısız'}), 500


@activity_bp.route('/admin/activities/<int:activity_id>/postpone', methods=['POST'])
@admin_required
def postpone_activity(current_user, activity_id):
    """Etkinliği ertele ve servis üzerinden email gönder"""
    try:
        activity = db.session.get(Activity, activity_id)
        if not activity:
            return jsonify({'message': 'Etkinlik bulunamadı'}), 404
        
        data = request.get_json()
        new_date_str = data.get('new_date')
        reason = data.get('reason', 'Ertelendi')
        
        if not new_date_str:
            return jsonify({'message': 'Yeni tarih gerekli'}), 400
            
        new_date = datetime.strptime(new_date_str, '%Y-%m-%d').date()
        
        # Eskiyi sakla
        if not activity.original_date:
            activity.original_date = activity.event_date  # ✅ Database column
            
        old_date_formatted = format_turkish_date(activity.event_date)  # ✅ Database column
        activity.event_date = new_date  # ✅ Database column
        if data.get('new_time'):
            activity.event_time = data.get('new_time')  # ✅ Database column
            
        activity.status = 'postponed'
        activity.postponed_reason = reason
        activity.updated_at = datetime.now(timezone.utc)
        db.session.commit()
        
        # Email gönderimi
        participants = ActivityParticipant.query.filter_by(event_id=activity_id).all()  # ✅ event_id (removed kolonu veritabanında yok)
        participant_list = [{'email': p.email, 'name': p.name, 'user_id': p.user_id} for p in participants]
        
        admin_user = db.session.get(User, request.user_id)
        admin_name = admin_user.username if admin_user else "Yönetim"
        
        app_ctx = current_app._get_current_object()
        
        def send_emails_async():
            with app_ctx.app_context():
                for p in participant_list:
                    send_activity_postponed_email(
                        p['email'], p['name'], activity.title,
                        old_date_formatted, activity.event_time,  # ✅ Database column
                        format_turkish_date(new_date), activity.event_time,  # ✅ Database column
                        activity.location, reason, admin_name, p['user_id']
                    )

        threading.Thread(target=send_emails_async).start()
        
        return jsonify({'message': 'Etkinlik ertelendi, bildirimler gönderiliyor'}), 200
        
    except Exception as e:
        db.session.rollback()
        logger.error(f"HATA (postpone_activity): {e}")
        import traceback
        logger.error(traceback.format_exc())
        return jsonify({'message': 'İşlem başarısız'}), 500


@activity_bp.route('/activities/<int:activity_id>/register', methods=['POST'])
@token_required
def register_for_activity(current_user, activity_id):
    """Etkinliğe katıl"""
    try:
        # User ID kontrolü
        if not current_user:
            logger.error("register_for_activity: current_user bulunamadı")
            return jsonify({'message': 'Kullanıcı bilgisi bulunamadı'}), 401
            
        activity = db.session.get(Activity, activity_id)
        if not activity:
            return jsonify({'message': 'Etkinlik bulunamadı'}), 404
            
        # ✅ Database columns: registered_count, capacity
        if activity.registered_count >= activity.capacity:
            return jsonify({'message': 'Kontenjan dolu'}), 400
            
        user = current_user
        
        # ✅ Database column: event_id
        # Sadece gerekli kolonları seç (name, email, removed kolonları veritabanında yok olabilir)
        # SQLAlchemy'nin tüm kolonları seçmesini önlemek için sadece id'yi seç
        # removed kolonu veritabanında yok, bu yüzden kontrol etmiyoruz
        existing_id = db.session.query(ActivityParticipant.id).filter(
            ActivityParticipant.event_id == activity_id,
            ActivityParticipant.user_id == user.id
        ).first()
        
        if existing_id:
            return jsonify({'message': 'Zaten kayıtlısınız'}), 400
            
        # Participant oluştur - name ve email kolonları nullable, veritabanında yoksa None olur
        participant = ActivityParticipant(
            event_id=activity_id,  # ✅ Database column
            user_id=user.id,
            status='registered'  # ✅ Database column
        )
        # name ve email kolonları varsa set et (nullable olduğu için hata vermez)
        try:
            if hasattr(participant, 'email'):
                participant.email = user.email
            if hasattr(participant, 'name'):
                participant.name = f"{user.first_name or ''} {user.last_name or ''}".strip() or user.username
        except (AttributeError, KeyError):
            # Kolonlar yoksa sessizce geç
            pass
        
        db.session.add(participant)
        activity.registered_count += 1  # ✅ Database column
        db.session.commit()
        
        logger.info(f"User {user.id} registered for activity {activity_id}")
        return jsonify({'message': 'Kayıt başarılı', 'activity': activity.to_dict()}), 200
        
    except Exception as e:
        db.session.rollback()
        logger.error(f"HATA (register): {e}")
        import traceback
        logger.error(traceback.format_exc())
        return jsonify({'message': f'Kayıt başarısız: {str(e)}'}), 500


@activity_bp.route('/activities/<int:activity_id>/unregister', methods=['POST'])
@token_required
def unregister_from_activity(current_user, activity_id):
    """Etkinlikten ayrıl"""
    try:
        if not current_user:
            return jsonify({'message': 'Kullanıcı bilgisi bulunamadı'}), 401
            
        # ✅ Database column: event_id
        participant = ActivityParticipant.query.filter_by(
            event_id=activity_id, user_id=current_user.id
        ).first()  # removed kolonu veritabanında yok
        
        if not participant:
            return jsonify({'message': 'Kayıt bulunamadı'}), 400
            
        activity = db.session.get(Activity, activity_id)
        db.session.delete(participant)
        activity.registered_count = max(0, activity.registered_count - 1)  # ✅ Database column
        db.session.commit()
        
        return jsonify({'message': 'Kayıt silindi'}), 200
        
    except Exception as e:
        db.session.rollback()
        logger.error(f"HATA (unregister): {e}")
        import traceback
        logger.error(traceback.format_exc())
        return jsonify({'message': 'İşlem başarısız'}), 500


@activity_bp.route('/admin/activities/<int:activity_id>/participants/<int:participant_id>/remove', methods=['POST'])
@admin_required
def remove_participant(current_user, activity_id, participant_id):
    """Katılımcıyı etkinlikten çıkar (admin)"""
    try:
        participant = ActivityParticipant.query.get(participant_id)
        # ✅ Database column: event_id
        if not participant or participant.event_id != activity_id:
            return jsonify({'message': 'Katılımcı bulunamadı'}), 404
            
        data = request.get_json()
        reason = data.get('reason', '')
        has_excuse = data.get('has_excuse', False)
        
        # removed kolonu veritabanında yok, bu yüzden kaldırıldı
        # participant.removed = True
        # participant.removed_reason = reason
        # participant.removed_by = request.user_id
        # participant.removed_at = datetime.now(timezone.utc)
        # Bunun yerine status kullanılabilir veya participant silinebilir
        
        activity = db.session.get(Activity, activity_id)
        activity.registered_count = max(0, activity.registered_count - 1)  # ✅ Database column
        
        # Email gönderimi (mazaretli ise)
        if has_excuse:
            try:
                send_participant_removed_email(
                    participant.email, participant.name, activity.title, 
                    reason, participant.user_id
                )
                participant.notified = True
            except Exception as e:
                logger.error(f"Email hatası: {e}")
        
        db.session.commit()
        return jsonify({'message': 'Katılımcı çıkarıldı'}), 200
        
    except Exception as e:
        db.session.rollback()
        logger.error(f"HATA (remove_participant): {e}")
        import traceback
        logger.error(traceback.format_exc())
        return jsonify({'message': 'İşlem başarısız'}), 500

# ==================== ADMIN ETKİNLİK CRUD İŞLEMLERİ ====================

@activity_bp.route('/admin/activities/<int:activity_id>', methods=['PUT'])
@admin_required
def update_activity(current_user, activity_id):
    """Etkinliği güncelle (admin)"""
    try:
        activity = db.session.get(Activity, activity_id)
        if not activity:
            return jsonify({'message': 'Etkinlik bulunamadı'}), 404
        
        # FormData veya JSON olabilir
        if request.content_type and 'multipart/form-data' in request.content_type:
            data = request.form.to_dict()
        else:
            data = request.get_json() or {}
        
        # Güncelle
        if 'title' in data:
            activity.title = data['title']
        if 'description' in data:
            activity.description = data['description']
        if 'category' in data:
            activity.category = data['category']
        if 'location' in data:
            activity.location = data['location']
        if 'capacity' in data:
            activity.capacity = int(data['capacity']) if data['capacity'] else 50
        
        # Tarih güncelleme
        date_field = data.get('eventDate') or data.get('date')
        if date_field:
            try:
                activity.event_date = datetime.strptime(date_field, '%Y-%m-%d').date()
            except ValueError:
                pass
        
        time_field = data.get('eventTime') or data.get('time')
        if time_field:
            activity.event_time = time_field
        
        # Poster güncelleme (base64 veya file upload)
        if 'poster' in request.files:
            file = request.files['poster']
            if file and file.filename:
                import base64
                file_data = file.read()
                mime_type = file.content_type or 'image/jpeg'
                activity.poster = f"data:{mime_type};base64,{base64.b64encode(file_data).decode('utf-8')}"
        elif 'poster' in data and data['poster']:
            # Base64 string olarak gelebilir
            if data['poster'].startswith('data:image') or data['poster'].startswith('data:video'):
                activity.poster = data['poster']
        
        # Fotoğrafları güncelle (base64 string array - geçmiş etkinlikler için)
        if 'photos' in data and isinstance(data['photos'], list):
            # Tüm fotoğrafları set et (mevcut + yeni)
            photos_list = []
            for photo in data['photos']:
                if isinstance(photo, str) and (photo.startswith('data:image') or photo.startswith('data:video')):
                    photos_list.append(photo)
            activity.photos = photos_list
        
        activity.updated_at = datetime.now(timezone.utc)
        db.session.commit()
        
        # Admin log
        try:
            log_entry = AdminLog(
                admin_user_id=request.user_id,
                action='update_activity',
                description=f'Etkinlik güncellendi: {activity.title}',
                target_activity_id=activity.id
            )
            db.session.add(log_entry)
            db.session.commit()
        except:
            pass
        
        logger.info(f"Activity {activity_id} updated by user {request.user_id}")
        return jsonify({
            'success': True,
            'message': 'Etkinlik güncellendi',
            'activity': activity.to_dict()
        }), 200
        
    except Exception as e:
        db.session.rollback()
        logger.error(f"HATA (update_activity): {e}")
        import traceback
        logger.error(traceback.format_exc())
        return jsonify({'message': 'Etkinlik güncellenemedi', 'error': str(e)}), 500


@activity_bp.route('/admin/activities/<int:activity_id>', methods=['DELETE'])
@admin_required
def delete_activity(current_user, activity_id):
    """Etkinliği sil (admin)"""
    try:
        activity = db.session.get(Activity, activity_id)
        if not activity:
            return jsonify({'message': 'Etkinlik bulunamadı'}), 404
        
        title = activity.title
        
        # Önce katılımcıları sil
        ActivityParticipant.query.filter_by(event_id=activity_id).delete()
        
        # Etkinliği sil
        db.session.delete(activity)
        db.session.commit()
        
        # Admin log
        try:
            log_entry = AdminLog(
                admin_user_id=request.user_id,
                action='delete_activity',
                description=f'Etkinlik silindi: {title}'
            )
            db.session.add(log_entry)
            db.session.commit()
        except:
            pass
        
        logger.info(f"Activity {activity_id} deleted by user {request.user_id}")
        return jsonify({
            'success': True,
            'message': 'Etkinlik silindi'
        }), 200
        
    except Exception as e:
        db.session.rollback()
        logger.error(f"HATA (delete_activity): {e}")
        import traceback
        logger.error(traceback.format_exc())
        return jsonify({'message': 'Etkinlik silinemedi', 'error': str(e)}), 500


@activity_bp.route('/admin/activities/<int:activity_id>/participants', methods=['GET'])
@admin_required
def get_activity_participants(current_user, activity_id):
    """Etkinlik katılımcılarını listele (admin)"""
    try:
        activity = db.session.get(Activity, activity_id)
        if not activity:
            return jsonify({'message': 'Etkinlik bulunamadı'}), 404
        
        participants = ActivityParticipant.query.filter_by(event_id=activity_id).all()
        
        # N+1 sorununu önlemek için tüm kullanıcıları tek seferde çek
        user_ids = [p.user_id for p in participants if p.user_id]
        users_map = {}
        if user_ids:
            users = User.query.filter(User.id.in_(user_ids)).all()
            users_map = {u.id: u for u in users}
            
        result = []
        for p in participants:
            p_dict = p.to_dict()
            
            # Üye ise user bilgilerini ekle
            if p.user_id:
                user = users_map.get(p.user_id)
                if user:
                    p_dict['type'] = 'member'
                    p_dict['username'] = user.username
                    p_dict['name'] = f"{user.first_name or ''} {user.last_name or ''}".strip() or user.username
                    p_dict['email'] = user.email
            else:
                p_dict['type'] = 'guest'
            
            result.append(p_dict)
        
        return jsonify({
            'success': True,
            'participants': result,
            'count': len(result)
        }), 200
        
    except Exception as e:
        logger.error(f"HATA (get_activity_participants): {e}")
        return jsonify({'message': 'Katılımcı listesi alınamadı', 'error': str(e)}), 500


@activity_bp.route('/admin/activities/<int:activity_id>/participants/<int:participant_id>', methods=['DELETE'])
@admin_required
def delete_participant(current_user, activity_id, participant_id):
    """Katılımcıyı etkinlikten çıkar (admin)"""
    try:
        participant = db.session.get(ActivityParticipant, participant_id)
        if not participant or participant.event_id != activity_id:
            return jsonify({'message': 'Katılımcı bulunamadı'}), 404
        
        activity = db.session.get(Activity, activity_id)
        
        # Katılımcıyı sil
        db.session.delete(participant)
        
        # Registered count güncelle
        if activity:
            activity.registered_count = max(0, activity.registered_count - 1)
        
        db.session.commit()
        
        logger.info(f"Participant {participant_id} removed from activity {activity_id}")
        return jsonify({
            'success': True,
            'message': 'Katılımcı çıkarıldı'
        }), 200
        
    except Exception as e:
        db.session.rollback()
        logger.error(f"HATA (delete_participant): {e}")
        return jsonify({'message': 'Katılımcı çıkarılamadı', 'error': str(e)}), 500


@activity_bp.route('/admin/activities/<int:activity_id>/photos', methods=['POST'])
@admin_required
def upload_activity_photos(current_user, activity_id):
    """Etkinliğe fotoğraf yükle (admin) - Base64 string array veya FormData destekler"""
    try:
        activity = db.session.get(Activity, activity_id)
        if not activity:
            return jsonify({'message': 'Etkinlik bulunamadı'}), 404
        
        import base64
        
        # Mevcut fotoğrafları al
        existing_photos = activity.photos if isinstance(activity.photos, list) else []
        new_photos = []
        
        # JSON body'den base64 string array kontrolü
        if request.is_json:
            data = request.get_json()
            if 'photos' in data and isinstance(data['photos'], list):
                # Base64 string array olarak geldi (Image veya Video)
                for photo_base64 in data['photos']:
                    if isinstance(photo_base64, str) and (photo_base64.startswith('data:image') or photo_base64.startswith('data:video')):
                        new_photos.append(photo_base64)
        
        # FormData ile file upload kontrolü (geriye dönük uyumluluk)
        if 'photos' in request.files:
            files = request.files.getlist('photos')
            for file in files:
                if file and file.filename:
                    file_data = file.read()
                    mime_type = file.content_type or 'image/jpeg'
                    # Sadece image ve video tiplerine izin ver
                    if not (mime_type.startswith('image/') or mime_type.startswith('video/')):
                        continue
                    photo_base64 = f"data:{mime_type};base64,{base64.b64encode(file_data).decode('utf-8')}"
                    new_photos.append(photo_base64)
        
        if len(new_photos) == 0:
            return jsonify({'message': 'Fotoğraf bulunamadı'}), 400
        
        # Tüm fotoğrafları birleştir
        activity.photos = existing_photos + new_photos
        activity.updated_at = datetime.now(timezone.utc)
        db.session.commit()
        
        # Admin log
        try:
            log_entry = AdminLog(
                admin_user_id=request.user_id,
                action='upload_photos',
                description=f'Etkinliğe {len(new_photos)} fotoğraf yüklendi: {activity.title}',
                target_activity_id=activity.id
            )
            db.session.add(log_entry)
            db.session.commit()
        except:
            pass
        
        logger.info(f"Uploaded {len(new_photos)} photos to activity {activity_id}")
        return jsonify({
            'success': True,
            'message': f'{len(new_photos)} fotoğraf yüklendi',
            'photos': activity.photos
        }), 200
        
    except Exception as e:
        db.session.rollback()
        logger.error(f"HATA (upload_activity_photos): {e}")
        import traceback
        logger.error(traceback.format_exc())
        return jsonify({'message': 'Fotoğraflar yüklenemedi', 'error': str(e)}), 500


@activity_bp.route('/admin/activities/<int:activity_id>/photos/<int:photo_index>', methods=['DELETE'])
@admin_required
def delete_activity_photo(current_user, activity_id, photo_index):
    """Etkinlik fotoğrafını sil (admin)"""
    try:
        activity = db.session.get(Activity, activity_id)
        if not activity:
            return jsonify({'message': 'Etkinlik bulunamadı'}), 404
        
        photos = activity.photos if isinstance(activity.photos, list) else []
        
        if photo_index < 0 or photo_index >= len(photos):
            return jsonify({'message': 'Fotoğraf bulunamadı'}), 404
        
        # Fotoğrafı listeden çıkar
        photos.pop(photo_index)
        activity.photos = photos
        activity.updated_at = datetime.now(timezone.utc)
        db.session.commit()
        
        # Admin log
        try:
            log_entry = AdminLog(
                admin_user_id=request.user_id,
                action='delete_photo',
                description=f'Etkinlikten fotoğraf silindi: {activity.title}',
                target_activity_id=activity.id
            )
            db.session.add(log_entry)
            db.session.commit()
        except:
            pass
        
        logger.info(f"Photo {photo_index} deleted from activity {activity_id}")
        return jsonify({
            'success': True,
            'message': 'Fotoğraf silindi'
        }), 200
        
    except Exception as e:
        db.session.rollback()
        logger.error(f"HATA (delete_activity_photo): {e}")
        return jsonify({'message': 'Fotoğraf silinemedi', 'error': str(e)}), 500


@activity_bp.route('/admin/activities/stats', methods=['GET'])
@admin_required
def get_activity_stats(current_user):
    """Etkinlik istatistikleri (admin dashboard için)"""
    try:
        from datetime import date
        today = date.today()
        
        # Toplam etkinlik
        total_events = Activity.query.count()
        
        # Yaklaşan etkinlikler
        upcoming_events = Activity.query.filter(
            func.date(Activity.event_date) >= today
        ).count()
        
        # Geçmiş etkinlikler
        past_events = Activity.query.filter(
            func.date(Activity.event_date) < today
        ).count()
        
        # Toplam katılımcı (tüm etkinliklerin toplamı)
        total_participants = db.session.query(func.sum(Activity.registered_count)).scalar() or 0
        
        return jsonify({
            'success': True,
            'stats': {
                'totalEvents': total_events,
                'upcomingEvents': upcoming_events,
                'pastEvents': past_events,
                'totalParticipants': int(total_participants)
            }
        }), 200
        
    except Exception as e:
        logger.error(f"HATA (get_activity_stats): {e}")
        return jsonify({'message': 'İstatistikler alınamadı', 'error': str(e)}), 500


# Ana mantık: Logic -> Service, Route -> Controller