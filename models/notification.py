from backend.extensions import db
from datetime import datetime

class Notification(db.Model):
    """Kullanıcı bildirimleri tablosu"""
    __tablename__ = 'notification'
    
    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey('user.id'), nullable=False, index=True)
    
    # Bildirim içeriği
    title = db.Column(db.String(255), nullable=False)
    message = db.Column(db.Text, nullable=False)
    type = db.Column(db.String(50), nullable=False) # 'survey', 'badge', 'system', 'rate_limit'
    
    # Yönlendirme (opsiyonel)
    link = db.Column(db.String(255), nullable=True) # Tıklayınca nereye gidecek?
    data = db.Column(db.JSON, nullable=True) # Ekstra veri (anket id, rozet id vb.)
    
    # Durum
    is_read = db.Column(db.Boolean, default=False)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    
    # İlişki
    user = db.relationship('User', backref=db.backref('notifications', lazy='dynamic'))

    def to_dict(self):
        return {
            'id': self.id,
            'title': self.title,
            'message': self.message,
            'type': self.type,
            'link': self.link,
            'data': self.data,
            'is_read': self.is_read,
            'created_at': self.created_at.isoformat()
        }
