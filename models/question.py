# -*- coding: utf-8 -*-
"""
Question Model - Reddit benzeri soru-cevap sistemi (İslami tarzda)
"""
from datetime import datetime
from backend.extensions import db
import json


class Question(db.Model):
    """Soru modeli - Reddit benzeri post sistemi"""
    __tablename__ = 'questions'
    __table_args__ = {'extend_existing': True}
    
    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey('user.id'), nullable=False, index=True)
    
    # İçerik
    title = db.Column(db.String(500), nullable=False)
    content = db.Column(db.Text, nullable=False)
    category = db.Column(db.String(50), default='genel')  # genel, fıkıh, akide, siyer, vb.
    
    # Görseller (özel format - JSON array)
    # Format: [{"url": "...", "thumbnail": "...", "size": 12345, "type": "image/jpeg"}]
    images = db.Column(db.Text)  # JSON string olarak saklanacak
    
    # Etkileşim
    upvotes = db.Column(db.Integer, default=0, index=True)
    downvotes = db.Column(db.Integer, default=0)
    views = db.Column(db.Integer, default=0)
    comment_count = db.Column(db.Integer, default=0)
    
    # Durum
    is_answered = db.Column(db.Boolean, default=False)
    is_pinned = db.Column(db.Boolean, default=False)
    is_locked = db.Column(db.Boolean, default=False)
    is_deleted = db.Column(db.Boolean, default=False)
    
    # Timestamps
    created_at = db.Column(db.DateTime, default=datetime.utcnow, nullable=False, index=True)
    updated_at = db.Column(db.DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)
    
    def get_images(self):
        """Görselleri JSON'dan parse et"""
        if not self.images:
            return []
        try:
            return json.loads(self.images)
        except:
            return []
    
    def set_images(self, images_list):
        """Görselleri JSON'a çevir ve kaydet"""
        self.images = json.dumps(images_list) if images_list else None
    
    def to_dict(self, include_user=False):
        """Dict'e çevir"""
        data = {
            'id': self.id,
            'user_id': self.user_id,
            'title': self.title,
            'content': self.content,
            'category': self.category,
            'images': self.get_images(),
            'upvotes': self.upvotes,
            'downvotes': self.downvotes,
            'views': self.views,
            'comment_count': self.comment_count,
            'is_answered': self.is_answered,
            'is_pinned': self.is_pinned,
            'is_locked': self.is_locked,
            'created_at': self.created_at.isoformat() if self.created_at else None,
            'updated_at': self.updated_at.isoformat() if self.updated_at else None,
        }
        
        if include_user:
            from backend.models.user import User, UserStats
            user = db.session.get(User, self.user_id)
            if user:
                user_stats = UserStats.query.filter_by(user_id=user.id).first()
                is_private = user.private_profile if hasattr(user, 'private_profile') else False
                
                if is_private:
                    data['user'] = {
                        'id': user.id,
                        'username': f"Kullanıcı{user.id}",
                        'profileImage': None,
                        'isPrivate': True,
                    }
                else:
                    data['user'] = {
                        'id': user.id,
                        'username': user.username,
                        'profileImage': user.profile_image,
                        'isPrivate': False,
                    }
        
        return data
    
    def __repr__(self):
        return f'<Question {self.id}: {self.title[:50]}>'


class QuestionComment(db.Model):
    """Soru yorumu/cevabı"""
    __tablename__ = 'question_comments'
    __table_args__ = {'extend_existing': True}
    
    id = db.Column(db.Integer, primary_key=True)
    question_id = db.Column(db.Integer, db.ForeignKey('questions.id'), nullable=False, index=True)
    user_id = db.Column(db.Integer, db.ForeignKey('user.id'), nullable=False, index=True)
    parent_id = db.Column(db.Integer, db.ForeignKey('question_comments.id'), nullable=True)  # Yanıt için
    
    # İçerik
    content = db.Column(db.Text, nullable=False)
    
    # Etkileşim
    upvotes = db.Column(db.Integer, default=0)
    downvotes = db.Column(db.Integer, default=0)
    
    # Durum
    is_accepted = db.Column(db.Boolean, default=False)  # Soru sahibi tarafından kabul edildi
    is_deleted = db.Column(db.Boolean, default=False)
    
    # Timestamps
    created_at = db.Column(db.DateTime, default=datetime.utcnow, nullable=False, index=True)
    updated_at = db.Column(db.DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)
    
    def to_dict(self, include_user=False):
        """Dict'e çevir"""
        data = {
            'id': self.id,
            'question_id': self.question_id,
            'parent_id': self.parent_id,
            'content': self.content,
            'upvotes': self.upvotes,
            'downvotes': self.downvotes,
            'is_accepted': self.is_accepted,
            'created_at': self.created_at.isoformat() if self.created_at else None,
            'updated_at': self.updated_at.isoformat() if self.updated_at else None,
        }
        
        if include_user:
            from backend.models.user import User, UserStats
            user = db.session.get(User, self.user_id)
            if user:
                user_stats = UserStats.query.filter_by(user_id=user.id).first()
                is_private = user.private_profile if hasattr(user, 'private_profile') else False
                
                if is_private:
                    data['user'] = {
                        'id': user.id,
                        'username': f"Kullanıcı{user.id}",
                        'profileImage': None,
                        'isPrivate': True,
                    }
                else:
                    data['user'] = {
                        'id': user.id,
                        'username': user.username,
                        'profileImage': user.profile_image,
                        'isPrivate': False,
                    }
        
        return data
    
    def __repr__(self):
        return f'<QuestionComment {self.id}>'


