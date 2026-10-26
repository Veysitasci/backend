from flask import Flask, jsonify, request, make_response, send_from_directory
from flask_cors import CORS
from dotenv import load_dotenv
import os
import logging

# ✅ 1. ÖNCE Extensions
from .extensions import db, limiter

# ✅ 2. Models - Lazy import (sadece ihtiyaç duyulduğunda import edilir)
# NOT: Modelleri burada import ETMİYORUZ - mapper çakışmalarını önlemek için
# Modelleri doğrudan model dosyalarından import edin:
#   from backend.models.user import User, UserStats
#   from backend.models.event import Event

# ✅ 3. Servisler
from .services.badge_service import seed_badges
from .utils.decorators import token_required

logger = logging.getLogger(__name__)

def create_app():
    load_dotenv()

    # --- 1. FRONTEND KLASÖR TANIMLAMASI ---
    # cPanel yapısına göre public_html yolunu belirtiyoruz
    frontend_folder = os.path.abspath('/home/fikirogr/public_html')
    static_folder = os.path.join(frontend_folder, 'static')

    # --- 2. FLASK BAŞLATMA (Static ve Template yollarını güncelleyerek) ---
    app = Flask(__name__, 
                static_folder=static_folder, 
                template_folder=frontend_folder)

    # Configuration - config.py'den yükle (app.py ile tutarlı olması için)
    try:
        from .config import config
        env = os.getenv('FLASK_ENV', 'production')
        app.config.from_object(config[env])
    except ImportError:
        # Geriye dönük uyumluluk için eski yöntem
        app.config["SECRET_KEY"] = os.environ.get("JWT_SECRET_KEY", "a_default_secret_key")
        db_path = os.path.join(app.instance_path, "islamic_app.db")
        app.config["SQLALCHEMY_DATABASE_URI"] = f"sqlite:///{db_path}"
        app.config["SQLALCHEMY_TRACK_MODIFICATIONS"] = False
    
    # Upload klasörü (Activity resimleri için)
    app.config['UPLOAD_FOLDER'] = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'routes', 'uploads', 'activities')

    # Instance folder kontrolü
    try:
        os.makedirs(app.instance_path)
    except OSError:
        pass

    # Initialize extensions
    db.init_app(app)
    limiter.init_app(app)

    # CORS setup
    allowed_origins_env = os.environ.get("ALLOWED_ORIGINS", "*").strip()
    if allowed_origins_env == "*" or allowed_origins_env == "":
        cors_origins = "*"
        allowed_origins = ["*"]
    else:
        allowed_origins = [o.strip() for o in allowed_origins_env.split(",") if o.strip()]
        cors_origins = allowed_origins

    logger.info(f"CORS allowed origins: {allowed_origins}")

    CORS(
        app,
        origins=cors_origins,
        allow_headers=["Content-Type", "Authorization", "X-User-Identifier", "Accept", "X-Fikir-Token", "X-App-Client", "X-App-Token"],
        methods=["GET", "POST", "PUT", "DELETE", "OPTIONS"],
        supports_credentials=True,
        expose_headers=["Content-Type", "Authorization"],
    )

    @app.before_request
    def handle_preflight():
        if request.method == "OPTIONS":
            resp = make_response()
            _apply_cors_headers(resp, allowed_origins)
            return resp

    @app.after_request
    def add_cors_headers(response):
        _apply_cors_headers(response, allowed_origins)
        return response

    # --- BLUEPRINT KAYITLARI ---
    # Blueprint'leri lazy import yap
    try:
        from .routes.auth import auth_bp
        from .routes.user import user_bp
        from .routes.hatim import hatim_bp
        from .routes.activity import activity_bp
        from .routes.admin import admin_bp
        from .routes.qada import qada_bp
        from .routes.library import library_bp
    except ImportError:
        from routes.auth import auth_bp
        from routes.user import user_bp
        from routes.hatim import hatim_bp
        from routes.activity import activity_bp
        from routes.admin import admin_bp
        from .routes.qada import qada_bp
        from .routes.library import library_bp
    
    app.register_blueprint(auth_bp)
    app.register_blueprint(user_bp)
    app.register_blueprint(hatim_bp)
    app.register_blueprint(activity_bp)
    app.register_blueprint(admin_bp)
    app.register_blueprint(qada_bp)
    app.register_blueprint(library_bp)
    # app.register_blueprint(public_bp)

    # --- 3. FRONTEND ROUTING (REACT SUNUMU) ---
    
    # Ana Sayfa: public_html/index.html dosyasını sunar
    @app.route('/')
    def index():
        # Ana sayfa isteği geldiğinde loga yaz
        logger.info(f"Index isteniyor. Hedef: {os.path.join(app.template_folder, 'index.html')}")
        
        if os.path.exists(os.path.join(app.template_folder, 'index.html')):
            return send_from_directory(app.template_folder, 'index.html')
        
        logger.error("Index.html BULUNAMADI!")
        return "Sistem calisiyor ancak Frontend (index.html) bulunamadi!", 404

    @app.route('/<path:path>')
    def catch_all(path):
        # API veya Uploads isteklerini pas geç
        if path.startswith('api/') or path.startswith('uploads/'):
            return jsonify({"message": "Not Found"}), 404

        # İstenen dosyanın tam yolu
        file_path = os.path.join(app.template_folder, path)
        
        # 1. Dosya gerçekten var mı (favicon.ico, manifest.json vb.)?
        if os.path.exists(file_path):
            # logger.info(f"Dosya sunuluyor: {path}") # Çok log olmasın diye kapalı
            return send_from_directory(app.template_folder, path)
        
        # 2. Dosya yoksa ve bu bir React rotasıysa (örn: /profil) index.html dön
        # Ancak favicon.ico gibi statik dosyalar yoksa 404 dönmeli, index.html değil.
        if '.' in path and not path.endswith('.html'):
             logger.warning(f"Statik dosya bulunamadı: {path} - Aranan yer: {file_path}")
             return "Not Found", 404
        
        if os.path.exists(os.path.join(app.template_folder, 'index.html')):
            return send_from_directory(app.template_folder, 'index.html')
        
        return "Sayfa bulunamadi", 404
    
    # API Sağlık Kontrolü
    @app.route('/api/health')
    def health():
        return {'status': 'healthy', 'message': 'Islamic API Backend is running'}

    # Activity Uploads Serve Route
    @app.route('/uploads/activities/<path:filename>')
    def serve_activity_uploads(filename):
        try:
            return send_from_directory(app.config['UPLOAD_FOLDER'], filename)
        except Exception as e:
            logger.error(f"Error serving uploaded activity photo {filename}: {e}")
            return jsonify({'message': 'Fotoğraf sunumu hatası'}), 404

    # Debug Endpoints
    @app.route("/api/debug/db-check", methods=["GET"])
    def debug_db_check():
        try:
            from sqlalchemy import text
            db.session.execute(text("SELECT 1"))
            return jsonify({"status": "connected", "database": "SQLite"}), 200
        except Exception as e:
            return jsonify({"status": "error", "error": "Hata oluştu"}), 500
    
    @app.route("/api/debug/user-privacy", methods=["GET"])
    @token_required
    def debug_user_privacy():
        try:
            from .models.user import User  # Lazy import
            user_id = getattr(request, "user_id", None)
            user = db.session.get(User, user_id)
            if not user:
                return jsonify({"message": "Kullanıcı bulunamadı"}), 404
            return jsonify({"username": user.username, "privacy_settings": "..."}), 200
        except Exception as e:
            return jsonify({"error": "Hata oluştu"}), 500

    # Veritabanı tablolarını oluştur
    with app.app_context():
        try:
            db.create_all()
            logger.info("✅ Database tables created")
        except Exception as e:
            # "Already exists" hatalarını görmezden gel
            error_str = str(e).lower()
            if not any(keyword in error_str for keyword in ['already exists', 'duplicate', 'relation']):
                logger.warning(f"Database init warning: {e}")

    # Scheduler başlat
    if os.environ.get("WERKZEUG_RUN_MAIN") in (None, "true"):
        try:
            from .services.scheduler_service import init_scheduler
            init_scheduler(app)
        except ImportError:
            from backend.services.scheduler_service import init_scheduler
            init_scheduler(app)
        except Exception as e:
            logger.warning(f"Scheduler başlatılamadı: {e}")

    return app

