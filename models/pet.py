# -*- coding: utf-8 -*-
"""
Pet Model - Kullanıcının yoldaşının cihazlar arası kaydı
"""
from datetime import datetime
from backend.extensions import db


class UserPet(db.Model):
    """Her kullanıcı için tek kayıt; içerik uygulamanın gönderdiği JSON"""
    __tablename__ = 'user_pet'
    __table_args__ = {'extend_existing': True}

    user_id = db.Column(db.Integer, db.ForeignKey('user.id', ondelete='CASCADE'), primary_key=True)
    data = db.Column(db.Text, nullable=False)
    # Her yazmada artar; eski sürüme dayanan yazma reddedilir
    version = db.Column(db.Integer, nullable=False, default=1)
    # Son yazmaların kimlikleri (JSON). Yanıtı kaybolan bir yazmanın işlendiği buradan anlaşılır.
    recent_writes = db.Column(db.Text, nullable=False, default='[]')
    updated_at = db.Column(db.DateTime, nullable=False, default=datetime.utcnow)
