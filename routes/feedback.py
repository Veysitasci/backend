# -*- coding: utf-8 -*-
"""
Feedback and Bug Report Routes
"""
from flask import Blueprint, request, jsonify
from backend.extensions import db
from backend.models.feedback import Feedback, BugReport
from backend.models.user import User
from backend.utils.decorators import token_required, admin_required, super_admin_required
from backend.services.email_service import send_notification_email, send_email_via_smtp
from backend.services.notification_service import send_push_notification
from backend.utils.gamification import award_quran_points, award_badge
from datetime import datetime
import logging
import base64
import json

logger = logging.getLogger(__name__)

feedback_bp = Blueprint('feedback_bp', __name__, url_prefix='/api')


@feedback_bp.route('/feedback', methods=['POST'])
@feedback_bp.route('/contact', methods=['POST'])
def submit_feedback():
    """
    Geri bildirim gönder
    Body: {
        name: string (giriş yapmamışsa),
        email: string (giriş yapmamışsa),
        subject: string (opsiyonel),
        message: string (zorunlu),
        feedback_type: string (general, feature_request, complaint, other)
    }
    """
    try:
        data = request.get_json()
        
        # Token varsa kullanıcı bilgilerini al
        user_id = None
        name = data.get('name', '')
        email = data.get('email', '')
        
        # Token kontrolü
        auth_header = request.headers.get('Authorization')
        if auth_header and auth_header.startswith('Bearer '):
            try:
                from backend.utils.decorators import verify_token
                token = auth_header.split(' ')[1]
                user_data = verify_token(token)
                if user_data:
                    user_id = user_data.get('user_id')
                    user = User.query.get(user_id)
                    if user:
                        name = user.full_name or user.username
                        email = user.email
            except Exception as e:
                logger.debug(f"Token validation failed (optional for feedback): {e}")
        
        # Validasyon
        if not email:
            return jsonify({'success': False, 'message': 'E-posta adresi gereklidir'}), 400
        
        if not name:
            return jsonify({'success': False, 'message': 'İsim gereklidir'}), 400
        
        if not data.get('message'):
            return jsonify({'success': False, 'message': 'Mesaj gereklidir'}), 400
        
        # Kaynak istemciyi header'dan al
        source = request.headers.get('X-App-Client')

        # Feedback oluştur
        feedback = Feedback(
            user_id=user_id,
            name=name,
            email=email,
            source=source,
            subject=data.get('subject'),
            message=data.get('message'),
            feedback_type=data.get('feedback_type', 'general'),
            status='pending',
            priority='normal'
        )
        
        db.session.add(feedback)
        db.session.commit()
        
        logger.info(f"Feedback submitted: {feedback.id} from {email} [{source or 'unknown'}]")
        
        return jsonify({
            'success': True,
            'message': 'Geri bildiriminiz alındı. Teşekkür ederiz!',
            'feedback_id': feedback.id
        }), 201
        
    except Exception as e:
        logger.error(f"Feedback submission error: {e}")
        db.session.rollback()
        return jsonify({'success': False, 'message': 'Geri bildirim gönderilemedi'}), 500


