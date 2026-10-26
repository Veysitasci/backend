# -*- coding: utf-8 -*-
"""
Event Model - Fixed with Relationships + Legacy Aliases
Düzeltmeler:
- Relationships düzeltildi (backref kullanımı)
- Circular import sorunları çözüldü
- User modeli string referans olarak kullanıldı
- Legacy alan adları için property aliases eklendi (backward compatibility)
- VERİTABANI KOLONLARI: event_date, event_time, created_by, capacity, registered_count
"""
from backend.extensions import db
from datetime import datetime, date
import json

# NOT: User modelini import ETMİYORUZ - circular import'u önlemek için
# Relationship'ler string referans olarak tanımlanacak
# Mapper'lar app.py'de configure edilecek


class Event(db.Model):
    """Etkinlikler tablosu - Veritabanı şemasına göre"""
    __tablename__ = "events"
    __table_args__ = {'extend_existing': True}

    # Primary Key
    id = db.Column(db.Integer, primary_key=True, autoincrement=True)
    
    # Basic Info
    title = db.Column(db.String(255), nullable=False)
    description = db.Column(db.Text, nullable=False)
    
    # Date & Time (VERİTABANI KOLONLARI)
    event_date = db.Column(db.Date, nullable=False, index=True)
    event_time = db.Column(db.String(10), nullable=False)
    
    # Location
    location = db.Column(db.String(255), nullable=False)
    
    # Category - ENUM: 'sohbet', 'seminer', 'etkinlik', 'sosyal', 'kültürel'
    category = db.Column(db.String(50), nullable=False, default='etkinlik')
    
    # Media
    image = db.Column(db.Text, nullable=True)
    poster = db.Column(db.Text, nullable=True)
    photos = db.Column(db.JSON, nullable=True)
    
    # Capacity & Registration (VERİTABANI KOLONLARI)
    capacity = db.Column(db.Integer, default=50)
    registered_count = db.Column(db.Integer, default=0)
    
    # Status Flags
    is_published = db.Column(db.Boolean, default=True)
    is_featured = db.Column(db.Boolean, default=False)
    
    # Creator (VERİTABANI KOLONU)
    created_by = db.Column(db.Integer, db.ForeignKey('user.id'), nullable=True, index=True)
    
    # Reminder Flags
    reminder_24h_sent = db.Column(db.Boolean, default=False)
    reminder_12h_sent = db.Column(db.Boolean, default=False)
    
    # Legacy fields - VERİTABANINDA YOK, KALDIRILDI
    # recurring = db.Column(db.String(100), nullable=True)  # VERİTABANINDA YOK
    # status = db.Column(db.String(20), default='upcoming')  # VERİTABANINDA YOK - event_date'e göre hesaplanacak
    # image_emoji = db.Column(db.String(10), default='📅')  # VERİTABANINDA YOK
    # color = db.Column(db.String(20), default='#16a085')  # VERİTABANINDA YOK
    # cancelled_reason = db.Column(db.Text, nullable=True)  # VERİTABANINDA YOK
    # postponed_reason = db.Column(db.Text, nullable=True)  # VERİTABANINDA YOK
    # original_date = db.Column(db.Date, nullable=True)  # VERİTABANINDA YOK
    
    # Timestamps
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    updated_at = db.Column(db.DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)

    # ✅ Legacy Properties (Backward Compatibility)
    # Eski kodların çalışması için property aliases
    @property
    def date(self):
        """Legacy: event_date alias"""
        return self.event_date

    @date.setter
    def date(self, value):
        self.event_date = value

    @property
    def time(self):
        """Legacy: event_time alias"""
        return self.event_time

    @time.setter
    def time(self, value):
        self.event_time = value

    @property
    def created_by_user_id(self):
        """Legacy: created_by alias"""
        return self.created_by

    @created_by_user_id.setter
    def created_by_user_id(self, value):
        self.created_by = value

    @property
    def max_participants(self):
        """Legacy: capacity alias"""
        return self.capacity

    @max_participants.setter
    def max_participants(self, value):
        self.capacity = value

    @property
    def participants_count(self):
        """Legacy: registered_count alias"""
        return self.registered_count

    @participants_count.setter
    def participants_count(self, value):
        self.registered_count = value

    # ✅ Sequelize-style camelCase Properties
    @property
    def eventDate(self):
        """Sequelize-style: eventDate property"""
        return self.event_date

    @eventDate.setter
    def eventDate(self, value):
        self.event_date = value

    @property
    def eventTime(self):
        """Sequelize-style: eventTime property"""
        return self.event_time

    @eventTime.setter
    def eventTime(self, value):
        self.event_time = value

    @property
    def createdBy(self):
        """Sequelize-style: createdBy property"""
        return self.created_by

    @createdBy.setter
    def createdBy(self, value):
        self.created_by = value

    @property
    def registeredCount(self):
        """Sequelize-style: registeredCount property"""
        return self.registered_count

    @registeredCount.setter
    def registeredCount(self, value):
        self.registered_count = value

    @property
    def isPublished(self):
        """Sequelize-style: isPublished property"""
        return self.is_published

    @isPublished.setter
    def isPublished(self, value):
        self.is_published = value

    @property
    def isFeatured(self):
        """Sequelize-style: isFeatured property"""
        return self.is_featured

    @isFeatured.setter
    def isFeatured(self, value):
        self.is_featured = value

    @property
    def reminder24hSent(self):
        """Sequelize-style: reminder24hSent property"""
        return self.reminder_24h_sent

    @reminder24hSent.setter
    def reminder24hSent(self, value):
        self.reminder_24h_sent = value

    @property
    def reminder12hSent(self):
        """Sequelize-style: reminder12hSent property"""
        return self.reminder_12h_sent

    @reminder12hSent.setter
    def reminder12hSent(self, value):
        self.reminder_12h_sent = value

    # ✅ RELATIONSHIP'LER KALDIRILDI - Mapper sorunlarını önlemek için
    # Gerektiğinde manuel query yapılacak:
    # - creator = db.session.get(User, event.created_by)
    # - participants = EventParticipant.query.filter_by(event_id=event.id).all()
    # Foreign key'ler hala tanımlı, veri bütünlüğü korunuyor

    def _calculate_status(self):
        """Status hesapla - event_date datetime veya date olabilir"""
        event_date_value = self.event_date
        if isinstance(event_date_value, datetime):
            event_date_value = event_date_value.date()
        today = date.today()
        return 'upcoming' if event_date_value >= today else 'past'

    def to_dict(self):
        """Event objesini dictionary'e çevir - hem camelCase hem snake_case"""
        return {
            'id': self.id,
            'title': self.title,
            'description': self.description,
            # Her iki format da döndürülüyor (frontend compatibility)
            'eventDate': self.event_date.strftime('%Y-%m-%d') if self.event_date else None,
            'date': self.event_date.strftime('%Y-%m-%d') if self.event_date else None,
            'eventTime': self.event_time,
            'time': self.event_time,
            'location': self.location,
            'category': self.category,
            'image': self.image,
            'poster': self.poster,
            'photos': self.photos if isinstance(self.photos, list) else [],
            'capacity': self.capacity,
            'max_participants': self.capacity,
            'registeredCount': self.registered_count,
            'participants_count': self.registered_count,
            'isPublished': self.is_published,
            'isFeatured': self.is_featured,
            'createdBy': self.created_by,
            'reminder24hSent': self.reminder_24h_sent,
            'reminder12hSent': self.reminder_12h_sent,
            # Legacy fields kaldırıldı (veritabanında yok)
            # 'recurring': self.recurring,
            # Status hesaplanıyor (veritabanında yok)
            # event_date datetime veya date olabilir, her ikisini de destekle
            'status': self._calculate_status(),
            # 'image_emoji': self.image_emoji,
            # 'imageEmoji': self.image_emoji,
            # 'color': self.color,
            # 'cancelled_reason': self.cancelled_reason,
            # 'cancelledReason': self.cancelled_reason,
            # 'postponed_reason': self.postponed_reason,
            # 'postponedReason': self.postponed_reason,
            # 'original_date': self.original_date.strftime('%Y-%m-%d') if self.original_date else None,
            # 'originalDate': self.original_date.strftime('%Y-%m-%d') if self.original_date else None,
            'created_at': self.created_at.isoformat() if self.created_at else None,
            'createdAt': self.created_at.isoformat() if self.created_at else None,
            'updated_at': self.updated_at.isoformat() if self.updated_at else None,
            'updatedAt': self.updated_at.isoformat() if self.updated_at else None,
        }

    def __repr__(self):
        return f'<Event {self.id}: {self.title}>'


