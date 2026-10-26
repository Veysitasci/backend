# -*- coding: utf-8 -*-
"""
User Model - Kullanıcı ve istatistik modelleri
"""
from datetime import datetime
from backend.extensions import db
from sqlalchemy.orm import Query

try:
    import bcrypt
    BCRYPT_AVAILABLE = True
except ImportError:
    BCRYPT_AVAILABLE = False
    import logging
    logging.getLogger(__name__).warning("bcrypt not installed, password validation may fail")

from typing import List


class BannedIP(db.Model):
    """Yasaklı IP adresleri"""
    __tablename__ = 'banned_ip'
    id = db.Column(db.Integer, primary_key=True)
    ip_address = db.Column(db.String(45), unique=True, nullable=False, index=True)
    reason = db.Column(db.String(255))
    banned_by = db.Column(db.Integer, db.ForeignKey('user.id'))
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    expires_at = db.Column(db.DateTime, nullable=True) # Süreli banlar için

    def is_expired(self):
        if not self.expires_at:
            return False
        return datetime.utcnow() > self.expires_at


class BannedEmail(db.Model):
    """Yasaklı e-posta adresleri veya domainleri"""
    __tablename__ = 'banned_email'
    id = db.Column(db.Integer, primary_key=True)
    email_or_domain = db.Column(db.String(120), unique=True, nullable=False, index=True)
    is_domain = db.Column(db.Boolean, default=False) # True ise tüm domain yasaklı
    reason = db.Column(db.String(255))
    banned_by = db.Column(db.Integer, db.ForeignKey('user.id'))
    created_at = db.Column(db.DateTime, default=datetime.utcnow)


class TemporaryCode(db.Model):
    """Geçici kodlar (Captcha, 2FA, vb.) - Veritabanında tutulur ki restart'larda silinmesin"""
    __tablename__ = 'temporary_code'
    id = db.Column(db.Integer, primary_key=True)
    identifier = db.Column(db.String(255), nullable=False, index=True) # session_id veya user_id
    code = db.Column(db.String(50), nullable=False)
    type = db.Column(db.String(50), nullable=False) # 'captcha' veya '2fa'
    expires_at = db.Column(db.DateTime, nullable=False)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)

    def is_expired(self):
        return datetime.utcnow() > self.expires_at


class UserQuery(Query):
    """Custom query class to defer graduation_status column which may not exist in DB yet"""
    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        # Defer graduation_status to avoid UndefinedColumn errors when column doesn't exist
        try:
            self = self.defer('graduation_status')
        except:
            pass  # If defer fails, continue normally


