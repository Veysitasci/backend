# -*- coding: utf-8 -*-
"""
Admin Routes - Enhanced
İyileştirmeler:
- Better validation and error handling
- Admin log creation for all actions
- Enhanced security checks
"""
from flask import Blueprint, request, jsonify, current_app
from backend.extensions import db
from backend.models.user import User
from backend.models.other import AdminLog, Contact
from backend.models.announcement import Announcement
from backend.models.device import DeviceToken
from backend.utils.decorators import admin_required, super_admin_required, token_required
from backend.services.email_service import send_email_via_smtp, send_mass_incident_email
import os
from datetime import datetime
import logging

logger = logging.getLogger(__name__)

admin_bp = Blueprint('admin_bp', __name__, url_prefix='/api/admin')

# Expo Push Notification SDK kontrolü
try:
    import exponent_server_sdk
    from exponent_server_sdk import (
        PushClient,
        PushMessage,
        PushServerError,
        PushTicketError,
    )
    EXPO_SDK_AVAILABLE = True
except ImportError:
    EXPO_SDK_AVAILABLE = False
    logger.warning("exponent_server_sdk modülü bulunamadı. Push bildirimleri çalışmayacak.")


def log_admin_action(admin_user_id, action, description, target_user_id=None, target_activity_id=None):
    """Admin aksiyonlarını logla"""
    try:
        log_entry = AdminLog(
            admin_user_id=admin_user_id,
            action=action,
            description=description,
            target_user_id=target_user_id,
            target_activity_id=target_activity_id,
            ip_address=request.remote_addr,
            user_agent=request.headers.get('User-Agent', '')[:255]
        )
        db.session.add(log_entry)
        db.session.commit()
        logger.info(f"Admin action logged: {action} by user {admin_user_id}")
    except Exception as e:
        logger.error(f"Failed to log admin action: {e}")


@admin_bp.route('/list-admins', methods=['GET'])
@super_admin_required
def list_admins(current_user):
    """
    Tüm adminleri listele (super_admin only)
    Returns: Liste of admins with their roles
    """
    try:
        # Admin veya super_admin rolüne sahip kullanıcıları getir
        admins = User.query.filter(
            User.role.in_(['admin', 'super_admin'])
        ).order_by(User.role.desc(), User.username).all()
        
        # DEBUG
        logger.info(f"LISTING ADMINS - Count: {len(admins)}")
        
        return jsonify({
            'success': True,
            'admins': [
                {
                    'id': admin.id,
                    'username': admin.username,
                    'email': admin.email,
                    'role': admin.role,
                    'name': getattr(admin, 'full_name', getattr(admin, 'username', 'Unknown')),
                    'isActive': getattr(admin, 'is_active', True),
                    'lastLogin': admin.last_login_date.isoformat() if getattr(admin, 'last_login_date', None) else None
                }
                for admin in admins
            ],
            'total': len(admins)
        }), 200
        
    except Exception as e:
        logger.error(f"DEBUG - List admins error: {e}")
        return jsonify({'message': 'Admin listesi alınamadı', 'error': str(e)}), 500


@admin_bp.route('/grant-admin', methods=['POST'])
@super_admin_required
def grant_admin(current_user):
    """
    Admin yetkisi ver (sadece super_admin)
    Body: { "username": "targetuser" } or { "userId": 123 } or { "email": "target@example.com" }
    """
    try:
        current_admin_id = getattr(request, 'user_id', None)
        data = request.get_json()
        
        # Username, userId veya email ile kullanıcı bul
        username = data.get('username')
        user_id = data.get('userId')
        email = data.get('email')
        
        if not username and not user_id and not email:
            return jsonify({'message': 'username, userId veya email gerekli'}), 400
        
        # Kullanıcıyı bul
        if user_id:
            user = db.session.get(User, user_id)
        elif username:
            user = User.query.filter_by(username=username).first()
        elif email:
            user = User.query.filter_by(email=email).first()

        if not user:
            return jsonify({'message': 'Kullanıcı bulunamadı'}), 404
        
        # Zaten admin mi kontrol et
        if user.role in ['admin', 'super_admin']:
            return jsonify({'message': f'{user.username} zaten {user.role} yetkisine sahip'}), 400
        
        # Admin yetkisi ver
        old_role = user.role
        user.role = 'admin'
        db.session.commit()
        
        # Admin log kaydet
        log_admin_action(
            admin_user_id=current_admin_id,
            action='grant-admin',
            description=f'Admin yetkisi verildi: {user.username} (eski rol: {old_role})',
            target_user_id=user.id
        )

        logger.info(f"Admin granted to {user.username} by user {current_admin_id}")
        return jsonify({
            'success': True,
            'message': f'{user.username} artık admin yetkisine sahip',
            'user': {
                'id': user.id,
                'username': user.username,
                'email': user.email,
                'role': user.role
            }
        }), 200
        
    except Exception as e:
        db.session.rollback()
        logger.error(f"Grant admin error: {e}")
        return jsonify({'message': 'Admin yetkisi verilemedi', 'error': str(e)}), 500


