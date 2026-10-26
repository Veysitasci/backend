# -*- coding: utf-8 -*-
"""
Leaderboard Model - Liderlik tablosu ve puanlama sistemi
"""
from datetime import datetime
from backend.extensions import db


class LeaderboardEntry(db.Model):
    """Liderlik tablosu - Kullanıcı puanları ve sıralamaları"""
    __tablename__ = 'leaderboard'
    __table_args__ = {'extend_existing': True}
    
    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey('user.id'), nullable=False, unique=True, index=True)
    
    # Puanlar (farklı kategoriler)
    reading_points = db.Column(db.Integer, default=0)  # Okuma puanları (total_reads * 10)
    streak_points = db.Column(db.Integer, default=0)  # Seri puanları (streak * 5)
    activity_points = db.Column(db.Integer, default=0)  # Etkinlik katılım puanları (her etkinlik 20 puan)
    hatim_points = db.Column(db.Integer, default=0)  # Hatim tamamlama puanları (her cüz 10 puan)
    tasbih_points = db.Column(db.Integer, default=0)  # Tespih puanları (her 10 tespih 1 puan)
    forum_points = db.Column(db.Integer, default=0)  # Forum puanları (soru 5, yorum 2 puan)
    
    # Toplam puan (otomatik hesaplanır)
    total_points = db.Column(db.Integer, default=0, index=True)
    
    # Sıralama
    rank = db.Column(db.Integer, default=0, index=True)
    previous_rank = db.Column(db.Integer, default=0)  # Önceki sıralama (değişim takibi)
    
    # İstatistikler
    total_reads = db.Column(db.Integer, default=0)
    current_streak = db.Column(db.Integer, default=0)
    longest_streak = db.Column(db.Integer, default=0)
    activities_joined = db.Column(db.Integer, default=0)
    hatims_completed = db.Column(db.Integer, default=0)
    tasbihs_completed = db.Column(db.Integer, default=0)
    forum_questions = db.Column(db.Integer, default=0)  # Forum'da sorulan soru sayısı
    forum_comments = db.Column(db.Integer, default=0)  # Forum'da yapılan yorum sayısı
    
    # Seviye sistemi
    level = db.Column(db.Integer, default=1)  # Kullanıcı seviyesi
    experience = db.Column(db.Integer, default=0)  # Deneyim puanı
    experience_to_next_level = db.Column(db.Integer, default=100)  # Bir sonraki seviyeye gereken XP
    
    # Timestamps
    last_updated = db.Column(db.DateTime, default=datetime.utcnow, onupdate=datetime.utcnow, index=True)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    
    def calculate_total_points(self):
        """Toplam puanı hesapla"""
        self.total_points = (
            (self.reading_points or 0) +
            (self.streak_points or 0) +
            (self.activity_points or 0) +
            (self.hatim_points or 0) +
            (self.tasbih_points or 0) +
            (self.forum_points or 0)
        )
        return self.total_points
    
    def calculate_level(self):
        """Seviyeyi deneyim puanına göre hesapla"""
        # Seviye formülü: Her seviye için gerekli XP artar
        # Level 1: 0-99 XP
        # Level 2: 100-249 XP
        # Level 3: 250-449 XP
        # Level 4: 450-699 XP
        # Level 5+: 700+ XP (her seviye için +250 XP)
        
        xp = self.experience or 0
        if xp < 100:
            self.level = 1
            self.experience_to_next_level = 100 - xp
        elif xp < 250:
            self.level = 2
            self.experience_to_next_level = 250 - xp
        elif xp < 450:
            self.level = 3
            self.experience_to_next_level = 450 - xp
        elif xp < 700:
            self.level = 4
            self.experience_to_next_level = 700 - xp
        else:
            # Level 5 ve üzeri: Her seviye için 250 XP
            base_xp = 700
            level = 5
            current_xp = xp - base_xp
            while current_xp >= 250:
                level += 1
                current_xp -= 250
            self.level = level
            self.experience_to_next_level = 250 - current_xp
    
    def add_experience(self, amount: int):
        """Deneyim puanı ekle ve seviyeyi güncelle"""
        if self.experience is None:
            self.experience = 0
        if self.level is None:
            self.level = 1
        
        self.experience += amount
        old_level = self.level
        self.calculate_level()
        
        # Seviye atlandı mı kontrol et
        if self.level > old_level:
            return True  # Seviye atlandı
        return False
    
    def to_dict(self):
        """Dictionary'ye çevir"""
        # None değerlerini 0'a çevir
        reading_points = self.reading_points or 0
        streak_points = self.streak_points or 0
        activity_points = self.activity_points or 0
        hatim_points = self.hatim_points or 0
        tasbih_points = self.tasbih_points or 0
        forum_points = self.forum_points or 0
        total_points = self.total_points or 0
        rank = self.rank or 0
        previous_rank = self.previous_rank or 0
        total_reads = self.total_reads or 0
        current_streak = self.current_streak or 0
        longest_streak = self.longest_streak or 0
        activities_joined = self.activities_joined or 0
        hatims_completed = self.hatims_completed or 0
        tasbihs_completed = self.tasbihs_completed or 0
        forum_questions = self.forum_questions or 0
        forum_comments = self.forum_comments or 0
        level = self.level or 1
        experience = self.experience or 0
        experience_to_next = self.experience_to_next_level or 100
        
        # Progress hesaplama
        if level >= 5:
            progress = ((experience % 250) / 250) * 100 if experience > 0 else 0
        elif level == 1:
            progress = (experience / 100) * 100 if experience < 100 else 100
        elif level == 2:
            progress = ((experience - 100) / 150) * 100 if experience >= 100 else 0
        elif level == 3:
            progress = ((experience - 250) / 200) * 100 if experience >= 250 else 0
        else:  # level == 4
            progress = ((experience - 450) / 250) * 100 if experience >= 450 else 0
        
        return {
            'id': self.id,
            'userId': self.user_id,
            'points': {
                'reading': reading_points,
                'streak': streak_points,
                'activity': activity_points,
                'hatim': hatim_points,
                'tasbih': tasbih_points,
                'forum': forum_points,
                'total': total_points,
            },
            'rank': rank,
            'previousRank': previous_rank,
            'rankChange': previous_rank - rank if previous_rank > 0 else 0,
            'stats': {
                'totalReads': total_reads,
                'currentStreak': current_streak,
                'longestStreak': longest_streak,
                'activitiesJoined': activities_joined,
                'hatimsCompleted': hatims_completed,
                'tasbihsCompleted': tasbihs_completed,
                'forumQuestions': forum_questions,
                'forumComments': forum_comments,
            },
            'level': {
                'current': level,
                'experience': experience,
                'experienceToNext': experience_to_next,
                'progress': min(max(progress, 0), 100),  # 0-100 arasında tut
            },
            'lastUpdated': self.last_updated.isoformat() if self.last_updated else None,
        }
    
    def __repr__(self):
        return f'<LeaderboardEntry user_id={self.user_id} rank={self.rank} points={self.total_points}>'


class LeaderboardHistory(db.Model):
    """Liderlik tablosu geçmişi - Haftalık/aylık sıralama kayıtları"""
    __tablename__ = 'leaderboard_history'
    __table_args__ = {'extend_existing': True}
    
    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey('user.id'), nullable=False, index=True)
    
    # Dönem bilgisi
    period_type = db.Column(db.String(20), nullable=False)  # 'weekly', 'monthly', 'yearly'
    period_start = db.Column(db.Date, nullable=False, index=True)
    period_end = db.Column(db.Date, nullable=False)
    
    # O dönemdeki puanlar
    total_points = db.Column(db.Integer, default=0)
    rank = db.Column(db.Integer, default=0)
    
    # Timestamps
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    
    def to_dict(self):
        return {
            'id': self.id,
            'userId': self.user_id,
            'periodType': self.period_type,
            'periodStart': self.period_start.isoformat() if self.period_start else None,
            'periodEnd': self.period_end.isoformat() if self.period_end else None,
            'totalPoints': self.total_points,
            'rank': self.rank,
            'createdAt': self.created_at.isoformat() if self.created_at else None,
        }
    
    def __repr__(self):
        return f'<LeaderboardHistory user_id={self.user_id} period={self.period_type} rank={self.rank}>'

