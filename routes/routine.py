# -*- coding: utf-8 -*-
"""
Routine Routes - Rutin Etkinlikler API
Endpoints: list, detail, join, leave, guest support
"""
import logging
from datetime import datetime, date, timedelta
from flask import Blueprint, jsonify, request
from backend.extensions import db
from backend.models.routine import Routine, RoutineSession, RoutineContent, RoutineParticipant
from backend.models.user import User
from backend.utils.decorators import token_required, admin_required, token_optional
import secrets
import hashlib

logger = logging.getLogger(__name__)
routine_bp = Blueprint('routine', __name__)

# Gün isimleri (Türkçe)
DAY_NAMES = ['Pazartesi', 'Salı', 'Çarşamba', 'Perşembe', 'Cuma', 'Cumartesi', 'Pazar']


@routine_bp.route('/api/routines', methods=['GET'])
@token_optional
def get_routines(current_user):
    """Tüm aktif rutinleri listele"""
    try:
        category = request.args.get('category')
        
        query = Routine.query.filter_by(is_active=True)
        
        if category:
            query = query.filter_by(category=category)
        
        routines = query.order_by(Routine.is_featured.desc(), Routine.created_at.desc()).all()
        
        # Kullanıcının katıldığı rutinleri bul
        joined_routine_ids = set()
        if current_user:
            joined_routine_ids = {
                p.routine_id for p in RoutineParticipant.query.filter_by(
                    user_id=current_user.id, 
                    status='active'
                ).all()
            }

        result = []
        for routine in routines:
            routine_dict = routine.to_dict()
            
            # Katılım durumu
            if current_user:
                routine_dict['is_joined'] = routine.id in joined_routine_ids

            # İçerik bilgilerini ekle
            content = RoutineContent.query.filter_by(routine_id=routine.id).first()
            if content:
                routine_dict['content'] = content.to_dict()
            
            # Sonraki oturum tarihini hesapla
            routine_dict['nextSessionDate'] = _calculate_next_session(routine)
            routine_dict['dayName'] = DAY_NAMES[routine.day_of_week] if routine.day_of_week is not None else None
            
            result.append(routine_dict)
        
        return jsonify({
            'success': True,
            'routines': result,
            'count': len(result)
        }), 200
        
    except Exception as e:
        logger.error(f"❌ get_routines error: {e}")
        return jsonify({'success': False, 'message': 'Rutinler yüklenemedi'}), 500


@routine_bp.route('/api/routines/<int:routine_id>', methods=['GET'])
@token_optional
def get_routine_detail(current_user, routine_id):
    """Rutin detayı"""
    try:
        routine = Routine.query.get(routine_id)
        if not routine:
            return jsonify({'success': False, 'message': 'Rutin bulunamadı'}), 404
        
        routine_dict = routine.to_dict()
        
        # Katılım durumu kontrolü
        if current_user:
            existing = RoutineParticipant.query.filter_by(
                routine_id=routine_id,
                user_id=current_user.id,
                status='active'
            ).first()
            routine_dict['is_joined'] = True if existing else False
        
        # İçerik
        content = RoutineContent.query.filter_by(routine_id=routine.id).first()
        if content:
            routine_dict['content'] = content.to_dict()
        
        # Oturumlar (gelecek 5 oturum)
        sessions = RoutineSession.query.filter(
            RoutineSession.routine_id == routine.id,
            RoutineSession.session_date >= date.today()
        ).order_by(RoutineSession.session_date).limit(5).all()
        routine_dict['upcomingSessions'] = [s.to_dict() for s in sessions]
        
        # Katılımcılar
        raw_participants = RoutineParticipant.query.filter_by(
            routine_id=routine.id,
            status='active'
        ).all()
        
        participants_list = []
        for p in raw_participants:
            if not p.is_guest and p.user_id:
                user = User.query.get(p.user_id)
                if user:
                    participants_list.append({
                        'id': user.id,
                        'name': user.full_name,
                        'image': user.profile_image,
                        'color': user.profile_image_color,
                        'isGuest': False
                    })
            else:
                participants_list.append({
                    'id': p.id,
                    'name': f"{p.guest_name} {p.guest_surname or ''}".strip(),
                    'isGuest': True
                })
        
        routine_dict['participants'] = participants_list
        routine_dict['participantCount'] = len(participants_list)
        
        # Gün adı
        routine_dict['dayName'] = DAY_NAMES[routine.day_of_week] if routine.day_of_week is not None else None
        routine_dict['nextSessionDate'] = _calculate_next_session(routine)
        
        return jsonify({
            'success': True,
            'routine': routine_dict
        }), 200
        
    except Exception as e:
        logger.error(f"❌ get_routine_detail error: {e}")
        return jsonify({'success': False, 'message': 'Rutin detayı yüklenemedi'}), 500