class EventParameter(db.Model):
    """Etkinlik parametreleri - Sequelize yapısına uygun"""
    __tablename__ = "event_parameters"
    __table_args__ = {'extend_existing': True}

    id = db.Column(db.Integer, primary_key=True, autoincrement=True)
    event_id = db.Column(db.Integer, db.ForeignKey("events.id"), nullable=False, index=True)
    name = db.Column(db.String(100), nullable=False)
    value = db.Column(db.Text, nullable=True)
    data_type = db.Column(db.String(20), default='string', nullable=False)
    
    # ✅ Sequelize-style camelCase Properties
    @property
    def eventId(self):
        """Sequelize-style: eventId property"""
        return self.event_id

    @eventId.setter
    def eventId(self, value):
        self.event_id = value

    @property
    def dataType(self):
        """Sequelize-style: dataType property"""
        return self.data_type

    @dataType.setter
    def dataType(self, value):
        self.data_type = value

    # ✅ Relationship - backref zaten Event modelinde tanımlı

    def to_dict(self):
        return {
            'id': self.id,
            'eventId': self.event_id,
            'name': self.name,
            'value': self.value,
            'dataType': self.data_type
        }


class EventParticipant(db.Model):
    """Etkinlik katılımcıları"""
    __tablename__ = "event_participants"

    id = db.Column(db.Integer, primary_key=True)
    event_id = db.Column(db.Integer, db.ForeignKey("events.id"), nullable=False, index=True)
    
    # User or Guest
    user_id = db.Column(db.Integer, db.ForeignKey("user.id"), nullable=True, index=True)
    guest_name = db.Column(db.String(100), nullable=True)
    guest_surname = db.Column(db.String(100), nullable=True)
    guest_password = db.Column(db.String(255), nullable=True)
    
    # Check-in form fields
    guest_faculty = db.Column(db.String(100), nullable=True)
    guest_suggestion = db.Column(db.Text, nullable=True)
    hear_about_us = db.Column(db.String(255), nullable=True)
    
    # Status
    status = db.Column(db.String(20), default='registered')
    
    # Timestamps
    created_at = db.Column(db.DateTime, default=datetime.utcnow, nullable=False)
    registered_at = db.Column(db.DateTime, default=datetime.utcnow)
    
    # Legacy fields
    name = db.Column(db.String(100), nullable=True)
    email = db.Column(db.String(120), nullable=True)
    notified = db.Column(db.Boolean, default=False)
    # removed kolonu veritabanında yok, bu yüzden kaldırıldı
    # removed = db.Column(db.Boolean, default=False)
    # removed_reason = db.Column(db.String(255), nullable=True)
    # removed_by = db.Column(db.Integer, db.ForeignKey("user.id"), nullable=True)
    # removed_at = db.Column(db.DateTime, nullable=True)

    # ✅ Legacy Property
    @property
    def activity_id(self):
        """Legacy: event_id alias"""
        return self.event_id

    @activity_id.setter
    def activity_id(self, value):
        self.event_id = value

    # ✅ RELATIONSHIP KALDIRILDI - Mapper sorunlarını önlemek için
    # Gerektiğinde manuel query: user = db.session.get(User, participant.user_id)

    __table_args__ = (
        db.Index('ix_event_participant_event_user', 'event_id', 'user_id'),
        db.Index('ix_event_participant_event_email', 'event_id', 'email'),
        {'extend_existing': True}
    )

    def to_dict(self):
        """EventParticipant objesini dictionary'e çevir"""
        return {
            'id': self.id,
            'eventId': self.event_id,
            'activity_id': self.event_id,
            'userId': self.user_id,
            'user_id': self.user_id,
            'guestName': self.guest_name,
            'guestSurname': self.guest_surname,
            'name': self.name or self.guest_name,
            'email': self.email,
            'status': self.status,
            'registeredAt': self.registered_at.isoformat() if self.registered_at else None,
            'registered_at': self.registered_at.isoformat() if self.registered_at else None,
            'notified': self.notified,
            # removed kolonları veritabanında yok, kaldırıldı
            # 'removed': self.removed,
            # 'removed_reason': self.removed_reason,
            # 'removedReason': self.removed_reason,
            # 'removed_by': self.removed_by,
            # 'removedBy': self.removed_by,
            # 'removed_at': self.removed_at.isoformat() if self.removed_at else None,
            # 'removedAt': self.removed_at.isoformat() if self.removed_at else None,
            'guestFaculty': self.guest_faculty,
            'guestSuggestion': self.guest_suggestion,
            'hearAboutUs': self.hear_about_us,
        }

    def __repr__(self):
        return f'<EventParticipant {self.id}: Event {self.event_id}>'


# ✅ Backward compatibility aliases (DOSYANIN SONUNDA)
Activity = Event
ActivityParticipant = EventParticipant
