# -*- coding: utf-8 -*-
"""
Tasbih Model - Tespih sayıları ve istatistikleri
"""
from datetime import datetime
from backend.extensions import db


class UserTasbih(db.Model):
    """Kullanıcı tespih kayıtları"""
    __tablename__ = 'user_tasbih'
    __table_args__ = {'extend_existing': True}
    
    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey('user.id'), nullable=False, index=True)
    
    # Tespih türü
    tasbih_type = db.Column(db.String(50), nullable=False, index=True)  # 'subhanallah', 'alhamdulillah', etc.
    tasbih_name = db.Column(db.String(100), nullable=False)
    
    # Sayılar
    count = db.Column(db.Integer, default=0)  # Bu oturumdaki sayı
    total_count = db.Column(db.Integer, default=0)  # Toplam sayı (tüm zamanlar)
    target = db.Column(db.Integer, default=33)  # Hedef sayı
    
    # Mod bilgisi
    mode = db.Column(db.String(20), default='normal')  # 'normal' veya 'realistic'
    
    # Timestamps
    session_start = db.Column(db.DateTime, default=datetime.utcnow)
    last_updated = db.Column(db.DateTime, default=datetime.utcnow, onupdate=datetime.utcnow, index=True)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    
    def to_dict(self):
        return {
            'id': self.id,
            'userId': self.user_id,
            'tasbihType': self.tasbih_type,
            'tasbihName': self.tasbih_name,
            'count': self.count,
            'totalCount': self.total_count,
            'target': self.target,
            'mode': self.mode,
            'sessionStart': self.session_start.isoformat() if self.session_start else None,
            'lastUpdated': self.last_updated.isoformat() if self.last_updated else None,
        }
    
    def __repr__(self):
        return f'<UserTasbih user_id={self.user_id} type={self.tasbih_type} count={self.count}>'


class TasbihSession(db.Model):
    """Tespih oturum kayıtları (gerçek tespih modu için)"""
    __tablename__ = 'tasbih_session'
    __table_args__ = {'extend_existing': True}
    
    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey('user.id'), nullable=False, index=True)
    
    # Oturum bilgileri
    tasbih_type = db.Column(db.String(50), nullable=False)
    tasbih_name = db.Column(db.String(100), nullable=False)
    count = db.Column(db.Integer, default=0)
    duration_seconds = db.Column(db.Integer, default=0)  # Oturum süresi (saniye)
    
    # Timestamps
    started_at = db.Column(db.DateTime, default=datetime.utcnow, index=True)
    ended_at = db.Column(db.DateTime, nullable=True)
    
    def to_dict(self):
        return {
            'id': self.id,
            'userId': self.user_id,
            'tasbihType': self.tasbih_type,
            'tasbihName': self.tasbih_name,
            'count': self.count,
            'durationSeconds': self.duration_seconds,
            'startedAt': self.started_at.isoformat() if self.started_at else None,
            'endedAt': self.ended_at.isoformat() if self.ended_at else None,
        }
    
    def __repr__(self):
        return f'<TasbihSession user_id={self.user_id} type={self.tasbih_type} count={self.count}>'