class User(db.Model):
    """Kullanıcı modeli"""
    __tablename__ = 'user'  # Veritabanında 'user' tablosu kullanılıyor
    __table_args__ = {'extend_existing': True}
    query_class = UserQuery
    
    # Primary Key
    id = db.Column(db.Integer, primary_key=True)
    
    # Authentication
    email = db.Column(db.String(120), unique=True, nullable=False, index=True)
    username = db.Column(db.String(80), unique=True, nullable=False, index=True)
    password_hash = db.Column(db.String(255), nullable=False)
    
    # Profile
    first_name = db.Column(db.String(50))
    last_name = db.Column(db.String(50))
    bio = db.Column(db.String(200))
    location = db.Column(db.String(100))
    birth_date = db.Column(db.String(20))
    profile_image = db.Column(db.Text)
    profile_image_color = db.Column(db.String(7), default='#10B981')
    
    # Education & Personal
    university = db.Column(db.String(200))
    faculty = db.Column(db.String(200))
    department = db.Column(db.String(200))
    student_no = db.Column(db.String(50))
    class_year = db.Column(db.String(10))
    graduation_status = db.Column(db.String(20), default='student')
    gender = db.Column(db.String(10))
    
    # Status
    role = db.Column(db.String(20), default='user', nullable=False)
    is_active = db.Column(db.Boolean, default=True, nullable=False)
    is_verified = db.Column(db.Boolean, default=False, nullable=False)
    email_notifications_enabled = db.Column(db.Boolean, default=True, nullable=False)
    is_2fa_enabled = db.Column(db.Boolean, default=False, nullable=False)
    push_2fa_enabled = db.Column(db.Boolean, default=False, nullable=False)  # Mobil bildirim ile 2FA onayı
    two_fa_method = db.Column(db.String(20), default='email', nullable=False)  # 2FA doğrulama yöntemi: email, telegram, push
    last_telegram_activity_at = db.Column(db.DateTime, default=datetime.utcnow)  # Son telegram aktivite tarihi

    # Statistics
    streak_count = db.Column(db.Integer, default=0)
    total_reads = db.Column(db.Integer, default=0)
    quran_points = db.Column(db.Integer, default=0)  # Quran API özel puan sistemi (Toplam)
    quran_points_daily = db.Column(db.Integer, default=0)
    quran_points_weekly = db.Column(db.Integer, default=0)
    quran_points_monthly = db.Column(db.Integer, default=0)
    
    last_quran_daily_reset = db.Column(db.DateTime, default=datetime.utcnow)
    last_quran_weekly_reset = db.Column(db.DateTime, default=datetime.utcnow)
    last_quran_monthly_reset = db.Column(db.DateTime, default=datetime.utcnow)
    
    private_profile = db.Column(db.Boolean, default=True)
    
    # Timestamps & Registration Info
    join_date = db.Column(db.DateTime, default=datetime.utcnow, nullable=False)
    registration_source = db.Column(db.String(50), nullable=True, index=True) # FİKİR-Web-App, FİKİR-Quran-API, FİKİR-Mobile-App
    registration_ua = db.Column(db.String(255), nullable=True) # User-Agent
    registration_ip = db.Column(db.String(45), nullable=True)  # IPv4 or IPv6
    last_login_date = db.Column(db.DateTime)
    last_login_ua = db.Column(db.String(255), nullable=True)
    last_login_ip = db.Column(db.String(45), nullable=True)
    # Security & API
    push_token = db.Column(db.String(255), nullable=True)
    api_key = db.Column(db.String(80), unique=True, index=True, nullable=True)
    api_permissions = db.Column(db.JSON, nullable=True)
    google_id = db.Column(db.String(100), unique=True, index=True, nullable=True)
    github_id = db.Column(db.String(100), unique=True, index=True, nullable=True)
    apple_id = db.Column(db.String(100), unique=True, index=True, nullable=True)
    discord_id = db.Column(db.String(100), unique=True, index=True, nullable=True)
    device_limit = db.Column(db.Integer, default=5, nullable=False)  # Max concurrent devices (0 = unlimited)

    # Telegram Integration
    telegram_id = db.Column(db.String(50), unique=True, index=True, nullable=True)
    telegram_otp = db.Column(db.String(128), index=True, nullable=True)
    telegram_otp_expires_at = db.Column(db.DateTime, nullable=True)

    # Relationships
    sessions = db.relationship('UserSession', back_populates='user', lazy='dynamic', cascade='all, delete-orphan')
    
    def set_password(self, password):
        """Şifreyi hash'le ve kaydet - bcrypt kullanarak"""
        if not BCRYPT_AVAILABLE:
            raise ImportError("bcrypt not installed")
        if isinstance(password, str):
            password = password.encode('utf-8')
        salt = bcrypt.gensalt()
        self.password_hash = bcrypt.hashpw(password, salt).decode('utf-8')
    
    def get_current_limits(self):
        """Kullanıcının puanına/seviyesine göre güncel istek limitlerini döner"""
        # 🚀 SINIRSIZLIK KONTROLLERİ (Admin veya özel izinli)
        if (self.role in ['admin', 'super_admin'] or 
            (self.api_permissions and self.api_permissions.get('unlimited'))):
            return 0, 0 # Sınırsız
            
        points = self.quran_points or 0
        
        # 1. Master ve Üstü (Üstat, Müfekkir) -> Tamamen Sınırsız
        if points >= 10000:
            return 0, 0
            
        # 2. Alim (Scholar) -> Saatlik Sınırsız, Dakikalık 400
        if points >= 5000:
            return 400, 0
            
        # 3. Kaşif (Explorer) -> 200/dk, 2000/sa
        if points >= 1000:
            return 200, 2000
            
        # 4. Çömez (Novice) -> Varsayılan: 100/dk, 1000/sa
        return 100, 1000

    def check_password(self, password):
        """Şifreyi kontrol et - bcrypt kullanarak ($2a$ formatı)"""
        import logging
        logger = logging.getLogger(__name__)
        
        if not BCRYPT_AVAILABLE:
            logger.error("❌ bcrypt not installed")
            return False
        
        try:
            if isinstance(password, str):
                password_bytes = password.encode('utf-8')
            else:
                password_bytes = password
                
            if isinstance(self.password_hash, str):
                password_hash = self.password_hash.encode('utf-8')
            else:
                password_hash = self.password_hash
            
            return bcrypt.checkpw(password_bytes, password_hash)
        except Exception as e:
            logger.error(f"❌ [PASSWORD CHECK] Error: {e}")
            return False

    # Property aliases
    @property
    def full_name(self):
        return f"{self.first_name} {self.last_name}" if self.first_name else self.username

    @property
    def profile_picture(self):
        return self.profile_image

    @property
    def is_admin(self):
        return self.role in ['admin', 'super_admin']
    
    @property
    def is_super_admin(self):
        return self.role == 'super_admin'
    
    @property
    def has_password(self):
        """Kullanıcının gerçek bir şifresi olup olmadığını kontrol et (OAuth kullanıcıları için)"""
        return self.password_hash and not self.password_hash.startswith('google_oauth_')
    
    def to_dict(self, include_private=False):
        """Kullanıcı bilgilerini dictionary'ye çevir"""
        data = {
            'id': self.id,
            'username': self.username,
            'email': self.email if include_private else None,
            'first_name': self.first_name,
            'last_name': self.last_name,
            'full_name': self.full_name,
            'bio': self.bio,
            'location': self.location,
            'profile_picture': self.profile_picture,
            'profileImage': self.profile_image,
            'profile_image_color': self.profile_image_color,
            'birth_date': self.birth_date,
            'university': self.university,
            'faculty': self.faculty,
            'department': self.department,
            'student_no': self.student_no,
            'class_year': self.class_year,
            'graduation_status': self.graduation_status,
            'gender': self.gender,
            'role': self.role,
            'is_active': self.is_active,
            'is_verified': self.is_verified,
            'has_password': self.has_password,
            'is_2fa_enabled': self.is_2fa_enabled,
            'twoFactorEnabled': self.is_2fa_enabled,
            'push_2fa_enabled': self.push_2fa_enabled,
            'two_fa_method': self.two_fa_method,
            'last_telegram_activity_at': self.last_telegram_activity_at.isoformat() if self.last_telegram_activity_at else None,
            'telegram_id': self.telegram_id,
            'private_profile': self.private_profile,
            'streak_count': self.streak_count,
            'total_reads': self.total_reads,
            'quran_points': self.quran_points or 0,
            'quran_points_daily': self.quran_points_daily or 0,
            'quran_points_weekly': self.quran_points_weekly or 0,
            'quran_points_monthly': self.quran_points_monthly or 0,
            'join_date': self.join_date.isoformat() if self.join_date else None,
            'last_login_date': self.last_login_date.isoformat() if self.last_login_date else None,
            'push_token': self.push_token if include_private else None,
            'api_key': self.api_key if include_private else None,
            'api_permissions': self.api_permissions if include_private else None,
            'telegram_link_meta': self.api_permissions.get('telegram_link_meta') if self.api_permissions else None,
            'device_limit': self.device_limit if include_private else None,
            'google_id': self.google_id if include_private else None,
            'github_id': self.github_id if include_private else None,
            'apple_id': self.apple_id if include_private else None,
            'discord_id': self.discord_id if include_private else None
        }
        
        # İstatistikleri ekle
        stats = UserStats.query.filter_by(user_id=self.id).first()
        if stats:
            data['stats'] = stats.to_dict()
        
        return data
    
    def __repr__(self):
        return f'<User {self.username}>'


