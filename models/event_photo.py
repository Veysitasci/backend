# -*- coding: utf-8 -*-
"""
Event Photo Models - Fotoğraf yorumları ve favoriler
"""
from datetime import datetime
from backend.extensions import db


class EventPhotoComment(db.Model):
    """Etkinlik fotoğrafı yorumları"""
    __tablename__ = 'event_photo_comments'
    __table_args__ = {'extend_existing': True}
    
    id = db.Column(db.Integer, primary_key=True)
    event_id = db.Column(db.Integer, db.ForeignKey('events.id'), nullable=False, index=True)
    user_id = db.Column(db.Integer, db.ForeignKey('user.id'), nullable=False, index=True)
    photo_index = db.Column(db.Integer, nullable=False)  # Photos array'indeki index
    content = db.Column(db.Text, nullable=False)
    
    # Timestamps
    created_at = db.Column(db.DateTime, default=datetime.utcnow, nullable=False, index=True)
    updated_at = db.Column(db.DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)
    
    def to_dict(self, include_user=False):
        """Dict'e çevir"""
        data = {
            'id': self.id,
            'event_id': self.event_id,
            'eventId': self.event_id,
            'user_id': self.user_id,
            'userId': self.user_id,
            'photo_index': self.photo_index,
            'photoIndex': self.photo_index,
            'content': self.content,
            'created_at': self.created_at.isoformat() if self.created_at else None,
            'createdAt': self.created_at.isoformat() if self.created_at else None,
            'updated_at': self.updated_at.isoformat() if self.updated_at else None,
            'updatedAt': self.updated_at.isoformat() if self.updated_at else None,
        }
        
        if include_user:
            from backend.models.user import User
            user = db.session.get(User, self.user_id)
            if user:
                data['user'] = {
                    'id': user.id,
                    'username': user.username,
                    'profileImage': user.profile_image,
                    'name': user.name or user.full_name,
                }
        
        return data
    
    def __repr__(self):
        return f'<EventPhotoComment {self.id}: Event {self.event_id}, Photo {self.photo_index}>'


class EventPhotoFavorite(db.Model):
    """Etkinlik fotoğrafı favorileri"""
    __tablename__ = 'event_photo_favorites'
    __table_args__ = {'extend_existing': True}
    
    id = db.Column(db.Integer, primary_key=True)
    event_id = db.Column(db.Integer, db.ForeignKey('events.id'), nullable=False, index=True)
    user_id = db.Column(db.Integer, db.ForeignKey('user.id'), nullable=False, index=True)
    photo_index = db.Column(db.Integer, nullable=False)  # Photos array'indeki index
    
    # Timestamps
    created_at = db.Column(db.DateTime, default=datetime.utcnow, nullable=False, index=True)
    
    __table_args__ = (
        db.UniqueConstraint('event_id', 'user_id', 'photo_index', name='unique_photo_favorite'),
    )
    
    def to_dict(self):
        """Dict'e çevir"""
        return {
            'id': self.id,
            'event_id': self.event_id,
            'eventId': self.event_id,
            'user_id': self.user_id,
            'userId': self.user_id,
            'photo_index': self.photo_index,
            'photoIndex': self.photo_index,
            'created_at': self.created_at.isoformat() if self.created_at else None,
            'createdAt': self.created_at.isoformat() if self.created_at else None,
        }
    
    def __repr__(self):
        return f'<EventPhotoFavorite {self.id}: Event {self.event_id}, User {self.user_id}, Photo {self.photo_index}>'