@admin_bp.route('/revoke-admin', methods=['POST'])
@super_admin_required
def revoke_admin(current_user):
    """
    Admin yetkisini kaldır (sadece super_admin)
    Body: { "username": "targetuser" } or { "userId": 123 } or { "email": "target@example.com" }
    """
    try:
        current_admin_id = getattr(request, 'user_id', None)
        data = request.get_json()
        
        # Username, userId veya email ile kullanıcı bul
        username = data.get('username')
        user_id = data.get('userId')
        email = data.get('email')
        
        if not username and not user_id and not email:
            return jsonify({'message': 'username, userId veya email gerekli'}), 400
        
        # Kullanıcıyı bul
        if user_id:
            user = db.session.get(User, user_id)
        elif username:
            user = User.query.filter_by(username=username).first()
        elif email:
            user = User.query.filter_by(email=email).first()

        if not user:
            return jsonify({'message': 'Kullanıcı bulunamadı'}), 404

        # Kendinin yetkisini kaldıramaz
        if user.id == current_admin_id:
            return jsonify({'message': 'Kendi admin yetkinizi kaldıramazsınız'}), 400
        
        # Super admin yetkisi kaldırılamaz
        if user.role == 'super_admin':
            return jsonify({'message': 'Super admin yetkisi kaldırılamaz'}), 403
        
        # Admin değilse hata dön
        if user.role != 'admin':
            return jsonify({'message': f'{user.username} admin değil (mevcut rol: {user.role})'}), 400

        # Admin yetkisini kaldır
        old_role = user.role
        user.role = 'user'
        db.session.commit()
        
        # Admin log kaydet
        log_admin_action(
            admin_user_id=current_admin_id,
            action='revoke-admin',
            description=f'Admin yetkisi kaldırıldı: {user.username}',
            target_user_id=user.id
        )

        logger.info(f"Admin revoked from {user.username} by user {current_admin_id}")
        return jsonify({
            'success': True,
            'message': f'{user.username} admin yetkisi kaldırıldı',
            'user': {
                'id': user.id,
                'username': user.username,
                'email': user.email,
                'role': user.role
            }
        }), 200
        
    except Exception as e:
        db.session.rollback()
        logger.error(f"Revoke admin error: {e}")
        return jsonify({'message': 'Admin yetkisi kaldırılamadı', 'error': str(e)}), 500


@admin_bp.route('/users', methods=['GET'])
@admin_required
def admin_list_users(current_user):
    """
    Adminler için gelişmiş kullanıcı listesi
    Query params: page, limit, search, role, sort
    """
    try:
        from sqlalchemy import or_, desc, asc
        
        page = request.args.get('page', 1, type=int)
        limit = request.args.get('limit', 20, type=int)
        search = request.args.get('search', '', type=str)
        role = request.args.get('role', 'all', type=str)
        sort_by = request.args.get('sort', 'newest', type=str)
        
        query = User.query
        
        # Search filtresi
        if search:
            search_pattern = f"%{search}%"
            query = query.filter(
                or_(
                    User.username.ilike(search_pattern),
                    User.email.ilike(search_pattern),
                    User.first_name.ilike(search_pattern),
                    User.last_name.ilike(search_pattern)
                )
            )
            
        # Role filtresi
        if role == 'admin':
            query = query.filter(User.role.in_(['admin', 'super_admin']))
        elif role == 'user':
            query = query.filter(User.role == 'user')
            
        # Sıralama
        if sort_by == 'oldest':
            query = query.order_by(asc(User.join_date))
        elif sort_by == 'az':
            query = query.order_by(asc(User.username))
        elif sort_by == 'za':
            query = query.order_by(desc(User.username))
        else: # newest
            query = query.order_by(desc(User.join_date))
            
        total = query.count()
        users = query.offset((page - 1) * limit).limit(limit).all()
        
        from backend.models.user import ApiPermission
        users_data = []
        for user in users:
            perm = ApiPermission.query.filter_by(user_id=user.id).first()
            users_data.append({
                'id': user.id,
                'username': user.username,
                'email': user.email,
                'firstName': user.first_name,
                'lastName': user.last_name,
                'fullName': user.full_name,
                'role': user.role,
                'isActive': user.is_active,
                'joinDate': user.join_date.isoformat() if user.join_date else None,
                'lastLoginDate': user.last_login_date.isoformat() if user.last_login_date else None,
                'lastLoginUA': user.last_login_ua,
                'lastLoginIP': user.last_login_ip,
                'registrationSource': user.registration_source,
                'registrationUA': user.registration_ua,
                'registrationIP': user.registration_ip,
                'hasApiKey': bool(user.api_key),
                'rateLimitPerMinute': perm.rate_limit_per_minute if perm else 100,
                'rateLimitPerHour':   perm.rate_limit_per_hour   if perm else 1000,
            })
            
        return jsonify({
            'success': True,
            'users': users_data,
            'total': total,
            'page': page,
            'limit': limit,
            'totalPages': (total + limit - 1) // limit
        }), 200
        
    except Exception as e:
        logger.error(f"Admin list users error: {e}")
        return jsonify({'message': 'Kullanıcılar listelenirken hata oluştu', 'error': str(e)}), 500


