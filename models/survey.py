# -*- coding: utf-8 -*-
"""
Survey Model - Anket sistemi modelleri
Admin tarafından oluşturulan, kullanıcılara bir kerelik gösterilen anketler.
Her anket 10 soru içerir, 0-10 arası puanlama yapılır.
Tamamlayan kullanıcıya özel rozet verilir.
"""
from datetime import datetime
from backend.extensions import db


class Survey(db.Model):
    """Admin tarafından oluşturulan anket"""
    __tablename__ = 'survey'
    __table_args__ = {'extend_existing': True}

    id = db.Column(db.Integer, primary_key=True)
    title = db.Column(db.String(200), nullable=False)
    title_en = db.Column(db.String(200))
    title_ar = db.Column(db.String(200))
    description = db.Column(db.Text)
    description_en = db.Column(db.Text)
    description_ar = db.Column(db.Text)

    # Durum
    is_active = db.Column(db.Boolean, default=True, nullable=False)

    # Ödül Bilgileri
    award_badge = db.Column(db.Boolean, default=True, nullable=False)
    badge_name = db.Column(db.String(100), default='Anket Katılımcısı')
    badge_name_en = db.Column(db.String(100), default='Survey Participant')
    badge_name_ar = db.Column(db.String(100), default='مشارك في الاستطلاع')
    badge_icon = db.Column(db.String(10), default='📊')
    reward_points = db.Column(db.Integer, default=50)

    # Sorular JSON formatında saklanır
    # [{"id": 1, "text_tr": "...", "text_en": "...", "text_ar": "..."}, ...]
    questions = db.Column(db.JSON, nullable=False, default=list)

    # İstatistikler
    total_responses = db.Column(db.Integer, default=0)

    # Timestamps
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    updated_at = db.Column(db.DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)
    created_by = db.Column(db.Integer, db.ForeignKey('user.id'), nullable=True)

    def get_title(self, lang='tr'):
        if lang == 'en' and self.title_en:
            return self.title_en
        if lang == 'ar' and self.title_ar:
            return self.title_ar
        return self.title

    def get_description(self, lang='tr'):
        if lang == 'en' and self.description_en:
            return self.description_en
        if lang == 'ar' and self.description_ar:
            return self.description_ar
        return self.description

    def to_dict(self, lang='tr'):
        badge_name_localized = self.badge_name
        if lang == 'en' and self.badge_name_en:
            badge_name_localized = self.badge_name_en
        elif lang == 'ar' and self.badge_name_ar:
            badge_name_localized = self.badge_name_ar

        return {
            'id': self.id,
            'title': self.get_title(lang),
            'description': self.get_description(lang),
            'is_active': self.is_active,
            'award_badge': self.award_badge,
            'badge_name': badge_name_localized,
            'badge_icon': self.badge_icon,
            'reward_points': self.reward_points,
            'questions': self.questions or [],
            'total_responses': self.total_responses,
            'created_at': self.created_at.isoformat() if self.created_at else None,
            'updated_at': self.updated_at.isoformat() if self.updated_at else None,
        }

    def to_admin_dict(self):
        """Admin paneli için detaylı bilgi"""
        return {
            'id': self.id,
            'title': self.title,
            'title_en': self.title_en,
            'title_ar': self.title_ar,
            'description': self.description,
            'description_en': self.description_en,
            'description_ar': self.description_ar,
            'is_active': self.is_active,
            'award_badge': self.award_badge,
            'badge_name': self.badge_name,
            'badge_name_en': self.badge_name_en,
            'badge_name_ar': self.badge_name_ar,
            'badge_icon': self.badge_icon,
            'reward_points': self.reward_points,
            'questions': self.questions or [],
            'total_responses': self.total_responses,
            'created_at': self.created_at.isoformat() if self.created_at else None,
            'updated_at': self.updated_at.isoformat() if self.updated_at else None,
            'created_by': self.created_by,
        }

    def __repr__(self):
        return f'<Survey {self.id}: {self.title}>'


class SurveyResponse(db.Model):
    """Kullanıcının ankete verdiği yanıtlar"""
    __tablename__ = 'survey_response'
    __table_args__ = (
        db.UniqueConstraint('user_id', 'survey_id', name='uq_user_survey'),
        {'extend_existing': True}
    )

    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey('user.id'), nullable=False, index=True)
    survey_id = db.Column(db.Integer, db.ForeignKey('survey.id'), nullable=False, index=True)

    # Yanıtlar JSON formatında: {"1": 8, "2": 5, "3": 10, ...}
    answers = db.Column(db.JSON, nullable=False)

    # Rozet verildi mi?
    badge_awarded = db.Column(db.Boolean, default=False)

    # Timestamps
    submitted_at = db.Column(db.DateTime, default=datetime.utcnow)

    def to_dict(self):
        return {
            'id': self.id,
            'user_id': self.user_id,
            'survey_id': self.survey_id,
            'answers': self.answers,
            'badge_awarded': self.badge_awarded,
            'submitted_at': self.submitted_at.isoformat() if self.submitted_at else None,
        }

    def __repr__(self):
        return f'<SurveyResponse user={self.user_id} survey={self.survey_id}>'


class SurveyDismissal(db.Model):
    """Kullanıcının anketi 'Sonra Göster' diye ertelediği kayıt"""
    __tablename__ = 'survey_dismissal'
    __table_args__ = (
        db.UniqueConstraint('user_id', 'survey_id', name='uq_user_survey_dismiss'),
        {'extend_existing': True}
    )

    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey('user.id'), nullable=False, index=True)
    survey_id = db.Column(db.Integer, db.ForeignKey('survey.id'), nullable=False, index=True)

    # Son erteleme tarihi
    dismissed_at = db.Column(db.DateTime, default=datetime.utcnow)
    # Kaç kez ertelendi
    dismiss_count = db.Column(db.Integer, default=1)
    # Kalıcı olarak mı kapatıldı? (Asla gösterme)
    is_permanent = db.Column(db.Boolean, default=False)

    def __repr__(self):
        return f'<SurveyDismissal user={self.user_id} survey={self.survey_id}>'
