# -*- coding: utf-8 -*-
from datetime import datetime
from backend.extensions import db

class WeeklyTopic(db.Model):
    """Haftalık Konu Modeli"""
    __tablename__ = "weekly_topic"
    __table_args__ = {'extend_existing': True}
    
    id = db.Column(db.Integer, primary_key=True)
    title = db.Column(db.String(100), nullable=False)
    content = db.Column(db.Text, nullable=False)
    active = db.Column(db.Boolean, default=True)
    start_date = db.Column(db.Date, default=datetime.utcnow)

class SpecialDay(db.Model):
    """Özel Günler Modeli"""
    __tablename__ = "special_day"
    __table_args__ = {'extend_existing': True}
    
    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(100), nullable=False)
    date = db.Column(db.Date, nullable=False)
    message = db.Column(db.String(255))
