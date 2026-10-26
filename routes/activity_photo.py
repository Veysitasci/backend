# -*- coding: utf-8 -*-
"""
Activity Photo Routes - Fotoğraf yorumları ve favoriler
"""
from flask import Blueprint, request, jsonify
from backend.extensions import db
from backend.models.event import Activity
from backend.models.event_photo import EventPhotoComment, EventPhotoFavorite
from backend.models.user import User
from backend.utils.decorators import token_required, admin_required
from datetime import datetime
import logging

logger = logging.getLogger(__name__)

# Prefix all activity photo routes with /api
activity_photo_bp = Blueprint('activity_photo_bp', __name__, url_prefix='/api')


# ==================== FOTOĞRAF YORUMLARI ====================

@activity_photo_bp.route('/events/<int:event_id>/photos/<int:photo_index>/comments', methods=['GET'])
@token_required
def get_photo_comments(current_user, event_id, photo_index):
    """Fotoğraf yorumlarını getir"""
    try:
        activity = db.session.get(Activity, event_id)
        if not activity:
            return jsonify({'message': 'Etkinlik bulunamadı'}), 404
        
        if not activity.photos or photo_index >= len(activity.photos):
            return jsonify({'message': 'Fotoğraf bulunamadı'}), 404
        
        comments = EventPhotoComment.query.filter_by(
            event_id=event_id,
            photo_index=photo_index
        ).order_by(EventPhotoComment.created_at.desc()).all()
        
        return jsonify({
            'comments': [comment.to_dict(include_user=True) for comment in comments]
        }), 200
    except Exception as e:
        logger.error(f"HATA (get_photo_comments): {e}")
        import traceback
        logger.error(traceback.format_exc())
        return jsonify({'message': 'Yorumlar yüklenemedi'}), 500


@activity_photo_bp.route('/events/<int:event_id>/photos/<int:photo_index>/comments', methods=['POST'])
@token_required
def create_photo_comment(current_user, event_id, photo_index):
    """Fotoğrafa yorum ekle"""
    try:
        activity = db.session.get(Activity, event_id)
        if not activity:
            return jsonify({'message': 'Etkinlik bulunamadı'}), 404
        
        if not activity.photos or photo_index >= len(activity.photos):
            return jsonify({'message': 'Fotoğraf bulunamadı'}), 404
        
        data = request.get_json()
        content = data.get('content', '').strip()
        
        if not content:
            return jsonify({'message': 'Yorum içeriği boş olamaz'}), 400
        
        comment = EventPhotoComment(
            event_id=event_id,
            user_id=current_user.id,
            photo_index=photo_index,
            content=content
        )
        
        db.session.add(comment)
        db.session.commit()
        
        return jsonify({
            'success': True,
            'message': 'Yorum eklendi',
            'comment': comment.to_dict(include_user=True)
        }), 201
    except Exception as e:
        db.session.rollback()
        logger.error(f"HATA (create_photo_comment): {e}")
        import traceback
        logger.error(traceback.format_exc())
        return jsonify({'message': 'Yorum eklenemedi'}), 500


@activity_photo_bp.route('/events/<int:event_id>/photos/<int:photo_index>/comments/<int:comment_id>', methods=['DELETE'])
@token_required
def delete_photo_comment(current_user, event_id, photo_index, comment_id):
    """Fotoğraf yorumunu sil (sadece yorum sahibi veya admin)"""
    try:
        comment = db.session.get(EventPhotoComment, comment_id)
        if not comment:
            return jsonify({'message': 'Yorum bulunamadı'}), 404
        
        if comment.event_id != event_id or comment.photo_index != photo_index:
            return jsonify({'message': 'Yorum bu fotoğrafa ait değil'}), 400
        
        # Yorum sahibi veya admin kontrolü
        if comment.user_id != current_user.id and current_user.role not in ['admin', 'super_admin']:
            return jsonify({'message': 'Bu yorumu silme yetkiniz yok'}), 403
        
        db.session.delete(comment)
        db.session.commit()
        
        return jsonify({
            'success': True,
            'message': 'Yorum silindi'
        }), 200
    except Exception as e:
        db.session.rollback()
        logger.error(f"HATA (delete_photo_comment): {e}")
        import traceback
        logger.error(traceback.format_exc())
        return jsonify({'message': 'Yorum silinemedi'}), 500


# ==================== FOTOĞRAF FAVORİLERİ ====================