class QuestionVote(db.Model):
    """Soru oylaması (upvote/downvote)"""
    __tablename__ = 'question_votes'
    __table_args__ = {'extend_existing': True, 'unique': True}
    
    id = db.Column(db.Integer, primary_key=True)
    question_id = db.Column(db.Integer, db.ForeignKey('questions.id'), nullable=False, index=True)
    user_id = db.Column(db.Integer, db.ForeignKey('user.id'), nullable=False, index=True)
    vote_type = db.Column(db.String(10), nullable=False)  # 'upvote' veya 'downvote'
    
    created_at = db.Column(db.DateTime, default=datetime.utcnow, nullable=False)
    
    __table_args__ = (
        db.UniqueConstraint('question_id', 'user_id', name='unique_question_vote'),
    )
    
    def __repr__(self):
        return f'<QuestionVote {self.id}: {self.vote_type}>'


class CommentVote(db.Model):
    """Yorum oylaması (upvote/downvote)"""
    __tablename__ = 'comment_votes'
    __table_args__ = {'extend_existing': True, 'unique': True}
    
    id = db.Column(db.Integer, primary_key=True)
    comment_id = db.Column(db.Integer, db.ForeignKey('question_comments.id'), nullable=False, index=True)
    user_id = db.Column(db.Integer, db.ForeignKey('user.id'), nullable=False, index=True)
    vote_type = db.Column(db.String(10), nullable=False)  # 'upvote' veya 'downvote'
    
    created_at = db.Column(db.DateTime, default=datetime.utcnow, nullable=False)
    
    __table_args__ = (
        db.UniqueConstraint('comment_id', 'user_id', name='unique_comment_vote'),
    )
    
    def __repr__(self):
        return f'<CommentVote {self.id}: {self.vote_type}>'

class Report(db.Model):
    """Soru veya yorum raporlama modeli"""
    __tablename__ = 'reports'
    
    id = db.Column(db.Integer, primary_key=True)
    reporter_id = db.Column(db.Integer, db.ForeignKey('user.id'), nullable=False)
    
    # Raporlanan içeriğin tipi ve ID'si
    content_type = db.Column(db.String(20), nullable=False)  # 'question' veya 'comment'
    content_id = db.Column(db.Integer, nullable=False)
    
    reason = db.Column(db.String(500), nullable=True)
    status = db.Column(db.String(20), default='pending')  # pending, reviewed, resolved, dismissed
    
    created_at = db.Column(db.DateTime, default=datetime.utcnow, nullable=False)
    updated_at = db.Column(db.DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)
    
    def to_dict(self, include_details=False):
        """Dict'e çevir"""
        data = {
            'id': self.id,
            'reporter_id': self.reporter_id,
            'content_type': self.content_type,
            'content_id': self.content_id,
            'reason': self.reason,
            'status': self.status,
            'created_at': self.created_at.isoformat() if self.created_at else None,
        }
        
        if include_details:
            from backend.models.user import User
            reporter = db.session.get(User, self.reporter_id)
            data['reporter'] = reporter.username if reporter else "Bilinmeyen"
            
            if self.content_type == 'question':
                question = Question.query.get(self.content_id)
                data['content_preview'] = question.title if question else "Soru silinmiş"
            else:
                comment = QuestionComment.query.get(self.content_id)
                data['content_preview'] = comment.content[:100] if comment else "Yorum silinmiş"
                
        return data

    def __repr__(self):
        return f'<Report {self.id}: {self.content_type} {self.content_id}>'