@feedback_bp.route('/bug-report', methods=['POST'])
def submit_bug_report():
    """
    Hata raporu gönder
    Body: {
        name: string (giriş yapmamışsa),
        email: string (giriş yapmamışsa),
        title: string (zorunlu),
        description: string (zorunlu),
        steps_to_reproduce: string (opsiyonel),
        expected_behavior: string (opsiyonel),
        actual_behavior: string (opsiyonel),
        screenshot: string (base64, opsiyonel),
        error_log: string (opsiyonel),
        error_file: string (base64, opsiyonel),
        device_info: string (opsiyonel),
        app_version: string (opsiyonel),
        os_version: string (opsiyonel)
    }
    """
    try:
        data = request.get_json()
        
        # Token varsa kullanıcı bilgilerini al
        user_id = None
        name = data.get('name', '')
        email = data.get('email', '')
        
        # Token kontrolü
        auth_header = request.headers.get('Authorization')
        if auth_header and auth_header.startswith('Bearer '):
            try:
                from backend.utils.decorators import verify_token
                token = auth_header.split(' ')[1]
                user_data = verify_token(token)
                if user_data:
                    user_id = user_data.get('user_id')
                    user = User.query.get(user_id)
                    if user:
                        name = user.full_name or user.username
                        email = user.email
            except Exception as e:
                logger.debug(f"Token validation failed (optional for bug report): {e}")
        
        # Validasyon
        if not email:
            return jsonify({'success': False, 'message': 'E-posta adresi gereklidir'}), 400
        
        if not name:
            return jsonify({'success': False, 'message': 'İsim gereklidir'}), 400
        
        if not data.get('title'):
            return jsonify({'success': False, 'message': 'Başlık gereklidir'}), 400
        
        if not data.get('description'):
            return jsonify({'success': False, 'message': 'Açıklama gereklidir'}), 400
        
        # Kaynak istemciyi header'dan al
        source = request.headers.get('X-App-Client')

        # Bug report oluştur
        bug_report = BugReport(
            user_id=user_id,
            name=name,
            email=email,
            source=source,
            title=data.get('title'),
            description=data.get('description'),
            steps_to_reproduce=data.get('steps_to_reproduce'),
            expected_behavior=data.get('expected_behavior'),
            actual_behavior=data.get('actual_behavior'),
            screenshot=data.get('screenshot'),  # Base64 veya URL
            error_log=data.get('error_log'),
            error_file=data.get('error_file'),  # Base64
            device_info=data.get('device_info'),
            app_version=data.get('app_version'),
            os_version=data.get('os_version'),
            status='pending',
            priority='normal',
            severity='medium'
        )
        
        db.session.add(bug_report)
        db.session.commit()
        
        logger.info(f"Bug report submitted: {bug_report.id} from {email} [{source or 'unknown'}]")
        
        return jsonify({
            'success': True,
            'message': 'Hata raporunuz alındı. Teşekkür ederiz!',
            'bug_report_id': bug_report.id
        }), 201
        
    except Exception as e:
        logger.error(f"Bug report submission error: {e}")
        db.session.rollback()
        return jsonify({'success': False, 'message': 'Hata raporu gönderilemedi'}), 500


# ==================== ADMIN ROUTES ====================

@feedback_bp.route('/admin/messages', methods=['GET'])
@admin_required
def get_messages(current_user):
    """
    Admin: Tüm mesajları getir (feedbacks ve bug reports)
    Query params: type (feedback/bug/all), status, page, limit
    """
    try:
        message_type = request.args.get('type', 'all')  # feedback, bug, all
        status = request.args.get('status')  # pending, in_progress, resolved, etc.
        page = request.args.get('page', 1, type=int)
        limit = request.args.get('limit', 20, type=int)
        
        feedbacks = []
        bug_reports = []
        
        # Feedbacks
        if message_type in ['feedback', 'all']:
            # User tablosu ile join yaparak quran_points'e göre sırala
            query = db.session.query(Feedback).outerjoin(User, Feedback.user_id == User.id)
            if status:
                query = query.filter(Feedback.status == status)
            
            # Önce puan (büyükten küçüğe), sonra tarih (yeniden eskiye)
            query = query.order_by(User.quran_points.desc().nullslast(), Feedback.created_at.desc())
            
            total_feedbacks = query.count()
            feedbacks_list = query.offset((page - 1) * limit).limit(limit).all()
            feedbacks = [f.to_dict() for f in feedbacks_list]
        
        # Bug Reports
        if message_type in ['bug', 'all']:
            # User tablosu ile join yaparak quran_points'e göre sırala
            query = db.session.query(BugReport).outerjoin(User, BugReport.user_id == User.id)
            if status:
                query = query.filter(BugReport.status == status)
            
            # Önce puan (büyükten küçüğe), sonra tarih (yeniden eskiye)
            query = query.order_by(User.quran_points.desc().nullslast(), BugReport.created_at.desc())
            
            total_bugs = query.count()
            bugs_list = query.offset((page - 1) * limit).limit(limit).all()
            bug_reports = [b.to_dict() for b in bugs_list]
        
        # Birleştir ve sırala (Eğer 'all' seçilmişse her iki listenin karışımı için de puan bazlı sırala)
        all_messages = []
        if message_type == 'all':
            all_messages = [
                {**f, 'message_type': 'feedback'} for f in feedbacks
            ] + [
                {**b, 'message_type': 'bug'} for b in bug_reports
            ]
            # Liste içi sıralama (puan bazlı)
            all_messages.sort(key=lambda x: (x.get('user_points', 0), x.get('created_at', '')), reverse=True)
        elif message_type == 'feedback':
            all_messages = [{**f, 'message_type': 'feedback'} for f in feedbacks]
        elif message_type == 'bug':
            all_messages = [{**b, 'message_type': 'bug'} for b in bug_reports]
        
        return jsonify({
            'success': True,
            'messages': all_messages,
            'pagination': {
                'page': page,
                'limit': limit,
                'total': len(all_messages)
            }
        }), 200
        
    except Exception as e:
        logger.error(f"Get messages error: {e}")
        return jsonify({'success': False, 'message': 'Mesajlar yüklenemedi'}), 500