@admin_bp.route('/push-notification', methods=['POST'])
@admin_required
def admin_send_push_notification(current_user):
    """
    Tüm kullanıcılara veya belirli bir gruba push bildirimi gönder
    """
    if not EXPO_SDK_AVAILABLE:
        return jsonify({'message': 'Push Notification module is not installed on the server.'}), 501

    data = request.get_json()
    if not data or not data.get('title') or not data.get('message'):
        return jsonify({'message': 'Title ve message alanları zorunludur.'}), 400

    title = data.get('title')
    message = data.get('message')
    target = data.get('target', 'all')  # all, admin, user
    
    # Hedef kitleyi belirle
    try:
        # 1. Kayıtlı kullanıcıların token'larını al
        user_query = User.query.filter(User.push_token.isnot(None), User.push_token != '')
        
        if target == 'admin':
            user_query = user_query.filter(User.role.in_(['admin', 'super_admin']))
        elif target == 'user':
            user_query = user_query.filter(User.role == 'user')
            
        users_with_tokens = user_query.all()
        user_tokens = [u.push_token for u in users_with_tokens]

        # 2. Anonim cihazların token'larını al (sadece hedef 'all' veya 'user' ise)
        # Genelde 'admin' hedefli anonim bildirim olmaz.
        anonymous_tokens = []
        if target in ['all', 'user']:
            anon_query = DeviceToken.query.filter(DeviceToken.is_active == True)
            anonymous_devices = anon_query.all()
            anonymous_tokens = [d.token for d in anonymous_devices]

        # 3. Tüm benzersiz token'ları birleştir
        all_tokens = list(set(user_tokens + anonymous_tokens))
        token_count = len(all_tokens)

        if token_count == 0:
            return jsonify({
                'message': 'Belirtilen hedef kitlede kayıtlı aktif cihaz (push_token) bulunamadı.',
                'success': 0,
                'totalTarget': 0
            }), 200

        messages = []
        for token in all_tokens:
            messages.append(
                PushMessage(
                    to=token,
                    title=title,
                    body=message,
                    data={'type': 'announcement'}
                )
            )

        # Mesajları toplu (batch) olarak veya sırayla gönder
        response_data = []
        success_count = 0
        failure_count = 0
        
        if messages:
            try:
                # Batching ve gönderim
                responses = PushClient().publish_multiple(messages)
                
                for index, response in enumerate(responses):
                    if response.is_success:
                        success_count += 1
                    else:
                        failure_count += 1
                        # Hata mesajı varsa kaydet veya logla
                        try:
                            response.validate_response()
                        except DeviceNotRegisteredError:
                            # Token artık geçersiz, veritabanından temizleyebiliriz
                            pass
                        except Exception:
                            pass
                
                # Başarılı bir şekilde en least bir mesaj gönderildiyse veya sürece başlandıysa veritabanına kaydet
                if success_count > 0 or token_count > 0:
                    new_announcement = Announcement(
                        title=title,
                        content=message,
                        created_by=current_user.id,
                        priority='high',
                        is_active=True,
                        announcement_date=datetime.utcnow()
                    )
                    db.session.add(new_announcement)
                    db.session.commit()
                    logger.info(f"Push notification saved as announcement: {title}")

            except (PushServerError, PushTicketError) as sdk_err:
                logger.error(f"Expo SDK Error: {sdk_err}")
                return jsonify({'message': 'Push servisi hatası', 'error': str(sdk_err)}), 502
            except Exception as send_err:
                logger.error(f"General send error: {send_err}")
                return jsonify({'message': 'Bildirim gönderilirken bir hata oluştu', 'error': str(send_err)}), 500

        return jsonify({
            'message': 'Bildirim gönderim işlemi tamamlandı.',
            'totalTarget': token_count,
            'success': success_count,
            'failed': failure_count
        }), 200

    except Exception as e:
        logger.error(f"Admin send push notification error: {e}")
        return jsonify({'message': 'Bildirim gönderimi sırasında beklenmeyen bir hata oluştu', 'error': str(e)}), 500