@routine_bp.route('/api/routines/<int:routine_id>/join', methods=['POST'])
@token_required
def join_routine(current_user, routine_id):
    """Üye olarak rutine katıl"""
    try:
        routine = Routine.query.get(routine_id)
        if not routine:
            return jsonify({'success': False, 'message': 'Rutin bulunamadı'}), 404
        
        # Zaten katılmış mı?
        existing = RoutineParticipant.query.filter_by(
            routine_id=routine_id,
            user_id=current_user.id,
            status='active'
        ).first()
        
        if existing:
            return jsonify({'success': False, 'message': 'Zaten bu rutine üye olarak kayıtlısınız'}), 400
        
        # Daha önce misafir olarak bu e-posta ile katılmış mı?
        existing_guest = RoutineParticipant.query.filter_by(
            routine_id=routine_id,
            guest_email=current_user.email.lower(),
            status='active'
        ).first()
        
        if existing_guest:
            return jsonify({
                'success': False, 
                'message': 'Bu rutine daha önce misafir olarak katılmışsınız. Lütfen önce misafir kaydınızı iptal edin.'
            }), 400
        
        # Kapasite kontrolü
        current_count = RoutineParticipant.query.filter_by(
            routine_id=routine_id,
            status='active'
        ).count()
        
        if routine.capacity and current_count >= routine.capacity:
            return jsonify({'success': False, 'message': 'Rutin kapasitesi dolu'}), 400
        
        # Katılımcı ekle
        participant = RoutineParticipant(
            routine_id=routine_id,
            user_id=current_user.id,
            is_guest=False,
            status='active'
        )
        db.session.add(participant)
        
        # Sayacı güncelle
        routine.participant_count = current_count + 1
        
        db.session.commit()
        
        logger.info(f"✅ User {current_user.id} joined routine {routine_id}")
        return jsonify({
            'success': True,
            'message': 'Rutine başarıyla katıldınız'
        }), 200
        
    except Exception as e:
        db.session.rollback()
        logger.error(f"❌ join_routine error: {e}")
        return jsonify({'success': False, 'message': 'Katılım başarısız'}), 500


