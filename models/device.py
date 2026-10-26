# -*- coding: utf-8 -*-
from datetime import datetime
from backend.extensions import db

class DeviceToken(db.Model):
    """Anonim veya giriş yapmış cihazların push token'larını saklar"""
    __tablename__ = 'device_tokens'

    id = db.Column(db.Integer, primary_key=True)    
    token = db.Column(db.String(255), unique=True, nullable=False, index=True)
    user_id = db.Column(db.Integer, db.ForeignKey('user.id'), nullable=True)
    platform = db.Column(db.String(20), nullable=True) # ios, android
    last_seen = db.Column(db.DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)
    is_active = db.Column(db.Boolean, default=True)

    # İlişki (opsiyonel)
    user = db.relationship('User', backref=db.backref('devices', lazy=True))

    def __init__(self, token, user_id=None, platform=None):
        self.token = token
        self.user_id = user_id
        self.platform = platform

    def to_dict(self):
        return {
            'id': self.id,
            'token': self.token,
            'userId': self.user_id,
            'platform': self.platform,
            'lastSeen': self.last_seen.isoformat() if self.last_seen else None,
            'isActive': self.is_active
        }