@admin_bp.route('/incidents/notify', methods=['POST'])
@super_admin_required
def admin_notify_incident(current_user):
    """
    Sistem genelinde olay (incident) bildirimi gönder
    Body: { "title": "...", "message": "...", "type": "warning|info|error", "sendEmail": true }
    """
    try:
        data = request.get_json()
        title = data.get('title')
        message = data.get('message')
        incident_type = data.get('type', 'info')
        send_email = data.get('sendEmail', False)

        if not title or not message:
            return jsonify({'message': 'Başlık ve mesaj gereklidir'}), 400

        # Log action
        log_admin_action(
            admin_user_id=current_user.id,
            action='incident-notify',
            description=f'Olay bildirimi yayınlandı: {title} ({incident_type})'
        )

        # Email gönderimi talep edildiyse tetikle
        email_result = None
        if send_email:
            email_result = send_mass_incident_email(title, message, incident_type)

        return jsonify({
            'message': 'Olay bildirimi başarıyla yayınlandı',
            'email_status': email_result
        }), 200
        # Örn: send_push_notification(all_users, title, message)
        
        logger.info(f"🚩 [INCIDENT] Notification sent: {title} by {current_user.username}")
        
        return jsonify({
            'success': True,
            'message': 'Bildirim başarıyla gönderildi'
        }), 200

    except Exception as e:
        logger.error(f"Incident notify error: {e}")
        return jsonify({'message': 'Bildirim gönderilemedi', 'error': str(e)}), 500


@admin_bp.route('/init-super-admin', methods=['POST'])
@token_required
def init_super_admin():
    """
    Initialize super admin based on email match
    Sadece SUPER_ADMIN_EMAIL env variable ile eşleşen email sahibi kullanabilir
    """
    try:
        user_id = getattr(request, 'user_id', None)
        user = db.session.get(User, user_id)
        
        if not user:
            return jsonify({'message': 'Kullanıcı bulunamadı'}), 404
        
        # Super admin email kontrolü
        super_admin_email = os.getenv('SUPER_ADMIN_EMAIL', '').strip().lower()
        
        if not super_admin_email:
            logger.warning("SUPER_ADMIN_EMAIL env variable not set")
            return jsonify({'message': 'Super admin yapılandırması bulunamadı'}), 500
        
        if user.email.lower() != super_admin_email:
            logger.warning(f"Unauthorized super admin attempt by {user.email}")
            return jsonify({'message': 'Bu email super admin değil'}), 403

        # Zaten super admin mi?
        if user.role == 'super_admin':
            return jsonify({'message': 'Zaten super admin yetkisine sahipsiniz'}), 200

        # Super admin yetkisi ver
        old_role = user.role
        user.role = 'super_admin'
        db.session.commit()
        
        # Log kaydet
        log_admin_action(
            admin_user_id=user.id,
            action='init-super-admin',
            description=f'Super admin yetkisi verildi (eski rol: {old_role})',
            target_user_id=user.id
        )
        
        logger.info(f"Super admin initialized for {user.username}")
        return jsonify({
            'message': 'Super admin rolü atandı',
            'user': {
                'id': user.id,
                'username': user.username,
                'role': user.role
            }
        }), 200
        
    except Exception as e:
        db.session.rollback()
        logger.error(f"Init super admin error: {e}")
        return jsonify({'message': 'Super admin initialization failed', 'error': str(e)}), 500


@admin_bp.route('/logs', methods=['GET'])
@super_admin_required
def get_admin_logs(current_user):
    """
    Get audit logs (super_admin only)
    Query params: limit (default: 100), page (default: 1)
    """
    try:
        # Pagination
        limit = request.args.get('limit', 100, type=int)
        page = request.args.get('page', 1, type=int)
        
        # Limit kontrolü
        if limit > 500:
            limit = 500
        
        # Query
        logs_query = AdminLog.query.order_by(AdminLog.timestamp.desc())
        
        # Total count
        total = logs_query.count()
        
        # Paginated results
        logs = logs_query.offset((page - 1) * limit).limit(limit).all()
        
        # Admin bilgilerini ekle
        logs_with_admin_info = []
        for log in logs:
            log_dict = log.to_dict()
            
            # Admin bilgisi ekle
            admin = db.session.get(User, log.admin_user_id)
            if admin:
                log_dict['adminUsername'] = admin.username
                log_dict['adminEmail'] = admin.email
            
            # Target user bilgisi ekle
            if log.target_user_id:
                target_user = db.session.get(User, log.target_user_id)
                if target_user:
                    log_dict['targetUsername'] = target_user.username
            
            logs_with_admin_info.append(log_dict)
        
        return jsonify({
            'success': True,
            'logs': logs_with_admin_info,
            'total': total,
            'page': page,
            'limit': limit,
            'totalPages': (total + limit - 1) // limit
        }), 200
        
    except Exception as e:
        logger.error(f"Get admin logs error: {e}")
        return jsonify({'message': 'Audit logları alınamadı', 'error': str(e)}), 500


