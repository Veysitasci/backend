# -*- coding: utf-8 -*-
from backend.extensions import db
from datetime import datetime
from typing import Dict, Any

class Hatim(db.Model):
    """Hatim tablosu"""
    __tablename__ = "hatim"
    __table_args__ = {'extend_existing': True}

    id = db.Column(db.String(16), primary_key=True)
    isim = db.Column(db.String(100), nullable=False)
    olusturan = db.Column(db.String(80), nullable=False)
    olusturan_user_id = db.Column(db.Integer, db.ForeignKey("user.id"), nullable=True)
    olusturulma_tarihi = db.Column(db.DateTime, default=datetime.utcnow, index=True)
    son_guncelleme = db.Column(
        db.DateTime, default=datetime.utcnow, onupdate=datetime.utcnow
    )
    gizli = db.Column(db.Boolean, default=False, nullable=False, index=True)
    olusturan_identifier = db.Column(db.String(64), nullable=True, index=True)
    
    # ✅ RELATIONSHIP KALDIRILDI - Mapper sorunlarını önlemek için
    # Manuel query: cuzler = HatimPart.query.filter_by(hatim_id=hatim.id).order_by(HatimPart.cuz_no).all()

    def to_dict(self) -> Dict[str, Any]:
        # Cüzleri manuel query ile al (relationship kaldırıldı)
        cuzler = HatimPart.query.filter_by(hatim_id=self.id).order_by(HatimPart.cuz_no).all()
        
        return {
            "id": self.id,
            "isim": self.isim,
            "olusturan": self.olusturan,
            "olusturulmaTarihi": self.olusturulma_tarihi.isoformat(),
            "sonGuncelleme": self.son_guncelleme.isoformat(),
            "gizli": self.gizli,
            "olusturanIdentifier": self.olusturan_identifier,
            "cuzler": [cuz.to_dict() for cuz in cuzler],
            "katilimcilar": list(
                {cuz.atanan_kullanici for cuz in cuzler if cuz.atanan_kullanici}
            ),
        }

class HatimPart(db.Model):
    """Hatim cüz parçaları"""
    __tablename__ = "hatim_part"
    __table_args__ = {'extend_existing': True}

    id = db.Column(db.Integer, primary_key=True)
    hatim_id = db.Column(
        db.String(16), db.ForeignKey("hatim.id"), nullable=False, index=True
    )
    cuz_no = db.Column(db.Integer, nullable=False)
    durum = db.Column(db.String(20), default="Boş")
    atanan_kullanici = db.Column(db.String(80), nullable=True, index=True)
    atanan_kullanici_id = db.Column(db.String(64), nullable=True, index=True)
    alinma_tarihi = db.Column(db.DateTime, nullable=True)
    okunma_tarihi = db.Column(db.DateTime, nullable=True)

    __table_args__ = (
        db.Index("ix_hatim_part_hatim_cuz", "hatim_id", "cuz_no"),
        {'extend_existing': True}
    )

    def to_dict(self) -> Dict[str, Any]:
        return {
            "no": self.cuz_no,
            "durum": self.durum,
            "atananKullanici": self.atanan_kullanici,
            "atananKullaniciId": self.atanan_kullanici_id,
            "alinmaTarihi": (
                self.alinma_tarihi.isoformat() if self.alinma_tarihi else None
            ),
            "okunmaTarihi": (
                self.okunma_tarihi.isoformat() if self.okunma_tarihi else None
            ),
        }


class HatimJoinRequest(db.Model):
    """Gizli hatimlere katılım istekleri"""
    __tablename__ = "hatim_join_request"
    __table_args__ = {'extend_existing': True}
    
    id = db.Column(db.Integer, primary_key=True)
    hatim_id = db.Column(db.String(16), db.ForeignKey("hatim.id"), nullable=False, index=True)
    user_id = db.Column(db.Integer, db.ForeignKey("user.id"), nullable=True)
    username = db.Column(db.String(80), nullable=False)  # Kullanıcı adı (misafir için)
    status = db.Column(db.String(20), default="pending")  # pending, approved, rejected
    created_at = db.Column(db.DateTime, default=datetime.utcnow, index=True)
    responded_at = db.Column(db.DateTime, nullable=True)
    
    def to_dict(self) -> Dict[str, Any]:
        return {
            "id": self.id,
            "hatimId": self.hatim_id,
            "userId": self.user_id,
            "username": self.username,
            "status": self.status,
            "createdAt": self.created_at.isoformat() if self.created_at else None,
            "respondedAt": self.responded_at.isoformat() if self.responded_at else None,
        }