@feedback_bp.route('/admin/messages/<int:message_id>/respond', methods=['POST'])
@admin_required
def respond_to_message(current_user, message_id):
    """
    Admin: Mesaja cevap yaz (anlık veya planlanmış)
    Body: {
        message_type: string (feedback/bug),
        response: string (cevap metni),
        send_immediately: boolean (true: anlık, false: planlanmış),
        scheduled_at: string (ISO format, send_immediately=false ise)
    }
    """
    try:
        data = request.get_json()
        message_type = data.get('message_type')  # feedback or bug
        response = data.get('response')
        send_immediately = data.get('send_immediately', True)
        scheduled_at = data.get('scheduled_at')
        
        if not response:
            return jsonify({'success': False, 'message': 'Cevap metni gereklidir'}), 400
        
        if message_type == 'feedback':
            message = Feedback.query.get(message_id)
            if not message:
                return jsonify({'success': False, 'message': 'Mesaj bulunamadı'}), 404
        elif message_type == 'bug':
            message = BugReport.query.get(message_id)
            if not message:
                return jsonify({'success': False, 'message': 'Mesaj bulunamadı'}), 404
        else:
            return jsonify({'success': False, 'message': 'Geçersiz mesaj tipi'}), 400
        
        if send_immediately:
            # Anlık gönderim
            message.admin_response = response
            message.responded_by = current_user.id
            message.responded_at = datetime.utcnow()
            message.status = 'resolved' if message_type == 'feedback' else 'fixed'
            message.scheduled_response = None
            message.scheduled_at = None
            
            # RSS feed'e ekle (kullanıcıya bildirim için)
            # TODO: RSS feed'e ekleme işlemi
            
        else:
            # Planlanmış gönderim
            if not scheduled_at:
                return jsonify({'success': False, 'message': 'Planlanmış gönderim için tarih gereklidir'}), 400
            
            try:
                scheduled_datetime = datetime.fromisoformat(scheduled_at.replace('Z', '+00:00'))
            except:
                return jsonify({'success': False, 'message': 'Geçersiz tarih formatı'}), 400
            
            message.scheduled_response = response
            message.scheduled_at = scheduled_datetime
            # Anlık cevap yok, sadece planlanmış
        
        db.session.commit()
        
        # Puan ve Rozet Sistemi (Eğer anlık yanıt ise ve onaylanmışsa)
        if send_immediately and message.user_id:
            user = db.session.get(User, message.user_id)
            if user:
                if message_type == 'bug':
                    award_quran_points(user, 500, db)
                    award_badge(user, 'bug_hunter', db)
                else:
                    award_quran_points(user, 200, db)
                    award_badge(user, 'community_helper', db)
                db.session.commit()
        
        # Bildirim gönder (Eğer anlık cevap ise)
        if send_immediately:
            try:
                from backend.services.email_service import get_unsubscribe_url
                from backend.services.email_templates import email_paragraph, email_quote_box, render_email_layout
                from backend.services.mail_brand import brand_for_client, use_brand

                # Yanıtı yönetici yazar; marka, mesajın geldiği üründür
                brand = brand_for_client(message.source)

                email_subject = f"{brand.name}: Geri bildiriminize yanıt verildi"
                with use_brand(brand):
                    email_content = render_email_layout(
                        title="Geri bildiriminize yanıt verildi",
                        preheader="Yönetim ekibimiz gönderdiğiniz mesaja yanıt verdi.",
                        badge="Destek",
                        badge_tone="brand",
                        body_blocks=[
                            email_paragraph(f"Merhaba {message.name},"),
                            email_paragraph("Gönderdiğiniz mesaj incelendi ve yönetim ekibimiz tarafından yanıtlandı."),
                            email_quote_box(response, label="Yönetici yanıtı"),
                        ],
                        footer_note="Başka bir sorunuz olursa uygulama üzerinden bizimle tekrar iletişime geçebilirsiniz.",
                        support_email="destek@dolunaydigital.com",
                        unsubscribe_url=get_unsubscribe_url(message.user_id) if message.user_id else None,
                    )
                
                if message.user_id:
                    # Kayıtlı kullanıcı ise bildirim tercihlerine göre gönder
                    with use_brand(brand):
                        send_notification_email(message.user_id, email_subject, email_content)
                    
                    # Push Notification gönderimi (Sadece kayıtlı kullanıcılara)
                    push_title = "Geri Bildirim Yanıtı"
                    push_body = f"Yöneticimiz mesajınıza cevap verdi: {response[:50]}..."
                    send_push_notification(message.user_id, push_title, push_body, data={"type": "feedback_response", "id": message_id})
                    logger.info(f"Notifications sent to registered user {message.user_id}")
                elif message.email:
                    # Misafir kullanıcı ise direkt email adresine gönder
                    with use_brand(brand):
                        send_email_via_smtp(message.email, email_subject, email_content)
                    logger.info(f"Notification email sent to guest: {message.email}")
            except Exception as e:
                logger.error(f"Notification sending error: {e}")

        logger.info(f"Admin {current_user.id} responded to {message_type} {message_id}")
        
        return jsonify({
            'success': True,
            'message': 'Cevap kaydedildi' + (' ve gönderildi' if send_immediately else ' (planlandı)')
        }), 200
        
    except Exception as e:
        logger.error(f"Respond to message error: {e}")
        db.session.rollback()
        return jsonify({'success': False, 'message': 'Cevap kaydedilemedi'}), 500