@admin_bp.route('/logs/<int:log_id>', methods=['GET'])
@super_admin_required
def get_admin_log_detail(current_user, log_id):
    """
    Get single admin log detail
    """
    try:
        log = db.session.get(AdminLog, log_id)
        
        if not log:
            return jsonify({'message': 'Log bulunamadı'}), 404
        
        log_dict = log.to_dict()
        
        # Admin bilgisi
        admin = db.session.get(User, log.admin_user_id)
        if admin:
            log_dict['admin'] = {
                'id': admin.id,
                'username': admin.username,
                'email': admin.email
            }
        
        # Target user bilgisi
        if log.target_user_id:
            target_user = db.session.get(User, log.target_user_id)
            if target_user:
                log_dict['targetUser'] = {
                    'id': target_user.id,
                    'username': target_user.username,
                    'email': target_user.email
                }
        
        return jsonify({
            'success': True,
            **log_dict
        }), 200
        
    except Exception as e:
        logger.error(f"Get admin log detail error: {e}")
        return jsonify({'message': 'Log detayı alınamadı', 'error': str(e)}), 500


@admin_bp.route('/admin-status', methods=['GET'])
@token_required
def get_admin_status():
    """
    Oturum açmış kullanıcının admin yetkisini kontrol et
    Returns: { isAdmin: bool, role: string }
    """
    try:
        user_id = getattr(request, 'user_id', None)
        user = db.session.get(User, user_id)
        
        if not user:
            return jsonify({'message': 'Kullanıcı bulunamadı'}), 404
        
        return jsonify({
            'success': True,
            'isAdmin': user.role in ['admin', 'super_admin'],
            'isSuperAdmin': user.role == 'super_admin',
            'role': user.role
        }), 200
        
    except Exception as e:
        logger.error(f"Get admin status error: {e}")
        return jsonify({'message': 'Admin durumu alınamadı', 'error': str(e)}), 500


@admin_bp.route('/email/test', methods=['POST'])
@admin_required
def test_email(current_user):
    """
    Email yapılandırmasını test et
    Body: { "email": "test@example.com" }
    """
    try:
        data = request.get_json()
        test_email = data.get('email')
        
        if not test_email:
            return jsonify({'message': 'Email gerekli'}), 400
        
        # Email formatı kontrolü
        if '@' not in test_email:
            return jsonify({'message': 'Geçersiz email formatı'}), 400
        
        # Test email gönder
        from backend.services.email_templates import email_key_value_table, email_paragraph, render_email_layout
        from backend.services.mail_brand import current_brand

        sent_at = datetime.utcnow().strftime('%d.%m.%Y %H:%M:%S UTC')
        subject = f"{current_brand().name} e-posta yapılandırma testi"
        html_content = render_email_layout(
            title="E-posta bağlantısı çalışıyor",
            preheader="E-posta gönderim yapılandırması başarıyla doğrulandı.",
            badge="Test",
            badge_tone="brand",
            body_blocks=[
                email_paragraph("Bu bir test e-postasıdır. E-posta gönderim yapılandırmanız sorunsuz çalışıyor."),
                email_key_value_table(
                    [
                        ("Alıcı", test_email),
                        ("Gönderim zamanı", sent_at),
                        ("Durum", "Başarılı"),
                    ],
                    mono_keys={"Alıcı", "Gönderim zamanı"},
                ),
            ],
            footer_note="Bu ileti yönetici panelinden tetiklenen bir sistem testidir.",
        )
        
        if send_email_via_smtp(test_email, subject, html_content):
            logger.info(f"Test email sent to {test_email}")
            return jsonify({
                'success': True,
                'message': f'Test email başarıyla gönderildi: {test_email}'
            }), 200
        else:
            logger.error(f"Failed to send test email to {test_email}")
            return jsonify({
                'success': False,
                'message': 'Test email gönderilemedi. SMTP ayarlarını kontrol edin.'
            }), 500
            
    except Exception as e:
        logger.error(f"Test email error: {e}")
        return jsonify({
            'success': False,
            'message': 'Bir hata oluştu',
            'error': str(e)
        }), 500