class UserStats(db.Model):
    """Kullanıcı istatistikleri ve gizlilik ayarları"""
    __tablename__ = 'user_stats'
    __table_args__ = {'extend_existing': True}
    
    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey('user.id'), nullable=False, unique=True)
    
    # Aktivite istatistikleri
    activities_joined = db.Column(db.Integer, default=0)
    activities_created = db.Column(db.Integer, default=0)
    total_points = db.Column(db.Integer, default=0)
    
    # Hatim istatistikleri
    hatim_completed = db.Column(db.Integer, default=0)
    pages_read = db.Column(db.Integer, default=0)
    
    # Kaza namazı istatistikleri
    qada_prayers_completed = db.Column(db.Integer, default=0)
    
    # ========== YENİ: Detaylı İstatistikler ==========
    
    # Uygulama kullanım istatistikleri
    total_app_opens = db.Column(db.Integer, default=0)  # Toplam açılış sayısı
    daily_app_opens = db.Column(db.Integer, default=0)  # Bugünkü açılış sayısı
    monthly_app_opens = db.Column(db.Integer, default=0)  # Bu ayki açılış sayısı
    total_time_spent = db.Column(db.Integer, default=0)  # Toplam kullanım süresi (saniye)
    daily_time_spent = db.Column(db.Integer, default=0)  # Bugünkü kullanım süresi (saniye)
    monthly_time_spent = db.Column(db.Integer, default=0)  # Bu ayki kullanım süresi (saniye)
    last_daily_reset = db.Column(db.Date)  # Günlük sayaç son sıfırlama
    last_monthly_reset = db.Column(db.Date)  # Aylık sayaç son sıfırlama
    
    # Tespih istatistikleri
    total_tasbih_count = db.Column(db.Integer, default=0)  # Toplam tespih sayısı
    daily_tasbih_count = db.Column(db.Integer, default=0)  # Bugünkü tespih sayısı
    monthly_tasbih_count = db.Column(db.Integer, default=0)  # Bu ayki tespih sayısı
    tasbih_sessions = db.Column(db.Integer, default=0)  # Toplam tespih oturumu
    tasbih_time_spent = db.Column(db.Integer, default=0)  # Tespih'te geçirilen toplam süre (saniye)
    
    # Kuran okuma istatistikleri
    total_quran_reads = db.Column(db.Integer, default=0)  # Toplam sure/sayfa okuma
    daily_quran_reads = db.Column(db.Integer, default=0)  # Bugünkü sure/sayfa okuma
    monthly_quran_reads = db.Column(db.Integer, default=0)  # Bu ayki sure/sayfa okuma
    quran_time_spent = db.Column(db.Integer, default=0)  # Kuran'da geçirilen toplam süre (saniye)
    quran_pages_read = db.Column(db.Integer, default=0)  # Okunan toplam sayfa
    quran_surahs_read = db.Column(db.Integer, default=0)  # Okunan toplam sure
    
    # Dua istatistikleri
    total_dua_reads = db.Column(db.Integer, default=0)  # Toplam dua okuma
    daily_dua_reads = db.Column(db.Integer, default=0)  # Bugünkü dua okuma
    monthly_dua_reads = db.Column(db.Integer, default=0)  # Bu ayki dua okuma
    
    # Namaz takibi istatistikleri
    prayers_tracked = db.Column(db.Integer, default=0)  # Takip edilen namaz sayısı
    prayers_on_time = db.Column(db.Integer, default=0)  # Vaktinde kılınan namaz sayısı
    
    # Seri/Streak bilgileri
    current_streak = db.Column(db.Integer, default=0)  # Mevcut seri
    longest_streak = db.Column(db.Integer, default=0)  # En uzun seri
    last_activity_date = db.Column(db.Date)  # Son aktivite tarihi
    
    # AI Analiz Takibi
    last_ai_analysis_date = db.Column(db.Date) # Son AI analiz tarihi
    last_ai_analysis_text = db.Column(db.Text) # Son AI analiz metni
    daily_ai_analysis_count = db.Column(db.Integer, default=0) # Bugün yapılan analiz sayısı
    daily_ai_chat_count = db.Column(db.Integer, default=0) # Bugün yapılan chat sayısı
    
    # ========== Gizlilik ayarları ==========
    is_username_visible = db.Column(db.Boolean, default=True)
    is_name_visible = db.Column(db.Boolean, default=True)
    is_location_visible = db.Column(db.Boolean, default=False)
    is_birth_date_visible = db.Column(db.Boolean, default=False)
    is_bio_visible = db.Column(db.Boolean, default=True)
    allow_emails = db.Column(db.Boolean, default=True)
    is_online_visible = db.Column(db.Boolean, default=True)
    is_private = db.Column(db.Boolean, default=False)
    
    # Timestamps
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    updated_at = db.Column(db.DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)
    
    def reset_daily_stats_if_needed(self):
        """Günlük istatistikleri gerekirse sıfırla"""
        today = datetime.utcnow().date()
        if self.last_daily_reset != today:
            self.daily_app_opens = 0
            self.daily_time_spent = 0
            self.daily_tasbih_count = 0
            self.daily_quran_reads = 0
            self.daily_dua_reads = 0
            self.daily_ai_analysis_count = 0
            self.daily_ai_chat_count = 0
            self.last_daily_reset = today
    
    def reset_monthly_stats_if_needed(self):
        """Aylık istatistikleri gerekirse sıfırla (her ayın 1'inde)"""
        today = datetime.utcnow().date()
        if self.last_monthly_reset is None or (today.year != self.last_monthly_reset.year or today.month != self.last_monthly_reset.month):
            self.monthly_app_opens = 0
            self.monthly_time_spent = 0
            self.monthly_tasbih_count = 0
            self.monthly_quran_reads = 0
            self.monthly_dua_reads = 0
            self.last_monthly_reset = today
    
    def update_streak(self):
        """Seriyi güncelle"""
        today = datetime.utcnow().date()
        if self.last_activity_date:
            days_diff = (today - self.last_activity_date).days
            if days_diff == 1:
                # Ardışık gün - seriyi artır
                self.current_streak += 1
            elif days_diff > 1:
                # Seri bozuldu
                self.current_streak = 1
            # days_diff == 0 ise aynı gün, seriyi değiştirme
        else:
            self.current_streak = 1
        
        # En uzun seriyi güncelle
        if self.current_streak > self.longest_streak:
            self.longest_streak = self.current_streak
        
        self.last_activity_date = today
    
    def to_dict(self):
        """İstatistikleri dictionary'ye çevir"""
        return {
            'activities_joined': self.activities_joined,
            'activities_created': self.activities_created,
            'total_points': self.total_points,
            'hatim_completed': self.hatim_completed,
            'pages_read': self.pages_read,
            'qada_prayers_completed': self.qada_prayers_completed,
            'privacy': {
                'username_visible': self.is_username_visible,
                'name_visible': self.is_name_visible,
                'location_visible': self.is_location_visible,
                'birth_date_visible': self.is_birth_date_visible,
                'bio_visible': self.is_bio_visible
            }
        }
    
    def to_full_stats_dict(self):
        """Tüm istatistikleri dictionary'ye çevir (detaylı görünüm için)"""
        return {
            # Temel istatistikler
            'activities_joined': self.activities_joined or 0,
            'activities_created': self.activities_created or 0,
            'total_points': self.total_points or 0,
            'hatim_completed': self.hatim_completed or 0,
            'pages_read': self.pages_read or 0,
            'qada_prayers_completed': self.qada_prayers_completed or 0,
            
            # Uygulama kullanımı
            'app_usage': {
                'total_opens': self.total_app_opens or 0,
                'daily_opens': self.daily_app_opens or 0,
                'monthly_opens': self.monthly_app_opens or 0,
                'total_time_minutes': (self.total_time_spent or 0) // 60,
                'daily_time_minutes': (self.daily_time_spent or 0) // 60,
                'monthly_time_minutes': (self.monthly_time_spent or 0) // 60,
            },
            
            # Tespih
            'tasbih': {
                'total_count': self.total_tasbih_count or 0,
                'daily_count': self.daily_tasbih_count or 0,
                'monthly_count': self.monthly_tasbih_count or 0,
                'sessions': self.tasbih_sessions or 0,
                'time_spent_minutes': (self.tasbih_time_spent or 0) // 60,
            },
            
            # Kuran
            'quran': {
                'total_reads': self.total_quran_reads or 0,
                'daily_reads': self.daily_quran_reads or 0,
                'monthly_reads': self.monthly_quran_reads or 0,
                'time_spent_minutes': (self.quran_time_spent or 0) // 60,
                'pages_read': self.quran_pages_read or 0,
                'surahs_read': self.quran_surahs_read or 0,
            },
            
            # Dua
            'dua': {
                'total_reads': self.total_dua_reads or 0,
                'daily_reads': self.daily_dua_reads or 0,
                'monthly_reads': self.monthly_dua_reads or 0,
            },
            
            # Namaz
            'prayers': {
                'tracked': self.prayers_tracked or 0,
                'on_time': self.prayers_on_time or 0,
            },
            
            # Seri
            'streak': {
                'current': self.current_streak or 0,
                'longest': self.longest_streak or 0,
                'last_activity': self.last_activity_date.isoformat() if self.last_activity_date else None,
            }
        }
    
    def __repr__(self):
        return f'<UserStats user_id={self.user_id}>'


