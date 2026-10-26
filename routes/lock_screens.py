# -*- coding: utf-8 -*-
"""
Lock Screens Route - Kilit ekranı görselleri endpoint'leri
"""
from flask import Blueprint, request, jsonify

from backend.extensions import db, limiter
from backend.models.lock_screen_image import LockScreenImage
from backend.services.unsplash_service import unsplash_service

lock_screens_bp = Blueprint('lock_screens', __name__)

# Category mapping for backward compatibility with wallpapers endpoint
CATEGORY_MAP = {
    'islamic': 'islamic',
    'nature': 'nature',
    'minimal': 'minimal',
    'mecca': 'islamic',
    'calligraphy': 'islamic',
    'quran': 'islamic',
    'mosque': 'islamic',
    'dark': 'minimal',
    'abstract': 'minimal'
}


@lock_screens_bp.route('/lock-screens', methods=['GET'])
@limiter.limit("30 per minute")
def get_lock_screens():
    """Kayıtlı kilit ekranı görsellerini listele"""
    try:
        # Query parametreleri
        category = request.args.get('category', None)
        limit = request.args.get('limit', 20, type=int)
        offset = request.args.get('offset', 0, type=int)
        
        # Sadece aktif görseller
        query = LockScreenImage.query.filter_by(is_active=True)
        
        # Kategori filtresi
        if category:
            query = query.filter_by(category=category)
        
        # Eğer ilk sayfada ve görsel sayısı az ise (ve Unsplash konfigüre ise) otomatik çek
        total = query.count()
        if total < 10 and offset == 0:
            if unsplash_service.is_configured():
                query_term = f"{category} background" if category else "islamic architecture"
                if category == 'islamic':
                    query_term = "islamic architecture mosque"
                elif category == 'nature':
                    query_term = "nature landscape beautiful"
                elif category == 'minimal':
                    query_term = "minimalist background clean"
                
                try:
                    unsplash_service.fetch_and_save_images(
                        query=query_term,
                        count=15,
                        category=category or 'islamic'
                    )
                    # Query'yi yenile
                    query = LockScreenImage.query.filter_by(is_active=True)
                    if category:
                        query = query.filter_by(category=category)
                except Exception as ex:
                    print(f"[LockScreens Route] Otomatik Unsplash çekimi başarısız: {ex}")

        # Sayfalama
        query = query.order_by(LockScreenImage.downloaded_at.desc())
        total = query.count()
        images = query.offset(offset).limit(limit).all()
        
        return jsonify({
            'images': [img.to_dict() for img in images],
            'total': total,
            'offset': offset,
            'limit': limit
        }), 200
        
    except Exception as e:
        return jsonify({
            'error': str(e),
            'message': 'Görseller listelenirken hata oluştu'
        }), 500


@lock_screens_bp.route('/lock-screens/fetch', methods=['POST'])
@limiter.limit("5 per minute")
def fetch_lock_screens():
    """Unsplash'tan yeni görseller çek ve kaydet"""
    try:
        # Request body
        data = request.get_json() or {}
        query = data.get('query', 'islamic architecture')
        count = data.get('count', 5)
        category = data.get('category', 'islamic')
        
        # Validasyon
        if count < 1 or count > 20:
            return jsonify({
                'error': 'Count must be between 1 and 20'
            }), 400
        
        # Unsplash servisi ile görseller çek
        saved_images = unsplash_service.fetch_and_save_images(
            query=query,
            count=count,
            category=category
        )
        
        return jsonify({
            'message': f'{len(saved_images)} görsel başarıyla çekildi ve kaydedildi',
            'images': [img.to_dict() for img in saved_images],
            'count': len(saved_images)
        }), 200
        
    except ValueError as e:
        return jsonify({
            'error': str(e),
            'message': 'Unsplash API yapılandırılmamış'
        }), 500
    except Exception as e:
        db.session.rollback()
        return jsonify({
            'error': str(e),
            'message': 'Görseller çekilirken hata oluştu'
        }), 500


@lock_screens_bp.route('/lock-screens/<int:image_id>', methods=['DELETE'])
@limiter.limit("10 per minute")
def delete_lock_screen(image_id):
    """Kilit ekranı görselini sil (soft delete)"""
    try:
        image = LockScreenImage.query.get_or_404(image_id)
        
        # Soft delete - is_active False yap
        image.is_active = False
        db.session.commit()
        
        return jsonify({
            'message': 'Görsel başarıyla silindi'
        }), 200
        
    except Exception as e:
        db.session.rollback()
        return jsonify({
            'error': str(e),
            'message': 'Görsel silinirken hata oluştu'
        }), 500


@lock_screens_bp.route('/lock-screens/stats', methods=['GET'])
def get_lock_screens_stats():
    """Kilit ekranı görselleri istatistikleri"""
    try:
        total = LockScreenImage.query.filter_by(is_active=True).count()
        
        # Kategori bazlı sayımlar
        categories = db.session.query(
            LockScreenImage.category,
            db.func.count(LockScreenImage.id)
        ).filter_by(is_active=True).group_by(LockScreenImage.category).all()
        
        category_stats = {cat: count for cat, count in categories}
        
        return jsonify({
            'total': total,
            'by_category': category_stats
        }), 200
        
    except Exception as e:
        return jsonify({
            'error': str(e),
            'message': 'İstatistikler alınamadı'
        }), 500


# ==================== BACKWARD COMPATIBILITY: /wallpapers ====================
# Eski wallpapers endpoint'i lock_screens sistemine yönlendirir

@lock_screens_bp.route('/wallpapers', methods=['GET'])
@limiter.limit("30 per minute")
def get_wallpapers():
    """
    Backward compatibility endpoint for /wallpapers
    Maps to lock_screens with category translation
    """
    try:
        category = request.args.get('category', 'islamic')
        
        # Map old category to new category
        mapped_category = CATEGORY_MAP.get(category, 'islamic')
        
        # Get images from lock_screens
        query = LockScreenImage.query.filter_by(is_active=True)
        query = query.filter_by(category=mapped_category)
        
        # Eğer görsel sayısı az ise (ve Unsplash konfigüre ise) otomatik çek
        total = query.count()
        if total < 10:
            if unsplash_service.is_configured():
                query_term = "islamic architecture mosque"
                if mapped_category == 'nature':
                    query_term = "nature landscape beautiful"
                elif mapped_category == 'minimal':
                    query_term = "minimalist background clean"
                
                try:
                    unsplash_service.fetch_and_save_images(
                        query=query_term,
                        count=15,
                        category=mapped_category
                    )
                    # Query'yi yenile
                    query = LockScreenImage.query.filter_by(is_active=True, category=mapped_category)
                except Exception as ex:
                    print(f"[Wallpapers Route] Otomatik Unsplash çekimi başarısız: {ex}")

        query = query.order_by(LockScreenImage.downloaded_at.desc())
        images = query.limit(12).all()
        
        # Return in old wallpapers format
        return jsonify({
            'images': [img.to_dict()['url'] for img in images],
            'source': 'lock_screens'
        }), 200
        
    except Exception as e:
        return jsonify({
            'images': [],
            'error': str(e),
            'source': 'error'
        }), 500