# --- MEVCUT MIGRATION ve INIT FONKSİYONLARINIZ (KORUNDU) ---

def auto_init_db():
    app = create_app()
    with app.app_context():
        try:
            db.create_all()
            seed_badges()
            logger.info("[INIT] DB tables created successfully")
        except Exception as e:
            # "Already exists" hatalarını görmezden gel
            error_str = str(e).lower()
            if any(keyword in error_str for keyword in ['already exists', 'duplicate', 'relation']):
                logger.info(f"[INIT] DB objects already exist (skipping): {type(e).__name__}")
            else:
                logger.error(f"[INIT] DB creation error (continuing): {e}")
        
        try:
            from .models.user import User, UserStats  # Lazy import
            users = User.query.all()
            for user in users:
                if not user.stats: 
                    new_stats = UserStats(user_id=user.id, is_username_visible=1, is_name_visible=1, is_location_visible=0, is_birth_date_visible=0, is_bio_visible=1)
                    db.session.add(new_stats)
            db.session.commit()
        except Exception as e:
            pass

def auto_migrate_database():
    """Uygulama başlarken gerekli migration'ları otomatik yap"""
    try:
        logger.info("[MIGRATION] Starting database migration check...")
        app = create_app()
        with app.app_context():
            from sqlalchemy import text, inspect
            inspector = inspect(db.engine)
            existing_tables = inspector.get_table_names()
            db_driver = db.engine.url.drivername
            
            # ✅ Debug: Mevcut tabloları göster
            logger.info(f"[MIGRATION] Current DB Driver: {db_driver}")
            logger.info(f"[MIGRATION] Tables found: {existing_tables}")

            # 0. FIX FOREIGN KEY CONSTRAINT FOR user_stats
            # Check if user_stats table exists and fix foreign key constraint
            # Only works for PostgreSQL
            try:
                # Check if we're using PostgreSQL
                if 'postgresql' in db_driver and 'user_stats' in existing_tables:
                    # Check current foreign key constraints
                    fk_constraints = inspector.get_foreign_keys('user_stats')
                    for fk in fk_constraints:
                        if 'user_id' in fk.get('constrained_columns', []):
                            # Check if constraint points to wrong table
                            ref_table = fk.get('referred_table', '')
                            constraint_name = fk.get('name')
                            
                            if ref_table == 'user' and 'users' in inspector.get_table_names() and constraint_name:
                                # Fix: Drop old constraint and create new one pointing to 'users'
                                logger.info(f"[MIGRATION] Fixing foreign key constraint: {constraint_name}")
                                try:
                                    # Drop old constraint
                                    db.session.execute(text(f"ALTER TABLE user_stats DROP CONSTRAINT IF EXISTS {constraint_name}"))
                                    # Create new constraint pointing to 'users' table
                                    db.session.execute(text(
                                        "ALTER TABLE user_stats "
                                        "ADD CONSTRAINT user_stats_user_id_fkey "
                                        "FOREIGN KEY (user_id) REFERENCES users(id) ON DELETE CASCADE"
                                    ))
                                    db.session.commit()
                                    logger.info(f"[MIGRATION] ✅ Fixed foreign key constraint for user_stats")
                                except Exception as fk_error:
                                    db.session.rollback()
                                    logger.warning(f"[MIGRATION] Could not fix FK constraint (may already be correct): {fk_error}")
                elif 'sqlite' in db_driver:
                    logger.info(f"[MIGRATION] Skipping FK constraint fix for SQLite (current DB: {db.engine.url})")
            except Exception as fk_check_error:
                logger.warning(f"[MIGRATION] Could not check/fix FK constraints: {fk_check_error}")
            
            # 1. USER TABLE MIGRATION
            # Try 'users' first (current model), fallback to 'user' (legacy)
            user_table_name = None
            if 'users' in inspector.get_table_names():
                user_table_name = 'users'
            elif 'user' in inspector.get_table_names():
                user_table_name = 'user'
            
            if not user_table_name:
                logger.warning("[MIGRATION] Neither 'users' nor 'user' table found")
                return
            
            user_columns = [col['name'] for col in inspector.get_columns(user_table_name)]
            
            # OAuth columns migration
            for col_name in ['github_id', 'apple_id', 'discord_id']:
                if col_name not in user_columns:
                    try:
                        logger.info(f"[MIGRATION] Adding {col_name} column to {user_table_name}...")
                        db.session.execute(text(f'ALTER TABLE "{user_table_name}" ADD COLUMN IF NOT EXISTS {col_name} VARCHAR(100) UNIQUE'))
                        db.session.commit()
                        logger.info(f"[MIGRATION] ✅ Added {col_name} column to {user_table_name}")
                    except Exception as col_error:
                        db.session.rollback()
                        logger.warning(f"[MIGRATION] Could not add {col_name} column: {col_error}")

            if 'two_fa_method' not in user_columns:
                try:
                    logger.info(f"[MIGRATION] Adding two_fa_method column to {user_table_name}...")
                    db.session.execute(text(f'ALTER TABLE "{user_table_name}" ADD COLUMN IF NOT EXISTS two_fa_method VARCHAR(20) DEFAULT \'email\''))
                    db.session.commit()
                    logger.info(f"[MIGRATION] ✅ Added two_fa_method column to {user_table_name}")
                except Exception as col_error:
                    db.session.rollback()
                    logger.warning(f"[MIGRATION] Could not add two_fa_method column: {col_error}")

            if 'last_telegram_activity_at' not in user_columns:
                try:
                    logger.info(f"[MIGRATION] Adding last_telegram_activity_at column to {user_table_name}...")
                    db.session.execute(text(f'ALTER TABLE "{user_table_name}" ADD COLUMN IF NOT EXISTS last_telegram_activity_at TIMESTAMP'))
                    db.session.commit()
                    logger.info(f"[MIGRATION] ✅ Added last_telegram_activity_at column to {user_table_name}")
                except Exception as col_error:
                    db.session.rollback()
                    logger.warning(f"[MIGRATION] Could not add last_telegram_activity_at column: {col_error}")

            if 'role' not in user_columns:
                db.session.execute(text(f'ALTER TABLE "{user_table_name}" ADD COLUMN role VARCHAR(20) DEFAULT \'user\''))
                db.session.commit()
                if 'is_admin' in user_columns:
                    db.session.execute(text(f'UPDATE "{user_table_name}" SET role = \'admin\' WHERE is_admin = 1'))
                super_admin_email = os.getenv('SUPER_ADMIN_EMAIL', 'tscvys00@gmail.com')
                db.session.execute(text(f'UPDATE "{user_table_name}" SET role = \'super_admin\' WHERE email = :email'), {"email": super_admin_email})
                db.session.execute(text(f'UPDATE "{user_table_name}" SET role = \'user\' WHERE role IS NULL'))
                db.session.commit()

            if 'email_notifications_enabled' not in user_columns:
                db.session.execute(text(f'ALTER TABLE "{user_table_name}" ADD COLUMN email_notifications_enabled BOOLEAN DEFAULT TRUE'))
                db.session.commit()

            if 'graduation_status' not in user_columns:
                try:
                    from sqlalchemy.exc import OperationalError, StatementError
                    import time
                    
                    logger.info(f"[MIGRATION] Adding graduation_status column to {user_table_name}...")
                    start_time = time.time()
                    
                    # ALTER TABLE komutu - IF NOT EXISTS ile güvenli
                    db.session.execute(text(f'ALTER TABLE "{user_table_name}" ADD COLUMN IF NOT EXISTS graduation_status VARCHAR(20) DEFAULT \'student\''))
                    db.session.commit()
                    logger.info(f"[MIGRATION] ✅ Column added in {time.time() - start_time:.2f}s")
                    
                    # UPDATE sorgusu - sadece NULL olanları güncelle (daha hızlı)
                    update_start = time.time()
                    result = db.session.execute(text(f'UPDATE "{user_table_name}" SET graduation_status = \'student\' WHERE graduation_status IS NULL'))
                    db.session.commit()
                    updated_count = result.rowcount
                    logger.info(f"[MIGRATION] ✅ Updated {updated_count} rows in {time.time() - update_start:.2f}s")
                    logger.info("[MIGRATION] ✅ Added graduation_status column to users table")
                    # SQLAlchemy metadata'sını yenile (yeni kolonun görünmesi için)
                    try:
                        # Sadece users tablosunu yeniden reflect et
                        # Önce mevcut table objesini kaldır
                        if user_table_name in db.metadata.tables:
                            db.metadata.remove(db.metadata.tables[user_table_name])
                        # Sonra yeniden reflect et
                        db.metadata.reflect(bind=db.engine, only=[user_table_name])
                        logger.info("[MIGRATION] ✅ Refreshed SQLAlchemy metadata for users table")
                    except Exception as refresh_error:
                        logger.warning(f"[MIGRATION] Could not refresh metadata (non-critical): {refresh_error}")
                except Exception as grad_error:
                    db.session.rollback()
                    logger.warning(f"[MIGRATION] Could not add graduation_status column: {grad_error}")

            if 'profile_image_color' not in user_columns:
                try:
                    logger.info(f"[MIGRATION] Adding profile_image_color column to {user_table_name}...")
                    # ALTER TABLE komutu - IF NOT EXISTS ile güvenli
                    db.session.execute(text(f'ALTER TABLE "{user_table_name}" ADD COLUMN IF NOT EXISTS profile_image_color VARCHAR(7) DEFAULT \'#10B981\''))
                    db.session.commit()
                    logger.info("[MIGRATION] ✅ Added profile_image_color column to users table")
                    
                    # Metadata refresh
                    try:
                        if user_table_name in db.metadata.tables:
                            db.metadata.remove(db.metadata.tables[user_table_name])
                        db.metadata.reflect(bind=db.engine, only=[user_table_name])
                        logger.info("[MIGRATION] ✅ Refreshed SQLAlchemy metadata for users table")
                    except Exception as refresh_error:
                        logger.warning(f"[MIGRATION] Could not refresh metadata (non-critical): {refresh_error}")
                except Exception as color_error:
                    db.session.rollback()
                    logger.warning(f"[MIGRATION] Could not add profile_image_color column: {color_error}")

                # --- EKSIK USER KOLONLARI MIGRATION ---
                user_extra_columns = {
                    'university': "VARCHAR(200)",
                    'faculty': "VARCHAR(200)",
                    'department': "VARCHAR(200)",
                    'student_no': "VARCHAR(50)",
                    'class_year': "VARCHAR(10)"
                }
                for col, dtype in user_extra_columns.items():
                    if col not in user_columns:
                        try:
                            logger.info(f"[MIGRATION] Adding {col} column to {user_table_name}...")
                            db.session.execute(text(f'ALTER TABLE "{user_table_name}" ADD COLUMN IF NOT EXISTS {col} {dtype}'))
                            db.session.commit()
                            logger.info(f"[MIGRATION] ✅ Added {col} column to {user_table_name}")
                            # Metadata refresh
                            try:
                                if user_table_name in db.metadata.tables:
                                    db.metadata.remove(db.metadata.tables[user_table_name])
                                db.metadata.reflect(bind=db.engine, only=[user_table_name])
                                logger.info(f"[MIGRATION] ✅ Refreshed SQLAlchemy metadata for {user_table_name}")
                            except Exception as refresh_error:
                                logger.warning(f"[MIGRATION] Could not refresh metadata (non-critical): {refresh_error}")
                        except Exception as col_error:
                            db.session.rollback()
                            logger.warning(f"[MIGRATION] Could not add {col} column: {col_error}")

            # 2. ACTIVITY TABLE MIGRATION
            if 'activity' in inspector.get_table_names():
                activity_columns = [col['name'] for col in inspector.get_columns('activity')]
                migrations = {
                    'reminder_sent_date': "DATE",
                    'max_participants': "INTEGER DEFAULT 50",
                    'participants_count': "INTEGER DEFAULT 0",
                    'recurring': "VARCHAR(100)",
                    'cancelled_reason': "TEXT",
                    'postponed_reason': "TEXT",
                    'original_date': "DATE",
                    'photos': "TEXT",
                    'created_by_user_id': "INTEGER"
                }
                
                for col, dtype in migrations.items():
                    if col not in activity_columns:
                        try:
                            db.session.execute(text(f"ALTER TABLE activity ADD COLUMN {col} {dtype}"))
                            db.session.commit()
                        except Exception:
                            db.session.rollback()
            else:
                logger.debug("[MIGRATION] Table 'activity' not found, skipping specific migrations.")

            # 3. LEADERBOARD TABLES MIGRATION
            # Create leaderboard tables if they don't exist
            try:
                if 'leaderboard' not in inspector.get_table_names():
                    logger.info("[MIGRATION] Creating 'leaderboard' table...")
                    db.session.execute(text("""
                        CREATE TABLE IF NOT EXISTS leaderboard (
                            id SERIAL PRIMARY KEY,
                            user_id INTEGER UNIQUE NOT NULL,
                            reading_points INTEGER DEFAULT 0,
                            streak_points INTEGER DEFAULT 0,
                            activity_points INTEGER DEFAULT 0,
                            hatim_points INTEGER DEFAULT 0,
                            tasbih_points INTEGER DEFAULT 0,
                            total_points INTEGER DEFAULT 0,
                            rank INTEGER DEFAULT 0,
                            previous_rank INTEGER DEFAULT 0,
                            total_reads INTEGER DEFAULT 0,
                            current_streak INTEGER DEFAULT 0,
                            longest_streak INTEGER DEFAULT 0,
                            activities_joined INTEGER DEFAULT 0,
                            hatims_completed INTEGER DEFAULT 0,
                            tasbihs_completed INTEGER DEFAULT 0,
                            level INTEGER DEFAULT 1,
                            experience INTEGER DEFAULT 0,
                            experience_to_next_level INTEGER DEFAULT 100,
                            last_updated TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                            FOREIGN KEY (user_id) REFERENCES users(id) ON DELETE CASCADE
                        )
                    """))
                    db.session.execute(text("CREATE INDEX IF NOT EXISTS idx_leaderboard_user_id ON leaderboard(user_id)"))
                    db.session.execute(text("CREATE INDEX IF NOT EXISTS idx_leaderboard_total_points ON leaderboard(total_points)"))
                    db.session.execute(text("CREATE INDEX IF NOT EXISTS idx_leaderboard_rank ON leaderboard(rank)"))
                    db.session.execute(text("CREATE INDEX IF NOT EXISTS idx_leaderboard_last_updated ON leaderboard(last_updated)"))
                    db.session.commit()
                    logger.info("[MIGRATION] ✅ Created 'leaderboard' table")
                else:
                    logger.info("[MIGRATION] 'leaderboard' table already exists")
                
                if 'leaderboard_history' not in inspector.get_table_names():
                    logger.info("[MIGRATION] Creating 'leaderboard_history' table...")
                    db.session.execute(text("""
                        CREATE TABLE IF NOT EXISTS leaderboard_history (
                            id SERIAL PRIMARY KEY,
                            user_id INTEGER NOT NULL,
                            period_type VARCHAR(20) NOT NULL,
                            period_start DATE NOT NULL,
                            period_end DATE NOT NULL,
                            total_points INTEGER DEFAULT 0,
                            rank INTEGER DEFAULT 0,
                            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                            FOREIGN KEY (user_id) REFERENCES users(id) ON DELETE CASCADE
                        )
                    """))
                    db.session.execute(text("CREATE INDEX IF NOT EXISTS idx_leaderboard_history_user_id ON leaderboard_history(user_id)"))
                    db.session.execute(text("CREATE INDEX IF NOT EXISTS idx_leaderboard_history_period_start ON leaderboard_history(period_start)"))
                    db.session.commit()
                    logger.info("[MIGRATION] ✅ Created 'leaderboard_history' table")
                else:
                    logger.info("[MIGRATION] 'leaderboard_history' table already exists")
            except Exception as leaderboard_error:
                db.session.rollback()
                logger.warning(f"[MIGRATION] Could not create leaderboard tables (may already exist): {leaderboard_error}")

            # 4. HATIM JOIN REQUEST TABLE MIGRATION
            try:
                if 'hatim_join_request' not in inspector.get_table_names():
                    logger.info("[MIGRATION] Creating 'hatim_join_request' table...")
                    db.session.execute(text("""
                        CREATE TABLE IF NOT EXISTS hatim_join_request (
                            id SERIAL PRIMARY KEY,
                            hatim_id VARCHAR(16) NOT NULL,
                            user_id INTEGER,
                            username VARCHAR(80) NOT NULL,
                            status VARCHAR(20) DEFAULT 'pending',
                            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                            responded_at TIMESTAMP,
                            FOREIGN KEY (hatim_id) REFERENCES hatim(id) ON DELETE CASCADE,
                            FOREIGN KEY (user_id) REFERENCES users(id) ON DELETE CASCADE
                        )
                    """))
                    db.session.execute(text("CREATE INDEX IF NOT EXISTS idx_hatim_join_request_hatim_id ON hatim_join_request(hatim_id)"))
                    db.session.execute(text("CREATE INDEX IF NOT EXISTS idx_hatim_join_request_username ON hatim_join_request(username)"))
                    db.session.execute(text("CREATE INDEX IF NOT EXISTS idx_hatim_join_request_created_at ON hatim_join_request(created_at)"))
                    db.session.commit()
                    logger.info("[MIGRATION] ✅ Created 'hatim_join_request' table")
                else:
                    logger.info("[MIGRATION] 'hatim_join_request' table already exists")
            except Exception as hatim_join_error:
                db.session.rollback()
                logger.warning(f"[MIGRATION] Could not create hatim_join_request table (may already exist): {hatim_join_error}")

            # 5. TASBIH TABLES MIGRATION
            try:
                if 'user_tasbih' not in inspector.get_table_names():
                    logger.info("[MIGRATION] Creating 'user_tasbih' table...")
                    db.session.execute(text("""
                        CREATE TABLE IF NOT EXISTS user_tasbih (
                            id SERIAL PRIMARY KEY,
                            user_id INTEGER NOT NULL,
                            tasbih_type VARCHAR(50) NOT NULL,
                            tasbih_name VARCHAR(100) NOT NULL,
                            count INTEGER DEFAULT 0,
                            total_count INTEGER DEFAULT 0,
                            target INTEGER DEFAULT 33,
                            mode VARCHAR(20) DEFAULT 'normal',
                            session_start TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                            last_updated TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                            FOREIGN KEY (user_id) REFERENCES users(id) ON DELETE CASCADE
                        )
                    """))
                    db.session.execute(text("CREATE INDEX IF NOT EXISTS idx_user_tasbih_user_id ON user_tasbih(user_id)"))
                    db.session.execute(text("CREATE INDEX IF NOT EXISTS idx_user_tasbih_type ON user_tasbih(tasbih_type)"))
                    db.session.execute(text("CREATE INDEX IF NOT EXISTS idx_user_tasbih_last_updated ON user_tasbih(last_updated)"))
                    db.session.commit()
                    logger.info("[MIGRATION] ✅ Created 'user_tasbih' table")
                else:
                    logger.info("[MIGRATION] 'user_tasbih' table already exists")
                
                if 'tasbih_session' not in inspector.get_table_names():
                    logger.info("[MIGRATION] Creating 'tasbih_session' table...")
                    db.session.execute(text("""
                        CREATE TABLE IF NOT EXISTS tasbih_session (
                            id SERIAL PRIMARY KEY,
                            user_id INTEGER NOT NULL,
                            tasbih_type VARCHAR(50) NOT NULL,
                            tasbih_name VARCHAR(100) NOT NULL,
                            count INTEGER DEFAULT 0,
                            duration_seconds INTEGER DEFAULT 0,
                            started_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                            ended_at TIMESTAMP,
                            FOREIGN KEY (user_id) REFERENCES users(id) ON DELETE CASCADE
                        )
                    """))
                    db.session.execute(text("CREATE INDEX IF NOT EXISTS idx_tasbih_session_user_id ON tasbih_session(user_id)"))
                    db.session.execute(text("CREATE INDEX IF NOT EXISTS idx_tasbih_session_started_at ON tasbih_session(started_at)"))
                    db.session.commit()
                    logger.info("[MIGRATION] ✅ Created 'tasbih_session' table")
                else:
                    logger.info("[MIGRATION] 'tasbih_session' table already exists")
            except Exception as tasbih_error:
                db.session.rollback()
                logger.warning(f"[MIGRATION] Could not create tasbih tables (may already exist): {tasbih_error}")

    except Exception as e:
        logger.error(f"[MIGRATION] Migration failed: {e}")
        pass

# Migration'ı çalıştır
auto_migrate_database()

def _apply_cors_headers(response, allowed_origins):
    origin = request.headers.get("Origin")
    allow_all = "*" in allowed_origins
    if allow_all:
        response.headers["Access-Control-Allow-Origin"] = "*"
    elif origin and origin in allowed_origins:
        response.headers["Access-Control-Allow-Origin"] = origin
    response.headers["Vary"] = "Origin"
    response.headers["Access-Control-Allow-Credentials"] = "true"
    response.headers["Access-Control-Allow-Headers"] = "Content-Type, Authorization, X-Requested-With, X-Fikir-Token, X-App-Client, X-App-Token"
    response.headers["Access-Control-Allow-Methods"] = "GET, POST, PUT, DELETE, OPTIONS"
    return response