class UserActivityLog(db.Model):
    """Kullanıcı aktivite günlüğü - Grafik verileri için"""
    __tablename__ = 'user_activity_log'
    __table_args__ = {'extend_existing': True}
    
    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey('user.id'), nullable=False, index=True)
    date = db.Column(db.Date, nullable=False, index=True)
    
    # Günlük istatistikler
    app_opens = db.Column(db.Integer, default=0)
    time_spent = db.Column(db.Integer, default=0)  # saniye
    tasbih_count = db.Column(db.Integer, default=0)
    quran_reads = db.Column(db.Integer, default=0)
    dua_reads = db.Column(db.Integer, default=0)
    prayers_tracked = db.Column(db.Integer, default=0)
    
    # Timestamps
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    updated_at = db.Column(db.DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)
    
    # Unique constraint ve composite index
    __table_args__ = (
        db.Index('idx_user_activity_log_user_date', 'user_id', 'date'),  # Composite index
        db.UniqueConstraint('user_id', 'date', name='uq_user_activity_log'),
        {'extend_existing': True}
    )
    
    def to_dict(self):
        return {
            'date': self.date.isoformat() if self.date else None,
            'appOpens': self.app_opens or 0,
            'timeSpentMinutes': (self.time_spent or 0) // 60,
            'tasbihCount': self.tasbih_count or 0,
            'quranReads': self.quran_reads or 0,
            'duaReads': self.dua_reads or 0,
            'prayersTracked': self.prayers_tracked or 0,
        }
    
    def __repr__(self):
        return f'<UserActivityLog user_id={self.user_id} date={self.date}>'