@admin_bp.route('/stats', methods=['GET'])
@admin_required
def get_admin_stats(current_user):
    """
    Admin dashboard için genel istatistikler
    """
    try:
        from backend.models.event import Event, EventParticipant
        from backend.models.other import Contact, Gallery
        
        # Kullanıcı istatistikleri
        total_users = User.query.count()
        active_users = User.query.filter_by(is_active=True).count()
        verified_users = User.query.filter_by(is_verified=True).count()
        
        # Admin sayısı
        admins_count = User.query.filter(User.role.in_(['admin', 'super_admin'])).count()
        
        # Etkinlik istatistikleri
        total_events = Event.query.count()
        published_events = Event.query.filter_by(is_published=True).count()
        
        # İletişim mesajları
        total_contacts = Contact.query.count()
        unread_contacts = Contact.query.filter_by(status='new').count()
        
        # Galeri
        total_gallery_items = Gallery.query.count()

        # Bekleyen geri bildirim ve hata raporları
        from backend.models.feedback import Feedback, BugReport
        pending_feedback = Feedback.query.filter_by(status='pending').count()
        pending_bug_reports = BugReport.query.filter_by(status='pending').count()
        pending_messages = pending_feedback + pending_bug_reports
        
        return jsonify({
            'success': True,
            'users': {
                'total': total_users,
                'active': active_users,
                'verified': verified_users,
                'admins': admins_count
            },
            'events': {
                'total': total_events,
                'published': published_events
            },
            'contacts': {
                'total': total_contacts,
                'unread': unread_contacts
            },
            'gallery': {
                'total': total_gallery_items
            },
            'messages': {
                'pending': pending_messages,
                'pending_feedback': pending_feedback,
                'pending_bug_reports': pending_bug_reports
            }
        }), 200
        
    except Exception as e:
        logger.error(f"Get admin stats error: {e}")
        return jsonify({'message': 'İstatistikler alınamadı', 'error': str(e)}), 500


@admin_bp.route('/contact/messages', methods=['GET'])
@admin_required
def get_contact_messages(current_user):
    """
    İletişim mesajlarını listele
    """
    try:
        messages = Contact.query.order_by(Contact.created_at.desc()).all()
        
        return jsonify({
            'success': True,
            'messages': [message.to_dict() for message in messages],
            'total': len(messages)
        }), 200
        
    except Exception as e:
        logger.error(f"Get contact messages error: {e}")
        return jsonify({'message': 'Mesajlar alınamadı', 'error': str(e)}), 500


@admin_bp.route('/contact/messages/<int:message_id>', methods=['DELETE'])
@admin_required
def delete_contact_message(current_user, message_id):
    """
    İletişim mesajını sil
    """
    try:
        message = db.session.get(Contact, message_id)
        
        if not message:
            return jsonify({'message': 'Mesaj bulunamadı'}), 404
            
        db.session.delete(message)
        db.session.commit()
        
        # Log action
        log_admin_action(
            admin_user_id=current_user.id,
            action='delete-contact-message',
            description=f'İletişim mesajı silindi: {message.subject} ({message.email})'
        )
        
        return jsonify({
            'success': True,
            'message': 'Mesaj başarıyla silindi'
        }), 200
        
    except Exception as e:
        db.session.rollback()
        logger.error(f"Delete contact message error: {e}")
        return jsonify({'message': 'Mesaj silinemedi', 'error': str(e)}), 500


@admin_bp.route('/update-rate-limit', methods=['POST'])
@admin_required
def admin_update_rate_limit(current_user):
    """
    Kullanıcının API rate limitini güncelle.
    Body: { "userId": 123, "perMinute": 200, "perHour": 2000 }
    0 = sınırsız
    """
    try:
        from backend.models.user import ApiPermission
        data = request.get_json() or {}
        user_id   = data.get('userId')
        per_min   = data.get('perMinute')
        per_hour  = data.get('perHour')

        if user_id is None or per_min is None or per_hour is None:
            return jsonify({'message': 'userId, perMinute ve perHour zorunlu'}), 400
        if not isinstance(per_min, int) or not isinstance(per_hour, int) or per_min < 0 or per_hour < 0:
            return jsonify({'message': 'Limitler 0 veya pozitif tam sayı olmalı (0=sınırsız)'}), 400

        target = User.query.get(user_id)
        if not target:
            return jsonify({'message': 'Kullanıcı bulunamadı'}), 404
        if not target.api_key:
            return jsonify({'message': 'Bu kullanıcının API tokeni yok'}), 400

        perm = ApiPermission.query.filter_by(user_id=user_id).first()
        if not perm:
            perm = ApiPermission(user_id=user_id)
            db.session.add(perm)

        perm.rate_limit_per_minute = per_min
        perm.rate_limit_per_hour   = per_hour
        db.session.commit()

        from backend.utils.notifier import notify_rate_limit_change
        notify_rate_limit_change(target, per_min, per_hour, reason="admin güncellemesi")

        log_admin_action(
            admin_user_id=current_user.id,
            action='update-rate-limit',
            description=f'{target.username} için limit güncellendi: {per_min}/dk, {per_hour}/sa',
            target_user_id=user_id
        )
        return jsonify({
            'success': True,
            'message': f'{target.username} limitleri güncellendi',
            'rateLimitPerMinute': per_min,
            'rateLimitPerHour':   per_hour,
        }), 200

    except Exception as e:
        db.session.rollback()
        logger.error(f'Update rate limit error: {e}')
        return jsonify({'message': 'Limit güncellenemedi', 'error': str(e)}), 500


