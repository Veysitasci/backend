# -*- coding: utf-8 -*-
"""
Routine Models - Tekrarlayan Etkinlikler Sistemi
Kategoriler: kitap, spor, sohbet, sanat, eğitim, sosyal
"""
from backend.extensions import db
from datetime import datetime


class Routine(db.Model):
    """Ana rutin tablosu"""
    __tablename__ = "routines"
    __table_args__ = {'extend_existing': True}

    id = db.Column(db.Integer, primary_key=True, autoincrement=True)
    title = db.Column(db.String(255), nullable=False)
    description = db.Column(db.Text)
    
    # Kategori: kitap, spor, sohbet, sanat, egitim, sosyal
    category = db.Column(db.String(50), nullable=False, default='sosyal')
    
    # Tekrarlama ayarları
    recurrence_type = db.Column(db.String(20), default='weekly')  # weekly, biweekly, monthly
    day_of_week = db.Column(db.Integer, default=0)  # 0=Pazartesi, 6=Pazar
    start_time = db.Column(db.String(10), nullable=False)
    end_time = db.Column(db.String(10))
    
    # Konum
    location = db.Column(db.String(255))
    is_online = db.Column(db.Boolean, default=False)
    meeting_link = db.Column(db.String(500))
    
    # Kapasite
    capacity = db.Column(db.Integer, default=20)
    participant_count = db.Column(db.Integer, default=0)
    
    # Görsel
    image = db.Column(db.String(500))
    poster = db.Column(db.String(500))
    photos = db.Column(db.JSON)
    
    # Durum
    is_active = db.Column(db.Boolean, default=True)
    is_featured = db.Column(db.Boolean, default=False)
    
    # Oluşturan
    created_by = db.Column(db.Integer, db.ForeignKey('user.id'), nullable=True)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    updated_at = db.Column(db.DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)

    def to_dict(self):
        return {
            'id': self.id,
            'title': self.title,
            'description': self.description,
            'category': self.category,
            'recurrenceType': self.recurrence_type,
            'dayOfWeek': self.day_of_week,
            'startTime': self.start_time,
            'endTime': self.end_time,
            'location': self.location,
            'isOnline': self.is_online,
            'meetingLink': self.meeting_link,
            'capacity': self.capacity,
            'participantCount': self.participant_count,
            'image': self.image,
            'poster': self.poster,
            'photos': self.photos or [],
            'isActive': self.is_active,
            'isFeatured': self.is_featured,
            'createdBy': self.created_by,
            'createdAt': self.created_at.isoformat() if self.created_at else None,
            'updatedAt': self.updated_at.isoformat() if self.updated_at else None,
        }

    def __repr__(self):
        return f'<Routine {self.id}: {self.title}>'


class RoutineSession(db.Model):
    """Rutin oturumları - Her hafta/ay için ayrı kayıt"""
    __tablename__ = "routine_sessions"
    __table_args__ = {'extend_existing': True}

    id = db.Column(db.Integer, primary_key=True, autoincrement=True)
    routine_id = db.Column(db.Integer, db.ForeignKey('routines.id'), nullable=False, index=True)
    session_date = db.Column(db.Date, nullable=False, index=True)
    session_number = db.Column(db.Integer, default=1)  # Kaçıncı oturum
    
    # Oturum özel içeriği
    session_title = db.Column(db.String(255))  # "Bölüm 1-3", "Sayfa 1-50"
    session_content = db.Column(db.Text)  # Oturum notları
    
    # Durum
    status = db.Column(db.String(20), default='scheduled')  # scheduled, completed, cancelled
    attendance_count = db.Column(db.Integer, default=0)
    
    created_at = db.Column(db.DateTime, default=datetime.utcnow)

    def to_dict(self):
        return {
            'id': self.id,
            'routineId': self.routine_id,
            'sessionDate': self.session_date.isoformat() if self.session_date else None,
            'sessionNumber': self.session_number,
            'sessionTitle': self.session_title,
            'sessionContent': self.session_content,
            'status': self.status,
            'attendanceCount': self.attendance_count,
            'createdAt': self.created_at.isoformat() if self.created_at else None,
        }


class RoutineContent(db.Model):
    """Rutin içerik detayları - Kitap bilgileri, materyaller vb."""
    __tablename__ = "routine_contents"
    __table_args__ = {'extend_existing': True}

    id = db.Column(db.Integer, primary_key=True, autoincrement=True)
    routine_id = db.Column(db.Integer, db.ForeignKey('routines.id'), nullable=False, index=True)
    
    # Kitap bilgileri
    book_title = db.Column(db.String(255))
    book_author = db.Column(db.String(255))
    book_cover = db.Column(db.String(500))
    book_summary = db.Column(db.Text)
    page_count = db.Column(db.Integer)
    
    # Genel içerik
    resource_links = db.Column(db.JSON)  # [{"title": "...", "url": "..."}]
    materials = db.Column(db.JSON)  # [{"name": "...", "file": "..."}]
    
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    updated_at = db.Column(db.DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)

    def to_dict(self):
        return {
            'id': self.id,
            'routineId': self.routine_id,
            'bookTitle': self.book_title,
            'bookAuthor': self.book_author,
            'bookCover': self.book_cover,
            'bookSummary': self.book_summary,
            'pageCount': self.page_count,
            'resourceLinks': self.resource_links or [],
            'materials': self.materials or [],
        }


class RoutineParticipant(db.Model):
    """Rutin katılımcıları - Üye ve Misafir desteği"""
    __tablename__ = "routine_participants"
    __table_args__ = (
        db.Index('ix_routine_participant_routine_user', 'routine_id', 'user_id'),
        db.Index('ix_routine_participant_routine_email', 'routine_id', 'guest_email'),
        {'extend_existing': True}
    )

    id = db.Column(db.Integer, primary_key=True, autoincrement=True)
    routine_id = db.Column(db.Integer, db.ForeignKey('routines.id'), nullable=False, index=True)
    
    # Kayıtlı kullanıcı (opsiyonel)
    user_id = db.Column(db.Integer, db.ForeignKey('user.id'), nullable=True, index=True)
    
    # Misafir bilgileri
    guest_name = db.Column(db.String(100))
    guest_surname = db.Column(db.String(100))
    guest_email = db.Column(db.String(120))
    guest_phone = db.Column(db.String(20))
    guest_password = db.Column(db.String(255))  # Kayıt silme için
    
    # Durum
    is_guest = db.Column(db.Boolean, default=False)
    status = db.Column(db.String(20), default='active')  # active, left
    joined_at = db.Column(db.DateTime, default=datetime.utcnow)
    left_at = db.Column(db.DateTime, nullable=True)

    def to_dict(self):
        return {
            'id': self.id,
            'routineId': self.routine_id,
            'userId': self.user_id,
            'isGuest': self.is_guest,
            'guestName': self.guest_name,
            'guestSurname': self.guest_surname,
            'guestEmail': self.guest_email,
            'status': self.status,
            'joinedAt': self.joined_at.isoformat() if self.joined_at else None,
        }

    def __repr__(self):
        if self.is_guest:
            return f'<RoutineParticipant Guest: {self.guest_name} {self.guest_surname}>'
        return f'<RoutineParticipant User: {self.user_id}>'