class UserQada(db.Model):
    """Kaza namazı yapılandırması"""
    __tablename__ = 'user_qada'
    __table_args__ = {'extend_existing': True}
    
    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey('user.id'), nullable=False, unique=True)
    
    # Baluh yaşı (ergenlik yaşı)
    baluh_year = db.Column(db.Integer)
    baluh_month = db.Column(db.Integer)
    
    # Aralıklar (intervals) - JSON formatında saklanacak
    intervals = db.Column(db.JSON)
    
    # Seçilen mod (easy, medium, hard)
    selected_mode = db.Column(db.String(20), default='medium')
    
    # Hesaplanmış veriler
    total_missed_days = db.Column(db.Integer, default=0)
    total_rakats_needed = db.Column(db.Integer, default=0)
    daily_capacity = db.Column(db.Integer, default=0)
    estimated_end_date = db.Column(db.String(50))  # ISO date string
    
    # Timestamps
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    updated_at = db.Column(db.DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)
    
    # ✅ RELATIONSHIP KALDIRILDI - Manuel query: user = db.session.get(User, qada.user_id)
    
    def to_dict(self):
        """Yapılandırmayı dictionary'ye çevir"""
        return {
            'id': self.id,
            'userId': self.user_id,
            'baluhAge': {
                'year': self.baluh_year,
                'month': self.baluh_month
            },
            'intervals': self.intervals or [],
            'selectedMode': self.selected_mode,
            'qadaData': {
                'totalMissedDays': self.total_missed_days,
                'totalRakatsNeeded': self.total_rakats_needed
            },
            'completion': {
                'dailyCapacity': self.daily_capacity,
                'estimatedEndDate': self.estimated_end_date
            }
        }
    
    def __repr__(self):
        return f'<UserQada user_id={self.user_id}>'


class UserQadaDaily(db.Model):
    """Günlük kaza namazı kayıtları"""
    __tablename__ = 'user_qada_daily'
    
    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey('user.id'), nullable=False)
    date = db.Column(db.String(10), nullable=False)  # YYYY-MM-DD formatında
    
    # Günlük veriler (JSON formatında - route'da daily_data olarak kullanılıyor)
    daily_data = db.Column(db.JSON)  # Her namaz için completedRakats bilgisi
    extra_rakats = db.Column(db.JSON)  # Ekstra rekatlar
    
    # Günlük rakats (alternatif kullanım için)
    fajr_rakats = db.Column(db.Integer, default=0)
    dhuhr_rakats = db.Column(db.Integer, default=0)
    asr_rakats = db.Column(db.Integer, default=0)
    maghrib_rakats = db.Column(db.Integer, default=0)
    isha_rakats = db.Column(db.Integer, default=0)
    
    # Toplam
    total_rakats = db.Column(db.Integer, default=0)
    total_rakats_today = db.Column(db.Integer, default=0)  # Route'da kullanılıyor
    
    # Timestamps
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    updated_at = db.Column(db.DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)
    
    # Unique constraint ve composite index
    __table_args__ = (
        db.Index('idx_user_qada_daily_user_date', 'user_id', 'date'),  # Composite index
        db.UniqueConstraint('user_id', 'date', name='uq_user_qada_daily'),
        {'extend_existing': True}
    )
    
    # ✅ RELATIONSHIP KALDIRILDI - Manuel query: user = db.session.get(User, daily.user_id)
    
    def to_dict(self):
        """Günlük kaydı dictionary'ye çevir"""
        return {
            'id': self.id,
            'userId': self.user_id,
            'date': self.date,
            'rakats': {
                'fajr': self.fajr_rakats,
                'dhuhr': self.dhuhr_rakats,
                'asr': self.asr_rakats,
                'maghrib': self.maghrib_rakats,
                'isha': self.isha_rakats
            },
            'totalRakats': self.total_rakats
        }
    
    def __repr__(self):
        return f'<UserQadaDaily user_id={self.user_id} date={self.date}>'