@admin_bp.route('/ban-user', methods=['POST'])
@admin_required
def admin_ban_user(current_user):
    """
    Kullanıcıyı banla (IP ve E-posta)
    Body: { "userId": 123, "reason": "Spam", "durationDays": 30 }
    """
    try:
        data = request.get_json()
        target_user_id = data.get('userId')
        reason = data.get('reason', 'Kural ihlali')
        duration_days = data.get('durationDays')
        
        if not target_user_id:
            return jsonify({'message': 'userId gerekli'}), 400
            
        target_user = db.session.get(User, target_user_id)
        if not target_user:
            return jsonify({'message': 'Kullanıcı bulunamadı'}), 404
            
        if target_user.role in ['admin', 'super_admin']:
            return jsonify({'message': 'Adminler banlanamaz'}), 403

        # 1. Kullanıcıyı devre dışı bırak
        target_user.is_active = False
        
        # 2. E-posta ban listesine ekle
        from backend.models.user import BannedEmail, BannedIP
        email_ban = BannedEmail.query.filter_by(email_or_domain=target_user.email).first()
        if not email_ban:
            email_ban = BannedEmail(
                email_or_domain=target_user.email,
                reason=reason,
                banned_by=current_user.id
            )
            db.session.add(email_ban)

        # 3. IP ban listesine ekle (Son login IP'si varsa)
        # IP tespiti login loglarından veya request'ten gelebilir. 
        # Gerçek senaryoda kullanıcının son bilinen IP'siniUser modelinde tutmak daha iyidir.
        # Şimdilik varsa admin loglarından veya son bilinen bir yerden alabilirdik.
        # Varsayalım ki target_user.last_ip gibi bir alanımız var (veya admin loglarından bulalım)
        
        # Basitlik için sadece e-posta banı kesin yapıyoruz. 
        # IP banı için kullanıcının ilişkilendirilmiş bir IP'si olmalı.
        
        db.session.commit()
        
        log_admin_action(
            admin_user_id=current_user.id,
            action='ban-user',
            description=f'Kullanıcı banlandı: {target_user.username} (Neden: {reason})',
            target_user_id=target_user.id
        )
        
        return jsonify({
            'success': True,
            'message': f'{target_user.username} başarıyla banlandı'
        }), 200
        
    except Exception as e:
        db.session.rollback()
        logger.error(f"Ban user error: {e}")
        return jsonify({'message': 'Ban işlemi başarısız', 'error': str(e)}), 500


@admin_bp.route('/unban-user', methods=['POST'])
@admin_required
def admin_unban_user(current_user):
    """
    Kullanıcının banını kaldır
    Body: { "userId": 123 }
    """
    try:
        data = request.get_json()
        target_user_id = data.get('userId')
        
        if not target_user_id:
            return jsonify({'message': 'userId gerekli'}), 400
            
        target_user = db.session.get(User, target_user_id)
        if not target_user:
            return jsonify({'message': 'Kullanıcı bulunamadı'}), 404

        # 1. Kullanıcıyı aktif yap
        target_user.is_active = True
        
        # 2. E-posta ban listesinden sil
        from backend.models.user import BannedEmail
        BannedEmail.query.filter_by(email_or_domain=target_user.email).delete()

        db.session.commit()
        
        log_admin_action(
            admin_user_id=current_user.id,
            action='unban-user',
            description=f'Kullanıcının banı kaldırıldı: {target_user.username}',
            target_user_id=target_user.id
        )
        
        return jsonify({
            'success': True,
            'message': f'{target_user.username} banı başarıyla kaldırıldı'
        }), 200
        
    except Exception as e:
        db.session.rollback()
        logger.error(f"Unban user error: {e}")
        return jsonify({'message': 'Ban kaldırma işlemi başarısız', 'error': str(e)}), 500