@routine_bp.route('/api/routines/<int:routine_id>/join-guest', methods=['POST'])
def join_routine_guest(routine_id):
    """Misafir olarak rutine katıl"""
    try:
        data = request.get_json()
        
        # Gerekli alanları kontrol et
        required_fields = ['name', 'surname', 'email']
        for field in required_fields:
            if not data.get(field):
                return jsonify({'success': False, 'message': f'{field} alanı gerekli'}), 400
        
        routine = Routine.query.get(routine_id)
        if not routine:
            return jsonify({'success': False, 'message': 'Rutin bulunamadı'}), 404
        
        email = data['email'].strip().lower()

        # 1. Bu e-posta bir üyeye mi ait?
        user = User.query.filter_by(email=email).first()
        user_id = user.id if user else None

        # 2. Zaten bu rutine katılmış mı? (Misafir veya Üye kontrolü)
        # Önce misafir kontrolü
        existing_guest = RoutineParticipant.query.filter_by(
            routine_id=routine_id,
            guest_email=email,
            status='active'
        ).first()
        
        if existing_guest:
            return jsonify({'success': False, 'message': 'Bu e-posta ile zaten kayıt yapılmış'}), 400

        # Üye katılımcılar arasında bu e-posta var mı?
        if user_id:
            existing_member = RoutineParticipant.query.filter_by(
                routine_id=routine_id,
                user_id=user_id,
                status='active'
            ).first()

            if existing_member:
                return jsonify({'success': False, 'message': 'Bu e-posta ile zaten üye girişi yapılarak katılım sağlanmış'}), 400
        
        # Kapasite kontrolü
        current_count = RoutineParticipant.query.filter_by(
            routine_id=routine_id,
            status='active'
        ).count()
        
        if routine.capacity and current_count >= routine.capacity:
            return jsonify({'success': False, 'message': 'Rutin kapasitesi dolu'}), 400
        
        # Şifre oluştur (kayıt silme için)
        # Şifre yönetimi: Eğer şifre gelmezse otomatik üret
        import secrets
        guest_password = data.get('password')
        if not guest_password:
            guest_password = secrets.token_urlsafe(8)
        
        password_hash = hashlib.sha256(guest_password.encode()).hexdigest()
        
        # Misafir katılımcı ekle
        participant = RoutineParticipant(
            routine_id=routine_id,
            is_guest=not user_id,
            user_id=user_id,
            guest_name=data['name'],
            guest_surname=data['surname'],
            guest_email=data['email'].lower(),
            guest_phone=data.get('phone'),
            guest_password=password_hash,
            status='active'
        )
        db.session.add(participant)
        
        # Sayacı güncelle
        routine.participant_count = current_count + 1
        
        db.session.commit()
        
        logger.info(f"✅ Guest {data['email']} joined routine {routine_id}")
        return jsonify({
            'success': True,
            'message': 'Rutine başarıyla katıldınız',
            'password': guest_password  # Kullanıcıya göster (kayıt silme için)
        }), 200
        
    except Exception as e:
        db.session.rollback()
        logger.error(f"❌ join_routine_guest error: {e}")
        return jsonify({'success': False, 'message': 'Kayıt başarısız'}), 500


@routine_bp.route('/api/routines/<int:routine_id>/leave', methods=['POST'])
@token_required
def leave_routine(current_user, routine_id):
    """Üye olarak rutinden ayrıl"""
    try:
        participant = RoutineParticipant.query.filter_by(
            routine_id=routine_id,
            user_id=current_user.id,
            status='active'
        ).first()
        
        if not participant:
            return jsonify({'success': False, 'message': 'Bu rutine kayıtlı değilsiniz'}), 400
        
        participant.status = 'left'
        participant.left_at = datetime.utcnow()
        
        # Sayacı güncelle
        routine = Routine.query.get(routine_id)
        if routine and routine.participant_count > 0:
            routine.participant_count -= 1
        
        db.session.commit()
        
        logger.info(f"✅ User {current_user.id} left routine {routine_id}")
        return jsonify({
            'success': True,
            'message': 'Rutinden ayrıldınız'
        }), 200
        
    except Exception as e:
        db.session.rollback()
        logger.error(f"❌ leave_routine error: {e}")
        return jsonify({'success': False, 'message': 'Ayrılma başarısız'}), 500


@routine_bp.route('/api/routines/<int:routine_id>/leave-guest', methods=['POST'])
def leave_routine_guest(routine_id):
    """Misafir olarak rutinden ayrıl (email + şifre ile)"""
    try:
        data = request.get_json()
        
        email = data.get('email', '').strip().lower()
        password = data.get('password', '')
        
        if not email or not password:
            return jsonify({'success': False, 'message': 'Email ve şifre gerekli'}), 400
        
        password_hash = hashlib.sha256(password.encode()).hexdigest()
        
        participant = RoutineParticipant.query.filter_by(
            routine_id=routine_id,
            guest_email=email,
            guest_password=password_hash,
            status='active'
        ).first()
        
        if not participant:
            return jsonify({'success': False, 'message': 'Kayıt bulunamadı veya şifre yanlış'}), 400
        
        participant.status = 'left'
        participant.left_at = datetime.utcnow()
        
        # Sayacı güncelle
        routine = Routine.query.get(routine_id)
        if routine and routine.participant_count > 0:
            routine.participant_count -= 1
        
        db.session.commit()
        
        logger.info(f"✅ Guest {email} left routine {routine_id}")
        return jsonify({
            'success': True,
            'message': 'Kaydınız silindi'
        }), 200
        
    except Exception as e:
        db.session.rollback()
        logger.error(f"❌ leave_routine_guest error: {e}")
        return jsonify({'success': False, 'message': 'Ayrılma başarısız'}), 500