@activity_photo_bp.route('/events/<int:event_id>/photos/<int:photo_index>/favorite', methods=['POST'])
@token_required
def add_photo_favorite(current_user, event_id, photo_index):
    """Fotoğrafı favorilere ekle"""
    try:
        activity = db.session.get(Activity, event_id)
        if not activity:
            return jsonify({'message': 'Etkinlik bulunamadı'}), 404
        
        if not activity.photos or photo_index >= len(activity.photos):
            return jsonify({'message': 'Fotoğraf bulunamadı'}), 404
        
        # Zaten favoride mi kontrol et
        existing = EventPhotoFavorite.query.filter_by(
            event_id=event_id,
            user_id=current_user.id,
            photo_index=photo_index
        ).first()
        
        if existing:
            return jsonify({
                'success': True,
                'message': 'Fotoğraf zaten favorilerde',
                'is_favorite': True
            }), 200
        
        favorite = EventPhotoFavorite(
            event_id=event_id,
            user_id=current_user.id,
            photo_index=photo_index
        )
        
        db.session.add(favorite)
        db.session.commit()
        
        return jsonify({
            'success': True,
            'message': 'Fotoğraf favorilere eklendi',
            'is_favorite': True
        }), 201
    except Exception as e:
        db.session.rollback()
        logger.error(f"HATA (add_photo_favorite): {e}")
        import traceback
        logger.error(traceback.format_exc())
        return jsonify({'message': 'Favorilere eklenemedi'}), 500


@activity_photo_bp.route('/events/<int:event_id>/photos/<int:photo_index>/favorite', methods=['DELETE'])
@token_required
def remove_photo_favorite(current_user, event_id, photo_index):
    """Fotoğrafı favorilerden çıkar"""
    try:
        favorite = EventPhotoFavorite.query.filter_by(
            event_id=event_id,
            user_id=current_user.id,
            photo_index=photo_index
        ).first()
        
        if not favorite:
            return jsonify({
                'success': True,
                'message': 'Fotoğraf zaten favorilerde değil',
                'is_favorite': False
            }), 200
        
        db.session.delete(favorite)
        db.session.commit()
        
        return jsonify({
            'success': True,
            'message': 'Fotoğraf favorilerden çıkarıldı',
            'is_favorite': False
        }), 200
    except Exception as e:
        db.session.rollback()
        logger.error(f"HATA (remove_photo_favorite): {e}")
        import traceback
        logger.error(traceback.format_exc())
        return jsonify({'message': 'Favorilerden çıkarılamadı'}), 500


@activity_photo_bp.route('/events/<int:event_id>/photos/<int:photo_index>/favorite', methods=['GET'])
@token_required
def check_photo_favorite(current_user, event_id, photo_index):
    """Fotoğraf favorilerde mi kontrol et"""
    try:
        favorite = EventPhotoFavorite.query.filter_by(
            event_id=event_id,
            user_id=current_user.id,
            photo_index=photo_index
        ).first()
        
        return jsonify({
            'is_favorite': favorite is not None
        }), 200
    except Exception as e:
        logger.error(f"HATA (check_photo_favorite): {e}")
        return jsonify({'message': 'Kontrol edilemedi'}), 500


@activity_photo_bp.route('/user/favorite-photos', methods=['GET'])
@token_required
def get_user_favorite_photos(current_user):
    """Kullanıcının favori fotoğraflarını getir"""
    try:
        favorites = EventPhotoFavorite.query.filter_by(
            user_id=current_user.id
        ).order_by(EventPhotoFavorite.created_at.desc()).all()
        
        # Fotoğrafları event_id ve photo_index'e göre grupla
        photo_data = []
        for fav in favorites:
            activity = db.session.get(Activity, fav.event_id)
            if activity and activity.photos and fav.photo_index < len(activity.photos):
                photo_data.append({
                    'event_id': fav.event_id,
                    'eventId': fav.event_id,
                    'event_title': activity.title,
                    'eventTitle': activity.title,
                    'photo_index': fav.photo_index,
                    'photoIndex': fav.photo_index,
                    'photo_url': activity.photos[fav.photo_index],
                    'photoUrl': activity.photos[fav.photo_index],
                    'created_at': fav.created_at.isoformat() if fav.created_at else None,
                    'createdAt': fav.created_at.isoformat() if fav.created_at else None,
                })
        
        return jsonify({
            'photos': photo_data
        }), 200
    except Exception as e:
        logger.error(f"HATA (get_user_favorite_photos): {e}")
        import traceback
        logger.error(traceback.format_exc())
        return jsonify({'message': 'Favori fotoğraflar yüklenemedi'}), 500

