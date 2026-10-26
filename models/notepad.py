# -*- coding: utf-8 -*-
from backend.extensions import db
from datetime import datetime

class UserNote(db.Model):
    """User personal notes synced from the mobile app"""
    __tablename__ = "user_notes"
    __table_args__ = {'extend_existing': True}
    
    id = db.Column(db.String(50), primary_key=True) # UUID from frontend
    user_id = db.Column(db.Integer, db.ForeignKey('user.id'), nullable=False, index=True)
    
    # We store the raw JSON exactly as the frontend sends it to maintain compatibility
    note_data = db.Column(db.JSON, nullable=False)
    
    # Timestamps from frontend
    updated_at = db.Column(db.BigInteger, nullable=False)
    
    # Server sync timestamp
    synced_at = db.Column(db.DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)

    def to_dict(self):
        return {
            'id': self.id,
            'user_id': self.user_id,
            'note_data': self.note_data,
            'updated_at': self.updated_at,
            'synced_at': self.synced_at.isoformat() if self.synced_at else None
        }

    def __repr__(self):
        return f'<UserNote {self.id} for user {self.user_id}>'
