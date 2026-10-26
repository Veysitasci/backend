# -*- coding: utf-8 -*-
"""
Feedback and Bug Report Models
"""
from datetime import datetime
from backend.extensions import db


class Feedback(db.Model):
    """Geri bildirim modeli"""
    __tablename__ = 'feedbacks'
    __table_args__ = {'extend_existing': True}
    
    id = db.Column(db.Integer, primary_key=True)
    
    # Kullanıcı bilgileri (giriş yapmışsa user_id, yoksa null)
    user_id = db.Column(db.Integer, db.ForeignKey('user.id'), nullable=True, index=True)
    name = db.Column(db.String(120), nullable=False)  # Giriş yapmamışsa isim
    email = db.Column(db.String(120), nullable=False, index=True)
    
    # Kaynak (X-App-Client header: FIKIR-Quran-API, FIKIR-Mobile-App, FIKIR-Web-App)
    source = db.Column(db.String(50), nullable=True, index=True)
    
    # Mesaj içeriği
    subject = db.Column(db.String(255), nullable=True)  # Konu (opsiyonel)
    message = db.Column(db.Text, nullable=False)
    feedback_type = db.Column(db.String(50), default='general')  # general, feature_request, complaint, other
    
    # Durum
    status = db.Column(db.String(20), default='pending', index=True)  # pending, in_progress, resolved, closed
    priority = db.Column(db.String(20), default='normal')  # low, normal, high, urgent
    
    # Admin cevabı
    admin_response = db.Column(db.Text, nullable=True)
    responded_by = db.Column(db.Integer, db.ForeignKey('user.id'), nullable=True)  # Admin user_id
    responded_at = db.Column(db.DateTime, nullable=True)
    
    # Planlanmış gönderim
    scheduled_response = db.Column(db.Text, nullable=True)  # Planlanmış cevap metni
    scheduled_at = db.Column(db.DateTime, nullable=True)  # Ne zaman gönderilecek
    
    # Tarihler
    created_at = db.Column(db.DateTime, default=datetime.utcnow, nullable=False, index=True)
    updated_at = db.Column(db.DateTime, default=datetime.utcnow, onupdate=datetime.utcnow, nullable=False)
    
    def to_dict(self):
        """Dictionary'ye çevir"""
        from backend.models.user import User
        user_points = 0
        if self.user_id:
            user = User.query.get(self.user_id)
            if user:
                user_points = user.quran_points or 0
                
        return {
            'id': self.id,
            'user_id': self.user_id,
            'user_points': user_points,
            'name': self.name,
            'email': self.email,
            'source': self.source,
            'subject': self.subject,
            'message': self.message,
            'feedback_type': self.feedback_type,
            'status': self.status,
            'priority': self.priority,
            'admin_response': self.admin_response,
            'responded_by': self.responded_by,
            'responded_at': self.responded_at.isoformat() if self.responded_at else None,
            'scheduled_response': self.scheduled_response,
            'scheduled_at': self.scheduled_at.isoformat() if self.scheduled_at else None,
            'created_at': self.created_at.isoformat() if self.created_at else None,
            'updated_at': self.updated_at.isoformat() if self.updated_at else None,
        }
    
    def __repr__(self):
        return f'<Feedback {self.id} - {self.email}>'


class BugReport(db.Model):
    """Hata raporu modeli"""
    __tablename__ = 'bug_reports'
    __table_args__ = {'extend_existing': True}
    
    id = db.Column(db.Integer, primary_key=True)
    
    # Kullanıcı bilgileri
    user_id = db.Column(db.Integer, db.ForeignKey('user.id'), nullable=True, index=True)
    name = db.Column(db.String(120), nullable=False)
    email = db.Column(db.String(120), nullable=False, index=True)
    
    # Hata bilgileri
    title = db.Column(db.String(255), nullable=False)
    description = db.Column(db.Text, nullable=False)
    steps_to_reproduce = db.Column(db.Text, nullable=True)
    expected_behavior = db.Column(db.Text, nullable=True)
    actual_behavior = db.Column(db.Text, nullable=True)
    
    # Ekran görüntüsü ve hata dosyası
    screenshot = db.Column(db.Text, nullable=True)  # Base64 veya URL
    error_log = db.Column(db.Text, nullable=True)  # Hata log dosyası içeriği
    error_file = db.Column(db.Text, nullable=True)  # Hata dosyası (base64)
    
    # Kaynak (X-App-Client header: FIKIR-Quran-API, FIKIR-Mobile-App, FIKIR-Web-App)
    source = db.Column(db.String(50), nullable=True, index=True)
    
    # Sistem bilgileri
    device_info = db.Column(db.String(255), nullable=True)  # Cihaz bilgisi
    app_version = db.Column(db.String(50), nullable=True)  # Uygulama versiyonu
    os_version = db.Column(db.String(50), nullable=True)  # İşletim sistemi versiyonu
    
    # Durum
    status = db.Column(db.String(20), default='pending', index=True)  # pending, investigating, fixed, wont_fix, duplicate
    priority = db.Column(db.String(20), default='normal')  # low, normal, high, critical
    severity = db.Column(db.String(20), default='medium')  # low, medium, high, critical
    
    # Admin cevabı
    admin_response = db.Column(db.Text, nullable=True)
    responded_by = db.Column(db.Integer, db.ForeignKey('user.id'), nullable=True)
    responded_at = db.Column(db.DateTime, nullable=True)
    
    # Planlanmış gönderim
    scheduled_response = db.Column(db.Text, nullable=True)
    scheduled_at = db.Column(db.DateTime, nullable=True)
    
    # Tarihler
    created_at = db.Column(db.DateTime, default=datetime.utcnow, nullable=False, index=True)
    updated_at = db.Column(db.DateTime, default=datetime.utcnow, onupdate=datetime.utcnow, nullable=False)
    
    def to_dict(self):
        """Dictionary'ye çevir"""
        from backend.models.user import User
        user_points = 0
        if self.user_id:
            user = User.query.get(self.user_id)
            if user:
                user_points = user.quran_points or 0
                
        return {
            'id': self.id,
            'user_id': self.user_id,
            'user_points': user_points,
            'name': self.name,
            'email': self.email,
            'title': self.title,
            'description': self.description,
            'steps_to_reproduce': self.steps_to_reproduce,
            'expected_behavior': self.expected_behavior,
            'actual_behavior': self.actual_behavior,
            'screenshot': self.screenshot,
            'error_log': self.error_log,
            'error_file': self.error_file,
            'source': self.source,
            'device_info': self.device_info,
            'app_version': self.app_version,
            'os_version': self.os_version,
            'status': self.status,
            'priority': self.priority,
            'severity': self.severity,
            'admin_response': self.admin_response,
            'responded_by': self.responded_by,
            'responded_at': self.responded_at.isoformat() if self.responded_at else None,
            'scheduled_response': self.scheduled_response,
            'scheduled_at': self.scheduled_at.isoformat() if self.scheduled_at else None,
            'created_at': self.created_at.isoformat() if self.created_at else None,
            'updated_at': self.updated_at.isoformat() if self.updated_at else None,
        }
    
    def __repr__(self):
        return f'<BugReport {self.id} - {self.title}>'

