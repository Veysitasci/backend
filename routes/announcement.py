from flask import Blueprint, request, jsonify
from backend.extensions import db
from backend.models.announcement import Announcement
from backend.models.user import User
from backend.utils.decorators import token_required, admin_required
from datetime import datetime
from sqlalchemy.orm import joinedload

bp = Blueprint('announcements', __name__)

@bp.route('', methods=['GET'])
def get_announcements():
    try:
        active_only = request.args.get('active', 'true').lower() == 'true'
        limit = request.args.get('limit', type=int, default=50)
        offset = request.args.get('offset', type=int, default=0)

        query = Announcement.query.options(joinedload(Announcement.creator))

        if active_only:
            now = datetime.utcnow()
            query = query.filter(Announcement.is_active.is_(True))
            query = query.filter((Announcement.expiry_date == None) | (Announcement.expiry_date > now))

        # Sort by priority (urgent > high > normal > low) and then date
        announcements = query.order_by(Announcement.announcement_date.desc())\
                             .limit(limit)\
                             .offset(offset)\
                             .all()

        return jsonify({
            'success': True,
            'announcements': [a.to_dict() for a in announcements]
        })

    except Exception as e:
        return jsonify({'success': False, 'message': str(e)}), 500

@bp.route('/<int:id>', methods=['GET'])
def get_announcement(id):
    try:
        announcement = Announcement.query.get_or_404(id)
        return jsonify({
            'success': True,
            'announcement': announcement.to_dict()
        })
    except Exception as e:
        return jsonify({'success': False, 'message': str(e)}), 500

@bp.route('', methods=['POST'])
@admin_required
def create_announcement(current_user):
    try:
        data = request.json
        
        # Validation
        if not all(k in data for k in ['title', 'content']):
            return jsonify({'success': False, 'message': 'Başlık ve içerik zorunludur'}), 400

        announcement = Announcement(
            title=data['title'],
            content=data['content'],
            image=data.get('image'),
            created_by=current_user.id,
            priority=data.get('priority', 'normal'),
            is_active=data.get('is_active', True),
            announcement_date=datetime.fromisoformat(data['announcement_date'].replace('Z', '+00:00')) if data.get('announcement_date') else datetime.utcnow(),
            expiry_date=datetime.fromisoformat(data['expiry_date'].replace('Z', '+00:00')) if data.get('expiry_date') else None
        )

        db.session.add(announcement)
        db.session.commit()

        # Tüm kullanıcılara bildirim gönder
        try:
            send_announcement_notification(announcement.title, data.get('priority', 'normal'))
        except Exception as notif_error:
            print(f"Bildirim gönderme hatası: {notif_error}")

        return jsonify({
            'success': True,
            'message': 'Duyuru oluşturuldu',
            'announcement': announcement.to_dict()
        }), 201

    except Exception as e:
        db.session.rollback()
        return jsonify({'success': False, 'message': str(e)}), 500


def send_announcement_notification(title, priority='normal'):
    """Tüm kullanıcılara duyuru bildirimi gönder"""
    try:
        # Push token'ı olan tüm kullanıcıları al
        users_with_tokens = User.query.filter(User.push_token.isnot(None), User.push_token != '').all()
        
        if not users_with_tokens:
            print("Bildirim gönderilecek kullanıcı bulunamadı")
            return
        
        # Expo push notification API
        import requests
        
        messages = []
        for user in users_with_tokens:
            if user.push_token and user.push_token.startswith('ExponentPushToken'):
                messages.append({
                    "to": user.push_token,
                    "sound": "default",
                    "title": "📢 Yeni Duyuru",
                    "body": title,
                    "data": {
                        "type": "announcement",
                        "priority": priority
                    },
                    "priority": "high",
                    "channelId": "fikir_announcements_v1"
                })
        
        if messages:
            # Expo push notification API'sine gönder
            response = requests.post(
                'https://exp.host/--/api/v2/push/send',
                json=messages,
                headers={
                    'Accept': 'application/json',
                    'Accept-Encoding': 'gzip, deflate',
                    'Content-Type': 'application/json'
                }
            )
            print(f"Bildirim gönderildi: {len(messages)} kullanıcı, response: {response.status_code}")
    except Exception as e:
        print(f"Bildirim gönderme hatası: {e}")

@bp.route('/<int:id>', methods=['PUT'])
@admin_required
def update_announcement(current_user, id):
    try:
        announcement = Announcement.query.get_or_404(id)
        data = request.json

        if 'title' in data:
            announcement.title = data['title']
        if 'content' in data:
            announcement.content = data['content']
        if 'image' in data:
            announcement.image = data['image']
        if 'priority' in data:
            announcement.priority = data['priority']
        if 'is_active' in data:
            announcement.is_active = data['is_active']
        if 'announcement_date' in data and data['announcement_date']:
             announcement.announcement_date = datetime.fromisoformat(data['announcement_date'].replace('Z', '+00:00'))
        if 'expiry_date' in data:
             announcement.expiry_date = datetime.fromisoformat(data['expiry_date'].replace('Z', '+00:00')) if data['expiry_date'] else None

        db.session.commit()

        return jsonify({
            'success': True,
            'message': 'Duyuru güncellendi',
            'announcement': announcement.to_dict()
        })

    except Exception as e:
        db.session.rollback()
        return jsonify({'success': False, 'message': str(e)}), 500

@bp.route('/<int:id>', methods=['DELETE'])
@admin_required
def delete_announcement(current_user, id):
    try:
        announcement = Announcement.query.get_or_404(id)
        db.session.delete(announcement)
        db.session.commit()

        return jsonify({
            'success': True,
            'message': 'Duyuru silindi'
        })

    except Exception as e:
        db.session.rollback()
        return jsonify({'success': False, 'message': str(e)}), 500

@bp.route('/<int:id>/view', methods=['POST'])
def increment_view(id):
    try:
        announcement = Announcement.query.get_or_404(id)
        announcement.view_count += 1
        db.session.commit()
        return jsonify({'success': True, 'views': announcement.view_count})
    except Exception as e:
        return jsonify({'success': False, 'message': str(e)}), 500
