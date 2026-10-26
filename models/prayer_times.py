# -*- coding: utf-8 -*-
from datetime import datetime
from backend.extensions import db

class DiyanetPrayerTime(db.Model):
    """
    Stores cached daily prayer times for specific cities/districts
    fetched from the Diyanet website.
    """
    __tablename__ = 'diyanet_prayer_times'

    id = db.Column(db.Integer, primary_key=True)
    city = db.Column(db.String(100), nullable=False)
    district = db.Column(db.String(100), nullable=True) # Optional district level
    date_str = db.Column(db.String(20), nullable=False) # Format: YYYY-MM-DD
    
    # Times (HH:MM format)
    imsak = db.Column(db.String(10), nullable=False)
    gunes = db.Column(db.String(10), nullable=False)
    ogle = db.Column(db.String(10), nullable=False)
    ikindi = db.Column(db.String(10), nullable=False)
    aksam = db.Column(db.String(10), nullable=False)
    yatsi = db.Column(db.String(10), nullable=False)

    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    updated_at = db.Column(db.DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)

    # Composite unique constraint to ensure we only have one record per city/district/date
    __table_args__ = (
        db.UniqueConstraint('city', 'district', 'date_str', name='uix_city_district_date'),
    )

    def to_dict(self):
        return {
            'id': self.id,
            'city': self.city,
            'district': self.district,
            'date': self.date_str,
            'times': {
                'imsak': self.imsak,
                'gunes': self.gunes,
                'ogle': self.ogle,
                'ikindi': self.ikindi,
                'aksam': self.aksam,
                'yatsi': self.yatsi,
            },
            'source': 'Diyanet',
            'updated_at': self.updated_at.isoformat() if self.updated_at else None
        }
