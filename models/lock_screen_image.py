# -*- coding: utf-8 -*-
"""
Lock Screen Image Model - Kilit ekranı görselleri
"""
from datetime import datetime
from backend.extensions import db


class LockScreenImage(db.Model):
    """Kilit ekranı görselleri modeli"""
    __tablename__ = 'lock_screen_image'
    
    id = db.Column(db.Integer, primary_key=True)
    
    # Görsel bilgileri
    filename = db.Column(db.String(255), nullable=False, unique=True)  # uploads/lock_screens/ içindeki dosya adı
    original_url = db.Column(db.Text)  # Unsplash orijinal URL
    unsplash_id = db.Column(db.String(100))  # Unsplash fotoğraf ID'si
    category = db.Column(db.String(50), default='islamic')  # islamic, nature, mosque, vb.
    
    # Görsel özellikleri
    width = db.Column(db.Integer)
    height = db.Column(db.Integer)
    blur_hash = db.Column(db.String(50))  # Yükleme sırasında gösterilecek blur
    
    # Meta
    photographer = db.Column(db.String(100))  # Fotoğrafçı adı
    photographer_url = db.Column(db.Text)
    
    # Timestamp
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    downloaded_at = db.Column(db.DateTime, default=datetime.utcnow)
    
    # Aktiflik durumu
    is_active = db.Column(db.Boolean, default=True)
    
    def to_dict(self):
        """JSON serialization için"""
        from backend.services.r2_storage import build_public_static_url
        url = build_public_static_url(f'lock_screens/{self.filename}') or f'/uploads/lock_screens/{self.filename}'
        return {
            'id': self.id,
            'filename': self.filename,
            'url': url,
            'original_url': self.original_url,
            'unsplash_id': self.unsplash_id,
            'category': self.category,
            'width': self.width,
            'height': self.height,
            'blur_hash': self.blur_hash,
            'photographer': self.photographer,
            'photographer_url': self.photographer_url,
            'created_at': self.created_at.isoformat() if self.created_at else None,
        }
    
    def __repr__(self):
        return f'<LockScreenImage {self.filename}>'
