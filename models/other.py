# -*- coding: utf-8 -*-
"""
Additional Models - Fixed with Relationships
Tables: contacts, gallery, admin_logs
"""
from backend.extensions import db
from datetime import datetime

# NOT: User ve Event modellerini import ETMİYORUZ - circular import'u önlemek için
# Relationship'ler string referans olarak tanımlanacak
# Mapper'lar app.py'de configure edilecek


class Contact(db.Model):
    """İletişim mesajları"""
    __tablename__ = "contacts"
    __table_args__ = {'extend_existing': True}

    id = db.Column(db.Integer, primary_key=True)
    
    # Sender Info
    name = db.Column(db.String(255), nullable=False)
    email = db.Column(db.String(255), nullable=False, index=True)
    phone = db.Column(db.String(50), nullable=True)
    
    # Message
    subject = db.Column(db.String(500), nullable=False)
    message = db.Column(db.Text, nullable=False)
    
    # Status
    status = db.Column(db.String(20), default='new')  # new, read, replied, archived
    
    # Reply Info
    is_replied = db.Column(db.Boolean, default=False)
    reply_message = db.Column(db.Text, nullable=True)
    replied_at = db.Column(db.DateTime, nullable=True)
    
    # Timestamps
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    updated_at = db.Column(db.DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)

    def to_dict(self):
        return {
            'id': self.id,
            'name': self.name,
            'email': self.email,
            'phone': self.phone,
            'subject': self.subject,
            'message': self.message,
            'status': self.status,
            'isReplied': self.is_replied,
            'replyMessage': self.reply_message,
            'repliedAt': self.replied_at.isoformat() if self.replied_at else None,
            'createdAt': self.created_at.isoformat() if self.created_at else None,
            'updatedAt': self.updated_at.isoformat() if self.updated_at else None,
        }

    def __repr__(self):
        return f'<Contact {self.id}: {self.name} - {self.subject}>'


class Gallery(db.Model):
    """Galeri resimleri"""
    __tablename__ = "gallery"
    __table_args__ = {'extend_existing': True}

    id = db.Column(db.Integer, primary_key=True)
    
    # Image Info
    title = db.Column(db.String(255), nullable=False)
    description = db.Column(db.Text, nullable=True)
    image_path = db.Column(db.String(500), nullable=False)
    
    # Category
    category = db.Column(db.String(50), default='diğer')
    
    # Relations
    event_id = db.Column(db.Integer, db.ForeignKey('events.id'), nullable=True, index=True)
    uploaded_by = db.Column(db.Integer, db.ForeignKey('user.id'), nullable=True, index=True)
    
    # Status
    is_published = db.Column(db.Boolean, default=True)
    
    # Timestamps
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    updated_at = db.Column(db.DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)

    # ✅ RELATIONSHIP'LER KALDIRILDI - Mapper sorunlarını önlemek için
    # Gerektiğinde manuel query yapılacak:
    # - event = db.session.get(Event, gallery.event_id)
    # - uploader = db.session.get(User, gallery.uploaded_by)

    def to_dict(self):
        return {
            'id': self.id,
            'title': self.title,
            'description': self.description,
            'imagePath': self.image_path,
            'category': self.category,
            'eventId': self.event_id,
            'uploadedBy': self.uploaded_by,
            'isPublished': self.is_published,
            'createdAt': self.created_at.isoformat() if self.created_at else None,
            'updatedAt': self.updated_at.isoformat() if self.updated_at else None,
        }

    def __repr__(self):
        return f'<Gallery {self.id}: {self.title}>'


class AdminLog(db.Model):
    """Admin işlemleri audit log"""
    __tablename__ = "admin_logs"
    __table_args__ = {'extend_existing': True}
    
    id = db.Column(db.Integer, primary_key=True)
    
    # Admin Info
    admin_user_id = db.Column(db.Integer, db.ForeignKey("user.id"), nullable=False, index=True)
    
    # Action
    action = db.Column(db.String(100), nullable=False)
    
    # Target (optional)
    target_user_id = db.Column(db.Integer, db.ForeignKey("user.id"), nullable=True, index=True)
    target_activity_id = db.Column(db.Integer, db.ForeignKey("events.id"), nullable=True, index=True)
    
    # Details
    description = db.Column(db.Text, nullable=True)
    
    # Request Info
    ip_address = db.Column(db.String(45), nullable=True)
    user_agent = db.Column(db.String(255), nullable=True)
    
    # Timestamp
    timestamp = db.Column(db.DateTime, default=datetime.utcnow, index=True)
    
    # ✅ RELATIONSHIP'LER KALDIRILDI - Mapper sorunlarını önlemek için
    # Gerektiğinde manuel query yapılacak:
    # - admin = db.session.get(User, log.admin_user_id)
    # - target_user = db.session.get(User, log.target_user_id)
    # - target_event = db.session.get(Event, log.target_activity_id)
    
    def to_dict(self):
        return {
            'id': self.id,
            'adminUserId': self.admin_user_id,
            'admin_id': self.admin_user_id,
            'action': self.action,
            'targetUserId': self.target_user_id,
            'target_user_id': self.target_user_id,
            'targetActivityId': self.target_activity_id,
            'target_activity_id': self.target_activity_id,
            'description': self.description,
            'ipAddress': self.ip_address,
            'userAgent': self.user_agent,
            'timestamp': self.timestamp.isoformat() if self.timestamp else None
        }

    def __repr__(self):
        return f'<AdminLog {self.id}: {self.action} by user {self.admin_user_id}>'