@admin_bp.route('/unban-ip', methods=['POST'])
@admin_required
def admin_unban_ip(current_user):
    """
    Belirli bir IP adresinin banını kaldır
    Body: { "ipAddress": "1.2.3.4" }
    """
    try:
        data = request.get_json()
        ip_address = data.get('ipAddress')
        
        if not ip_address:
            return jsonify({'message': 'ipAddress gerekli'}), 400
            
        from backend.models.user import BannedIP
        BannedIP.query.filter_by(ip_address=ip_address).delete()
        db.session.commit()
        
        log_admin_action(
            admin_user_id=current_user.id,
            action='unban-ip',
            description=f'IP banı kaldırıldı: {ip_address}'
        )
        
        return jsonify({'message': f'IP {ip_address} banı başarıyla kaldırıldı'}), 200
        
    except Exception as e:
        db.session.rollback()
        logger.error(f"Unban IP error: {e}")
        return jsonify({'message': 'IP ban kaldırma işlemi başarısız', 'error': str(e)}), 500


@admin_bp.route('/check-bot/<int:user_id>', methods=['GET'])
@admin_required
def admin_check_bot(current_user, user_id):
    """
    Kullanıcının bot olma ihtimalini hesapla (Bot Score)
    """
    try:
        user = db.session.get(User, user_id)
        if not user:
            return jsonify({'message': 'Kullanıcı bulunamadı'}), 404
            
        score = 0
        checks = []
        
        # 1. Profil resmi kontrolü
        if user.profile_image:
            score += 25
            checks.append({"name": "Profil Resmi", "status": "Var", "points": 25})
        else:
            checks.append({"name": "Profil Resmi", "status": "Yok", "points": 0})
            
        # 2. Bio kontrolü
        if user.bio and len(user.bio) > 10:
            score += 20
            checks.append({"name": "Biyografi", "status": "Dolu", "points": 20})
        else:
            checks.append({"name": "Biyografi", "status": "Boş veya Çok Kısa", "points": 0})
            
        # 3. E-posta kontrolü (Domain güvenilirliği)
        domain = user.email.split('@')[-1]
        common_domains = ['gmail.com', 'outlook.com', 'hotmail.com', 'yahoo.com', 'icloud.com']
        if domain in common_domains:
            score += 20
            checks.append({"name": "E-posta Sağlayıcı", "status": "Güvenilir", "points": 20})
        else:
            checks.append({"name": "E-posta Sağlayıcı", "status": "Bilinmeyen/Özel", "points": 5})

        # 4. Aktivite kontrolü
        from backend.models.user import UserStats
        stats = UserStats.query.filter_by(user_id=user.id).first()
        if user.total_reads > 0:
            score += 25
            checks.append({"name": "Aktivite", "status": "Kitap Okunmuş", "points": 25})
        else:
            checks.append({"name": "Aktivite", "status": "Hiç yok", "points": 0})

        # 5. Kayıt tarihi (Çok yeniyse şüphe uyandırabilir ama puan vermeyelim)
        days_since_join = (datetime.utcnow() - user.join_date).days
        if days_since_join > 30:
            score += 10
            checks.append({"name": "Hesap Yaşı", "status": "30+ gün", "points": 10})
        
        is_bot = score < 40  # 40 altı bot şüphesi
        
        return jsonify({
            'username': user.username,
            'botScore': score,
            'isBotLikely': is_bot,
            'details': checks,
            'verdict': "Bot Şüphesi Yüksek" if is_bot else "Güvenli Görünüyor"
        }), 200
        
    except Exception as e:
        logger.error(f"Check bot error: {e}")
        return jsonify({'message': 'Bot kontrolü yapılamadı', 'error': str(e)}), 500


@admin_bp.route('/banned-ips', methods=['GET'])
@admin_required
def list_banned_ips(current_user):
    from backend.models.user import BannedIP
    bans = BannedIP.query.all()
    return jsonify([
        {
            'id': b.id,
            'ipAddress': b.ip_address,
            'reason': b.reason,
            'createdAt': b.created_at.isoformat(),
            'expiresAt': b.expires_at.isoformat() if b.expires_at else None
        } for b in bans
    ]), 200

@admin_bp.route('/banned-emails', methods=['GET'])
@admin_required
def list_banned_emails(current_user):
    from backend.models.user import BannedEmail
    bans = BannedEmail.query.all()
    return jsonify([
        {
            'id': b.id,
            'emailOrDomain': b.email_or_domain,
            'isDomain': b.is_domain,
            'reason': b.reason,
            'createdAt': b.created_at.isoformat()
        } for b in bans
    ]), 200