class UserPrayerDaily(db.Model):
    """Günlük namaz takibi - Her vakit için sünnet, farz, son sünnet ayrı"""
    __tablename__ = 'user_prayer_daily'
    __table_args__ = {'extend_existing': True}
    
    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey('user.id'), nullable=False, index=True)
    date = db.Column(db.String(10), nullable=False, index=True)  # YYYY-MM-DD formatında
    
    # Her vakit için sünnet, farz, son sünnet (JSON formatında)
    # Örnek: {"Fajr": {"sunnah_before": 2, "fard": 2, "sunnah_after": 0}, ...}
    prayers = db.Column(db.JSON, default={})
    
    # Kaza namazları (sadece farzlar) - JSON formatında
    # Örnek: {"Fajr": 2, "Dhuhr": 4, ...}
    qada_prayers = db.Column(db.JSON, default={})
    
    # Timestamps
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    updated_at = db.Column(db.DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)
    
    # Unique constraint ve composite index: bir kullanıcı için bir günde sadece bir kayıt
    # Composite index: user_id + date birlikte sorgulanıyor (performans için kritik)
    __table_args__ = (
        db.Index('idx_user_prayer_daily_user_date', 'user_id', 'date'),  # Composite index
        db.UniqueConstraint('user_id', 'date', name='uq_user_prayer_daily'),
        {'extend_existing': True}
    )
    
    def to_dict(self):
        """Günlük namaz kaydını dictionary'ye çevir"""
        return {
            'id': self.id,
            'userId': self.user_id,
            'date': self.date,
            'prayers': self.prayers or {},
            'qadaPrayers': self.qada_prayers or {},
        }
    
    def __repr__(self):
        return f'<UserPrayerDaily user_id={self.user_id} date={self.date}>'


class Badge(db.Model):
    """Rozet tanımları"""
    __tablename__ = 'badge'
    __table_args__ = {'extend_existing': True}
    
    id = db.Column(db.Integer, primary_key=True)
    criteria = db.Column(db.String(50), unique=True, nullable=False)  # first_login, streak_3, etc.
    name = db.Column(db.String(100), nullable=False)
    icon = db.Column(db.String(10))  # Emoji veya icon
    description = db.Column(db.Text)
    points = db.Column(db.Integer, default=50)  # Rozet kazanınca verilecek puan
    category = db.Column(db.String(20), default='standard')  # standard, medium, legendary
    
    # Timestamps
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    updated_at = db.Column(db.DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)
    
    # ✅ RELATIONSHIP KALDIRILDI - Manuel query: user_badges = UserBadge.query.filter_by(badge_id=badge.id).all()
    
    def to_dict(self):
        """Rozeti dictionary'ye çevir"""
        return {
            'id': self.id,
            'criteria': self.criteria,
            'name': self.name,
            'icon': self.icon,
            'description': self.description,
            'points': self.points,
            'category': self.category
        }
    
    def __repr__(self):
        return f'<Badge {self.criteria}>'


class UserBadge(db.Model):
    """Kullanıcı rozetleri"""
    __tablename__ = 'user_badge'
    __table_args__ = {'extend_existing': True}
    
    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey('user.id'), nullable=False)
    badge_id = db.Column(db.Integer, db.ForeignKey('badge.id'), nullable=False)
    
    # Timestamps
    earned_at = db.Column(db.DateTime, default=datetime.utcnow, nullable=False)
    is_celebrated = db.Column(db.Boolean, default=False)
    
    # Unique constraint: bir kullanıcı aynı rozeti sadece bir kez kazanabilir
    __table_args__ = (
        db.UniqueConstraint('user_id', 'badge_id', name='uq_user_badge'),
        {'extend_existing': True}
    )
    
    # ✅ RELATIONSHIP KALDIRILDI - Manuel query: user = db.session.get(User, user_badge.user_id)
    
    def to_dict(self):
        """Kullanıcı rozetini dictionary'ye çevir"""
        return {
            'id': self.id,
            'userId': self.user_id,
            'badgeId': self.badge_id,
            'earnedAt': self.earned_at.isoformat() if self.earned_at else None,
            'badge': self.badge.to_dict() if self.badge else None
        }
    
    def __repr__(self):
        return f'<UserBadge user_id={self.user_id} badge_id={self.badge_id}>'


class ApiPermission(db.Model):
    """Kullanıcının public FİKİR API için sahip olduğu yetkiler"""
    __tablename__ = 'api_permission'
    __table_args__ = {'extend_existing': True}
    
    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey('user.id'), nullable=False, unique=True)
    
    perm_read = db.Column(db.Boolean, default=True)
    perm_audio = db.Column(db.Boolean, default=True)
    perm_stats = db.Column(db.Boolean, default=False)

    rate_limit_per_minute = db.Column(db.Integer, default=100, nullable=False)   # 0 = sınırsız
    rate_limit_per_hour   = db.Column(db.Integer, default=1000, nullable=False)  # 0 = sınırsız

    updated_at = db.Column(db.DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)
    
    def to_dict(self):
        return {
            'read':                self.perm_read,
            'audio':               self.perm_audio,
            'stats':               self.perm_stats,
            'rateLimitPerMinute':  self.rate_limit_per_minute,
            'rateLimitPerHour':    self.rate_limit_per_hour,
        }
        

class ApiRequestLog(db.Model):
    """Geliştirici API'sine yapılan her bir isteğin günlüğü (Statistics için)"""
    __tablename__ = 'api_request_log'
    __table_args__ = {'extend_existing': True}
    
    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey('user.id'), nullable=True, index=True)
    
    endpoint = db.Column(db.String(255), nullable=False)
    method = db.Column(db.String(10), nullable=False)
    status_code = db.Column(db.Integer, nullable=False)
    response_time_ms = db.Column(db.Integer, nullable=False)
    ip_address = db.Column(db.String(45), nullable=True)
    
    created_at = db.Column(db.DateTime, default=datetime.utcnow, index=True)
    
    def to_dict(self):
        return {
            'id': self.id,
            'user_id': self.user_id,
            'endpoint': self.endpoint,
            'method': self.method,
            'status': self.status_code,
            'duration': self.response_time_ms,
            'time': self.created_at.isoformat()
        }