@feedback_bp.route('/admin/messages/<int:message_id>/status', methods=['PUT'])
@admin_required
def update_message_status(current_user, message_id):
    """
    Admin: Mesaj durumunu güncelle
    Body: {
        message_type: string (feedback/bug),
        status: string (pending, in_progress, resolved, closed, etc.)
    }
    """
    try:
        data = request.get_json()
        message_type = data.get('message_type')
        new_status = data.get('status')
        
        if message_type == 'feedback':
            message = Feedback.query.get(message_id)
        elif message_type == 'bug':
            message = BugReport.query.get(message_id)
        else:
            return jsonify({'success': False, 'message': 'Geçersiz mesaj tipi'}), 400
        
        if not message:
            return jsonify({'success': False, 'message': 'Mesaj bulunamadı'}), 404
        
        message.status = new_status
        db.session.commit()
        
        # Puan ve Rozet Sistemi (Onaylanma durumunda)
        if new_status in ['resolved', 'fixed'] and message.user_id:
            user = db.session.get(User, message.user_id)
            if user:
                if message_type == 'bug':
                    award_quran_points(user, 500, db)
                    award_badge(user, 'bug_hunter', db)
                else:
                    award_quran_points(user, 200, db)
                    award_badge(user, 'community_helper', db)
                db.session.commit()
        
        return jsonify({'success': True, 'message': 'Durum güncellendi'}), 200
        
    except Exception as e:
        logger.error(f"Update message status error: {e}")
        db.session.rollback()
        return jsonify({'success': False, 'message': 'Durum güncellenemedi'}), 500

        return jsonify({'success': False, 'message': 'Durum güncellenemedi'}), 500


@feedback_bp.route('/admin/messages/<int:message_id>', methods=['DELETE'])
@admin_required
def delete_message(current_user, message_id):
    """
    Admin: Mesajı sil
    Query params: type (feedback/bug)
    """
    try:
        message_type = request.args.get('type')
        
        if message_type == 'feedback':
            message = Feedback.query.get(message_id)
        elif message_type == 'bug':
            message = BugReport.query.get(message_id)
        else:
            return jsonify({'success': False, 'message': 'Geçersiz mesaj tipi'}), 400
            
        if not message:
            return jsonify({'success': False, 'message': 'Mesaj bulunamadı'}), 404
            
        db.session.delete(message)
        db.session.commit()
        
        return jsonify({'success': True, 'message': 'Mesaj silindi'}), 200
        
    except Exception as e:
        logger.error(f"Delete message error: {e}")
        db.session.rollback()
        return jsonify({'success': False, 'message': 'Mesaj silinemedi'}), 500
