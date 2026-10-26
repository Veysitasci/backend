# -*- coding: utf-8 -*-
"""
Activity Guest Registration Routes
Misafir kullanıcıların etkinliklere katılması için endpoint'ler
"""
from flask import Blueprint, request, jsonify
from backend.extensions import db
from sqlalchemy import or_, and_
from backend.models.event import Activity, ActivityParticipant
from werkzeug.security import generate_password_hash, check_password_hash
from datetime import datetime, timezone
import logging

logger = logging.getLogger(__name__)

activity_guest_bp = Blueprint('activity_guest_bp', __name__, url_prefix='/api')


@activity_guest_bp.route('/activities/<int:activity_id>/register-guest', methods=['POST'])
def register_guest(activity_id):
    """Misafir kullanıcı kaydı"""
    try:
        data = request.get_json()
        
        # Validasyon
        guest_name = data.get('guestName', '').strip()
        guest_surname = data.get('guestSurname', '').strip()
        guest_email = data.get('guestEmail', '').strip().lower()
        guest_password = data.get('guestPassword', '').strip()
        
        if not guest_name or not guest_surname:
            return jsonify({
                'success': False,
                'message': 'Ad ve soyad gereklidir'
            }), 400
        
        if not guest_name or not guest_surname:
            return jsonify({
                'success': False,
                'message': 'Ad ve soyad gereklidir'
            }), 400
        
        # Email ve Şifre artık zorunlu değil (Google Form tarzı)
        # if not guest_email: ...

        # Şifre otomatik oluşturulsun (veritabanı constraint için) ama kullanıcıya gösterilmesine gerek yok
        import secrets
        if not guest_password:
            guest_password = secrets.token_urlsafe(8)
        
        # Minimum password length check removed since user doesn't set it

        
        # Etkinlik kontrolü
        activity = db.session.get(Activity, activity_id)
        if not activity:
            return jsonify({
                'success': False,
                'message': 'Etkinlik bulunamadı'
            }), 404
        
        # Üye mi kontrol et
        from backend.models.user import User
        user = User.query.filter_by(email=guest_email).first()
        user_id = user.id if user else None

        # Kontenjan kontrolü
        if activity.capacity > 0 and activity.registered_count >= activity.capacity:
            return jsonify({
                'success': False,
                'message': 'Kontenjan dolu'
            }), 400
        
        # Aynı ad-soyad VEYA aynı email ile kayıt var mı kontrol et
        existing = ActivityParticipant.query.filter(
            ActivityParticipant.event_id == activity_id,
            or_(
                and_(ActivityParticipant.guest_name == guest_name, ActivityParticipant.guest_surname == guest_surname),
                ActivityParticipant.email == guest_email if guest_email else text("1=0"), # Email varsa kontrol et
                ActivityParticipant.user_id == user_id if user_id else -1
            )
        ).first()
        
        if existing:
            return jsonify({
                'success': False,
                'message': 'Bu bilgilerle zaten kayıt var. Giriş yapmayı deneyin.'
            }), 400
        
        # Şifreyi hash'le
        password_hash = generate_password_hash(guest_password)
        
        # Participant oluştur
        participant = ActivityParticipant(
            event_id=activity_id,
            user_id=user_id,
            guest_name=guest_name,
            guest_surname=guest_surname,
            guest_password=password_hash,
            status='registered',
            name=f"{guest_name} {guest_surname}",
            email=guest_email,
            guest_faculty=data.get('guestFaculty', ''),
            guest_suggestion=data.get('guestSuggestion', ''),
            hear_about_us=data.get('hearAboutUs', '')
        )
        
        db.session.add(participant)
        activity.registered_count += 1
        db.session.commit()
        
        logger.info(f"Guest {guest_name} {guest_surname} registered for activity {activity_id}")
        
        return jsonify({
            'success': True,
            'message': 'Kayıt başarılı',
            'participantId': participant.id,
            'password': guest_password, # Şifreyi geri döndür
            'activity': activity.to_dict()
        }), 200
        
    except Exception as e:
        db.session.rollback()
        logger.error(f"Guest registration error: {e}")
        import traceback
        logger.error(traceback.format_exc())
        return jsonify({
            'success': False,
            'message': 'Kayıt sırasında hata oluştu'
        }), 500