class ApiIncident(db.Model):
    """Sistem olayları ve kesinti geçmişi"""
    __tablename__ = 'api_incident'
    __table_args__ = {'extend_existing': True}
    
    id = db.Column(db.Integer, primary_key=True)
    type = db.Column(db.String(20), default='info') # critical, warning, info
    title_tr = db.Column(db.String(255), nullable=False)
    title_en = db.Column(db.String(255), nullable=False)
    title_ar = db.Column(db.String(255), nullable=True)
    message_tr = db.Column(db.Text)
    message_en = db.Column(db.Text)
    message_ar = db.Column(db.Text)
    status = db.Column(db.String(20), default='resolved') # ongoing, resolved, scheduled
    impacted_service = db.Column(db.String(100))
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    resolved_at = db.Column(db.DateTime, nullable=True)
    
    def to_dict(self, lang='tr'):
        title = getattr(self, f'title_{lang}', self.title_en) or self.title_en
        message = getattr(self, f'message_{lang}', self.message_en) or self.message_en
        return {
            'id': self.id,
            'type': self.type,
            'title': title,
            'message': message,
            'status': self.status,
            'service': self.impacted_service,
            'date': self.created_at.isoformat(),
            'resolvedAt': self.resolved_at.isoformat() if self.resolved_at else None
        }


class UserBook(db.Model):
    """Kullanıcının kütüphane kitaplarını okuma durumu"""
    __tablename__ = 'user_book'
    __table_args__ = {'extend_existing': True}
    
    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey('user.id'), nullable=False, index=True)
    
    # Kitap referansı (catalog.json içindeki ID)
    book_id = db.Column(db.String(50), nullable=False, index=True)
    
    # Durum: 'reading', 'completed' vb.
    status = db.Column(db.String(20), default='reading')
    
    # İsteğe bağlı: Kaldığı sayfa / İlerleme
    pages_read = db.Column(db.Integer, default=0)
    
    # Timestamps
    started_at = db.Column(db.DateTime, default=datetime.utcnow)
    completed_at = db.Column(db.DateTime, nullable=True)
    last_read_at = db.Column(db.DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)
    
    __table_args__ = (
        db.UniqueConstraint('user_id', 'book_id', name='uq_user_book'),
        {'extend_existing': True}
    )
    
    def to_dict(self):
        return {
            'id': self.id,
            'userId': self.user_id,
            'bookId': self.book_id,
            'status': self.status,
            'pagesRead': self.pages_read,
            'startedAt': self.started_at.isoformat() if self.started_at else None,
            'completedAt': self.completed_at.isoformat() if self.completed_at else None,
            'lastReadAt': self.last_read_at.isoformat() if self.last_read_at else None
        }

class UserSession(db.Model):
    """Aktif kullanıcı oturumları ve cihaz takibi (Geliştirilmiş)"""
    __tablename__ = 'user_session'
    __table_args__ = {'extend_existing': True}
    
    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey('user.id'), nullable=False, index=True)
    
    # === Temel Cihaz Bilgileri ===
    device_id = db.Column(db.String(255), nullable=True, index=True)  # Telefonun benzersiz kimliği
    device_name = db.Column(db.String(255), nullable=True)  # "Chrome 120 • Windows 11 • Unknown Device"
    device_type = db.Column(db.String(50), default='unknown')  # 'phone', 'tablet', 'desktop', 'unknown'
    client_type = db.Column(db.String(50), default='web')  # 'mobile', 'web', 'admin'
    
    # === Browser Bilgisi ===
    browser = db.Column(db.String(100), nullable=True)  # "Chrome", "Safari", "Firefox"
    browser_version = db.Column(db.String(50), nullable=True)  # "120.0.0.0"
    
    # === OS Bilgisi ===
    os = db.Column(db.String(100), nullable=True)  # "Windows", "iOS", "Android"
    os_version = db.Column(db.String(50), nullable=True)  # "11", "15.0"
    
    # === Ağ Bilgileri ===
    ip_address = db.Column(db.String(45), nullable=True, index=True)  # IPv4 veya IPv6
    user_agent = db.Column(db.Text, nullable=True)  # Ham User-Agent (ilk 500 char)
    
    # === Konum Bilgisi ===
    location = db.Column(db.String(255), nullable=True)  # Görüntü: "Keçiören, Ankara • Türkiye"
    country = db.Column(db.String(100), nullable=True)  # "Türkiye"
    country_code = db.Column(db.String(5), nullable=True)  # "TR"
    city = db.Column(db.String(100), nullable=True)  # "Ankara"
    district = db.Column(db.String(100), nullable=True)  # "Keçiören" (ilçe/semt)
    isp = db.Column(db.String(150), nullable=True)  # "Vodafone"
    
    # === GPS Koordinatları (Mobil cihazdan gelen kesin konum) ===
    latitude = db.Column(db.Float, nullable=True)   # Enlem (ör: 39.9334)
    longitude = db.Column(db.Float, nullable=True)  # Boylam (ör: 32.8597)
    location_source = db.Column(db.String(20), nullable=True)  # 'gps', 'ip', 'timezone'
    
    # === Güvenlik Flags ===
    is_new_device = db.Column(db.Boolean, default=True)  # İlk giriş?
    is_suspicious = db.Column(db.Boolean, default=False)  # Şüpheli giriş?
    is_vpn = db.Column(db.Boolean, default=False)  # VPN kullanıyor mu?
    is_proxy = db.Column(db.Boolean, default=False)  # Proxy kullanıyor mu?
    email_notification_sent = db.Column(db.Boolean, default=False)  # Email gönderildi mi?
    
    # === Durum ===
    is_active = db.Column(db.Boolean, default=True, index=True)
    logout_reason = db.Column(db.String(255), nullable=True)  # Çıkış nedeni
    
    # === Zaman ===
    created_at = db.Column(db.DateTime, default=datetime.utcnow, index=True)
    last_active_at = db.Column(db.DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)
    
    # === İlişkiler ===
    user = db.relationship('User', back_populates='sessions')
    
    def to_dict(self, include_sensitive=False):
        """Session'ı dict'e çevir"""
        data = {
            'id': self.id,
            'device_id': self.device_id if include_sensitive else None,
            'device_name': self.device_name,
            'device_type': self.device_type,
            'client_type': self.client_type,
            'browser': self.browser,
            'browser_version': self.browser_version,
            'os': self.os,
            'os_version': self.os_version,
            'ip_address': self.ip_address[-8:] if self.ip_address and not include_sensitive else self.ip_address,  # Son 8 karakter göster
            'location': self.location,
            'country': self.country,
            'city': self.city,
            'district': self.district,
            'location_source': self.location_source,
            'is_new_device': self.is_new_device,
            'is_suspicious': self.is_suspicious,
            'is_vpn': self.is_vpn,
            'is_active': self.is_active,
            'created_at': self.created_at.isoformat() if self.created_at else None,
            'last_active_at': self.last_active_at.isoformat() if self.last_active_at else None
        }
        return data
    
    def __repr__(self):
        return f'<UserSession {self.id}: {self.device_name} ({self.client_type}))>'

