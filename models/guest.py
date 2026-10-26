# -*- coding: utf-8 -*-
from datetime import datetime
from typing import Any, Dict
from backend.extensions import db

class GuestProfile(db.Model):
    """Misafir kullanıcıların hatim bazlı profil bilgilerini saklar"""
    __tablename__ = "guest_profile"
    
    id = db.Column(db.Integer, primary_key=True)
    hatim_id = db.Column(db.String(16), db.ForeignKey("hatim.id"), nullable=False, index=True)
    guest_name = db.Column(db.String(80), nullable=False, index=True)
    browser_fingerprint = db.Column(db.String(64), nullable=True, index=True)  # Opsiyonel: tarayıcı parmak izi
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    last_active = db.Column(db.DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)
    
    __table_args__ = (
        db.Index("ix_guest_hatim_name", "hatim_id", "guest_name"),
        {'extend_existing': True}
    )
    
    def to_dict(self) -> Dict[str, Any]:
        return {
            "id": self.id,
            "hatimId": self.hatim_id,
            "guestName": self.guest_name,
            "createdAt": self.created_at.isoformat(),
            "lastActive": self.last_active.isoformat()
        }