@activity_guest_bp.route('/activities/<int:activity_id>/guest-verify', methods=['POST'])
def verify_guest(activity_id):
    """Misafir kullanıcı şifre doğrulama"""
    try:
        data = request.get_json()
        
        guest_name = data.get('guestName', '').strip()
        guest_surname = data.get('guestSurname', '').strip()
        guest_password = data.get('guestPassword', '').strip()
        
        if not guest_name or not guest_surname or not guest_password:
            return jsonify({
                'success': False,
                'message': 'Tüm alanlar gereklidir'
            }), 400
        
        # Participant bul
        guest_email = data.get('guestEmail', '').strip().lower()

        if guest_email:
            # Email varsa onunla ara
            participant = ActivityParticipant.query.filter_by(
                event_id=activity_id,
                email=guest_email
            ).first()
        else:
            # Email yoksa eski usul ad soyad ile ara
            participant = ActivityParticipant.query.filter_by(
                event_id=activity_id,
                guest_name=guest_name,
                guest_surname=guest_surname
            ).first()
        
        if not participant:
            return jsonify({
                'success': False,
                'message': 'Kayıt bulunamadı',
                'isRegistered': False
            }), 404
        
        # Şifre kontrolü
        if not participant.guest_password:
            return jsonify({
                'success': False,
                'message': 'Şifre bulunamadı'
            }), 400
        
        if not check_password_hash(participant.guest_password, guest_password):
            return jsonify({
                'success': False,
                'message': 'Şifre hatalı'
            }), 401
        
        return jsonify({
            'success': True,
            'message': 'Giriş başarılı',
            'participantId': participant.id,
            'isRegistered': True
        }), 200
        
    except Exception as e:
        logger.error(f"Guest verification error: {e}")
        return jsonify({
            'success': False,
            'message': 'Doğrulama sırasında hata oluştu'
        }), 500


@activity_guest_bp.route('/activities/<int:activity_id>/unregister-guest', methods=['DELETE'])
def unregister_guest(activity_id):
    """Misafir kullanıcı kaydını sil"""
    try:
        data = request.get_json()
        
        guest_name = data.get('guestName', '').strip()
        guest_surname = data.get('guestSurname', '').strip()
        guest_password = data.get('guestPassword', '').strip()
        
        if not guest_name or not guest_surname or not guest_password:
            return jsonify({
                'success': False,
                'message': 'Tüm alanlar gereklidir'
            }), 400
        
        # Participant bul
        guest_email = data.get('guestEmail', '').strip().lower()

        if guest_email:
            # Email varsa onunla ara
            participant = ActivityParticipant.query.filter_by(
                event_id=activity_id,
                email=guest_email
            ).first()
        else:
            # Email yoksa eski usul ad soyad ile ara
            participant = ActivityParticipant.query.filter_by(
                event_id=activity_id,
                guest_name=guest_name,
                guest_surname=guest_surname
            ).first()
        
        if not participant:
            return jsonify({
                'success': False,
                'message': 'Kayıt bulunamadı'
            }), 404
        
        # Şifre kontrolü
        if not participant.guest_password or not check_password_hash(participant.guest_password, guest_password):
            return jsonify({
                'success': False,
                'message': 'Şifre hatalı'
            }), 401
        
        # Activity bul ve registered_count güncelle
        activity = db.session.get(Activity, activity_id)
        
        # Participant sil
        db.session.delete(participant)
        
        if activity:
            activity.registered_count = max(0, activity.registered_count - 1)
        
        db.session.commit()
        
        logger.info(f"Guest {guest_name} {guest_surname} unregistered from activity {activity_id}")
        
        return jsonify({
            'success': True,
            'message': 'Kayıt silindi'
        }), 200
        
    except Exception as e:
        db.session.rollback()
        logger.error(f"Guest unregistration error: {e}")
        return jsonify({
            'success': False,
            'message': 'Kayıt silinirken hata oluştu'
        }), 500