@routine_bp.route('/api/routines/<int:routine_id>/verify-guest', methods=['POST'])
def verify_routine_guest(routine_id):
    """Misafir girişini doğrula (email + şifre ile)"""
    try:
        data = request.get_json()
        email = data.get('email', '').strip().lower()
        password = data.get('password', '')
        
        if not email or not password:
            return jsonify({'success': False, 'message': 'Email ve şifre gerekli'}), 400
        
        password_hash = hashlib.sha256(password.encode()).hexdigest()
        
        logger.debug(f"[VerifyGuest] Routine: {routine_id}, Email: {email}, PasswordHash (first 8): {password_hash[:8]}")

        # Participant bul (Misafir veya Misafir formundan kayıt olmuş Üye)
        participant = RoutineParticipant.query.filter(
            RoutineParticipant.routine_id == routine_id,
            RoutineParticipant.guest_email == email,
            RoutineParticipant.guest_password == password_hash,
            RoutineParticipant.status == 'active'
        ).first()
        
        if not participant:
            # Daha detaylı kontrol (sadece email var mı?)
            exists = RoutineParticipant.query.filter_by(routine_id=routine_id, guest_email=email, status='active').first()
            if exists:
                logger.warning(f"[VerifyGuest] Participant found by email but password mismatch for {email}")
            else:
                logger.warning(f"[VerifyGuest] Participant NOT found by email for {email} in routine {routine_id}")

            return jsonify({'success': False, 'message': 'Kayıt bulunamadı veya şifre yanlış'}), 400
        
        return jsonify({
            'success': True,
            'message': 'Giriş başarılı',
            'guest': {
                'name': participant.guest_name,
                'surname': participant.guest_surname,
                'email': participant.guest_email
            }
        }), 200
        
    except Exception as e:
        logger.error(f"❌ verify_routine_guest error: {e}")
        return jsonify({'success': False, 'message': 'Doğrulama başarısız'}), 500


@routine_bp.route('/api/routines/<int:routine_id>/sessions', methods=['GET'])
def get_routine_sessions(routine_id):
    """Rutin oturumlarını listele"""
    try:
        sessions = RoutineSession.query.filter_by(routine_id=routine_id)\
            .order_by(RoutineSession.session_date.desc()).limit(20).all()
        
        return jsonify({
            'success': True,
            'sessions': [s.to_dict() for s in sessions]
        }), 200
        
    except Exception as e:
        logger.error(f"❌ get_routine_sessions error: {e}")
        return jsonify({'success': False, 'message': 'Oturumlar yüklenemedi'}), 500


# ==================== ADMIN ROUTINE CRUD ====================

@routine_bp.route('/api/admin/routines', methods=['POST'])
@admin_required
def create_routine(current_user):
    """Yeni rutin oluştur (Admin)"""
    try:
        data = request.get_json()
        
        required = ['title', 'category', 'description', 'dayOfWeek', 'startTime']
        if not all(k in data for k in required):
            return jsonify({'success': False, 'message': 'Eksik alanlar var'}), 400
            
        routine = Routine(
            title=data['title'],
            category=data['category'],
            description=data['description'],
            day_of_week=int(data['dayOfWeek']),
            start_time=data['startTime'],
            end_time=data.get('endTime'),
            location=data.get('location'),
            is_online=data.get('isOnline', False),
            capacity=data.get('capacity', 50),
            image=data.get('image'),
            poster=data.get('poster'),
            photos=data.get('photos', []),
            is_featured=data.get('isFeatured', False),
            is_active=True
        )
        
        db.session.add(routine)
        db.session.flush() # ID alabilmek için
        
        # İçerik bilgisi varsa ekle
        if data.get('content'):
            c_data = data['content']
            content = RoutineContent(
                routine_id=routine.id,
                book_title=c_data.get('bookTitle'),
                book_author=c_data.get('bookAuthor'),
                book_summary=c_data.get('bookSummary'),
                book_cover=c_data.get('bookCover'),
                page_count=c_data.get('pageCount')
            )
            db.session.add(content)
            
        db.session.commit()
        
        return jsonify({
            'success': True,
            'message': 'Rutin başarıyla oluşturuldu',
            'routine': routine.to_dict()
        }), 201
        
    except Exception as e:
        db.session.rollback()
        logger.error(f"❌ create_routine error: {e}")
        return jsonify({'success': False, 'message': 'Rutin oluşturulamadı'}), 500


