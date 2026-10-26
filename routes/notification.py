from flask import Blueprint, request, jsonify
from backend.extensions import db
from backend.models.notification import Notification
from backend.utils.decorators import token_required
from datetime import datetime

bp = Blueprint('notifications', __name__)

@bp.route('', methods=['GET'])
@token_required
def get_notifications(current_user):
    """Kullanıcının bildirimlerini getir"""
    try:
        limit = request.args.get('limit', type=int, default=20)
        offset = request.args.get('offset', type=int, default=0)
        
        notifications = Notification.query.filter_by(user_id=current_user.id)\
            .order_by(Notification.created_at.desc())\
            .limit(limit)\
            .offset(offset)\
            .all()
            
        unread_count = Notification.query.filter_by(user_id=current_user.id, is_read=False).count()
        
        return jsonify({
            'success': True,
            'notifications': [n.to_dict() for n in notifications],
            'unread_count': unread_count
        })
    except Exception as e:
        return jsonify({'success': False, 'message': str(e)}), 500

@bp.route('/read-all', methods=['POST'])
@token_required
def read_all_notifications(current_user):
    """Tüm bildirimleri okundu olarak işaretle"""
    try:
        Notification.query.filter_by(user_id=current_user.id, is_read=False).update({'is_read': True})
        db.session.commit()
        return jsonify({'success': True})
    except Exception as e:
        db.session.rollback()
        return jsonify({'success': False, 'message': str(e)}), 500

@bp.route('/<int:id>/read', methods=['POST'])
@token_required
def read_notification(current_user, id):
    """Tek bir bildirimi okundu olarak işaretle"""
    try:
        notif = Notification.query.filter_by(id=id, user_id=current_user.id).first_or_404()
        notif.is_read = True
        db.session.commit()
        return jsonify({'success': True})
    except Exception as e:
        db.session.rollback()
        return jsonify({'success': False, 'message': str(e)}), 500