class BlacklistedToken(db.Model):
    """İptal edilen ve bir daha asla kullanılmaması gereken API anahtarları"""
    __tablename__ = 'blacklisted_token'
    
    id = db.Column(db.Integer, primary_key=True)
    token = db.Column(db.String(100), unique=True, index=True, nullable=False)
    revoked_at = db.Column(db.DateTime, default=datetime.utcnow)
    reason = db.Column(db.String(255), nullable=True)
    
    def __repr__(self):
        return f'<BlacklistedToken {self.token}>'


class QrLoginSession(db.Model):
    """Oturum açma işlemleri için geçici QR kodları"""
    __tablename__ = 'qr_login_session'
    
    id = db.Column(db.Integer, primary_key=True)
    qr_token = db.Column(db.String(120), unique=True, nullable=False, index=True)
    
    # Durum: 'pending', 'scanned', 'approved', 'rejected', 'expired'
    status = db.Column(db.String(50), default='pending')
    
    # Web İstemci Bilgileri
    web_ip = db.Column(db.String(45), nullable=True)
    web_user_agent = db.Column(db.Text, nullable=True)
    
    # Mobil Cihaz Bilgileri
    mobile_ip = db.Column(db.String(45), nullable=True)
    mobile_device_name = db.Column(db.String(255), nullable=True)
    
    # Giriş Bilgileri (Gömülü alanlar için)
    email = db.Column(db.String(120), nullable=True)
    password_hash = db.Column(db.String(255), nullable=True) # Güvenli şifre hash'i veya token
    two_factor_code = db.Column(db.String(10), nullable=True)
    cloudflare_trust_token = db.Column(db.String(255), nullable=True)
    
    # Sonuç
    user_id = db.Column(db.Integer, db.ForeignKey('user.id'), nullable=True)
    auth_token = db.Column(db.Text, nullable=True) # Web client için üretilen JWT auth token'ı
    
    expires_at = db.Column(db.DateTime, nullable=False)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    
    def is_expired(self):
        return datetime.utcnow() > self.expires_at
    
    def to_dict(self):
        return {
            'qr_token': self.qr_token,
            'status': self.status,
            'web_ip': self.web_ip,
            'expires_in': max(0, int((self.expires_at - datetime.utcnow()).total_seconds())),
            'is_expired': self.is_expired()
        }


class PushApprovalRequest(db.Model):
    """Mobil Push Notification ile 2FA Onay İsteği"""
    __tablename__ = 'push_approval_request'
    __table_args__ = {'extend_existing': True}

    id = db.Column(db.Integer, primary_key=True)
    request_id = db.Column(db.String(64), unique=True, nullable=False, index=True)
    user_id = db.Column(db.Integer, db.ForeignKey('user.id'), nullable=False, index=True)

    # İstek detayları
    status = db.Column(db.String(20), default='pending')  # pending, approved, rejected, expired
    device_info = db.Column(db.Text)  # JSON: {browser, os, ip, location}
    web_ip = db.Column(db.String(45))

    # Sonuç
    auth_token = db.Column(db.Text, nullable=True)  # Onaylanırsa üretilen JWT auth token'ı
    session_id = db.Column(db.Integer, nullable=True)

    expires_at = db.Column(db.DateTime, nullable=False)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    responded_at = db.Column(db.DateTime, nullable=True)

    def is_expired(self):
        return datetime.utcnow() > self.expires_at

    def to_dict(self):
        return {
            'request_id': self.request_id,
            'status': self.status,
            'device_info': self.device_info,
            'expires_in': max(0, int((self.expires_at - datetime.utcnow()).total_seconds())),
            'is_expired': self.is_expired(),
            'created_at': self.created_at.isoformat() if self.created_at else None,
            'responded_at': self.responded_at.isoformat() if self.responded_at else None
        }