@routine_bp.route('/api/admin/routines/<int:routine_id>', methods=['PUT'])
@admin_required
def update_routine(current_user, routine_id):
    """Rutin güncelle (Admin)"""
    try:
        routine = Routine.query.get(routine_id)
        if not routine:
            return jsonify({'success': False, 'message': 'Rutin bulunamadı'}), 404
            
        data = request.get_json()
        
        if 'title' in data: routine.title = data['title']
        if 'category' in data: routine.category = data['category']
        if 'description' in data: routine.description = data['description']
        if 'dayOfWeek' in data: routine.day_of_week = int(data['dayOfWeek'])
        if 'startTime' in data: routine.start_time = data['startTime']
        if 'endTime' in data: routine.end_time = data['endTime']
        if 'location' in data: routine.location = data['location']
        if 'isOnline' in data: routine.is_online = data['isOnline']
        if 'capacity' in data: routine.capacity = data['capacity']
        if 'image' in data: routine.image = data['image']
        if 'poster' in data: routine.poster = data['poster']
        if 'photos' in data and isinstance(data['photos'], list): routine.photos = data['photos']
        if 'isFeatured' in data: routine.is_featured = data['isFeatured']
        if 'isActive' in data: routine.is_active = data['isActive']
        
        # İçerik güncelleme
        if 'content' in data:
            c_data = data['content']
            content = RoutineContent.query.filter_by(routine_id=routine.id).first()
            if not content:
                content = RoutineContent(routine_id=routine.id)
                db.session.add(content)
            
            if 'bookTitle' in c_data: content.book_title = c_data['bookTitle']
            if 'bookAuthor' in c_data: content.book_author = c_data['bookAuthor']
            if 'bookSummary' in c_data: content.book_summary = c_data['bookSummary']
            if 'bookCover' in c_data: content.book_cover = c_data['bookCover']
            if 'pageCount' in c_data: content.page_count = c_data['pageCount']
            
        db.session.commit()
        
        return jsonify({
            'success': True,
            'message': 'Rutin güncellendi',
            'routine': routine.to_dict()
        }), 200
        
    except Exception as e:
        db.session.rollback()
        logger.error(f"❌ update_routine error: {e}")
        return jsonify({'success': False, 'message': 'Güncelleme başarısız'}), 500


@routine_bp.route('/api/admin/routines/<int:routine_id>', methods=['DELETE'])
@admin_required
def delete_routine(current_user, routine_id):
    """Rutin sil (Admin)"""
    try:
        routine = Routine.query.get(routine_id)
        if not routine:
            return jsonify({'success': False, 'message': 'Rutin bulunamadı'}), 404
            
        # İlişkili kayıtları sil (sessions, content, participants)
        RoutineSession.query.filter_by(routine_id=routine_id).delete()
        RoutineContent.query.filter_by(routine_id=routine_id).delete()
        RoutineParticipant.query.filter_by(routine_id=routine_id).delete()
        
        db.session.delete(routine)
        db.session.commit()
        
        return jsonify({
            'success': True,
            'message': 'Rutin silindi'
        }), 200
        
    except Exception as e:
        db.session.rollback()
        logger.error(f"❌ delete_routine error: {e}")
        return jsonify({'success': False, 'message': 'Silme işlemi başarısız'}), 500


def _calculate_next_session(routine):
    """Sonraki oturum tarihini hesapla"""
    if routine.day_of_week is None:
        return None
    
    today = date.today()
    days_ahead = routine.day_of_week - today.weekday()
    
    if days_ahead <= 0:  # Bu hafta geçti
        days_ahead += 7
    
    next_date = today + timedelta(days=days_ahead)
    return next_date.isoformat()
