#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
Sistem Başlangıç, Sağlık ve Otomatik Onarım Scripti
- Eksik klasör ve dosyaları oluşturur
- SQLite/PostgreSQL veritabanındaki eksik kolonları tespit edip otomatik onarır
- Temel Python bağımlılıklarını ve .env yapılandırmasını kontrol eder
- Şık bir listeli rapor sunar
"""

import os
import sys
import sqlite3
from pathlib import Path

# Backend ana dizini
BACKEND_DIR = Path(__file__).resolve().parent.parent
os.chdir(BACKEND_DIR)

# Terminal renkleri
GREEN = '\033[92m'
RED = '\033[91m'
YELLOW = '\033[93m'
CYAN = '\033[96m'
BOLD = '\033[1m'
RESET = '\033[0m'

# Windows terminal uyumluluğu
if sys.platform == 'win32':
    try:
        import io
        sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding='utf-8', errors='replace')
    except Exception:
        pass


def check_directories():
    """Gereken klasörlerin ve alt klasörlerin varlığını kontrol et ve oluştur"""
    required_dirs = [
        BACKEND_DIR / "data",
        BACKEND_DIR / "logs",
        BACKEND_DIR / "uploads",
        BACKEND_DIR / "uploads" / "avatars",
        BACKEND_DIR / "uploads" / "events",
        BACKEND_DIR / "uploads" / "documents",
        BACKEND_DIR / "uploads" / "quran_text",
        BACKEND_DIR / "scratch"
    ]
    created = 0
    for d in required_dirs:
        if not d.exists():
            d.mkdir(parents=True, exist_ok=True)
            created += 1

    msg = f"{len(required_dirs)} klasör kontrol edildi"
    if created > 0:
        msg += f" ({created} yeni oluşturuldu)"
    return True, msg


def check_essential_files():
    """Gereken JSON ve yapılandırma dosyalarını kontrol et"""
    files_status = []
    
    # 1. .env
    env_file = BACKEND_DIR / ".env"
    if env_file.exists():
        files_status.append(f".env ({env_file.stat().st_size} byte)")
    else:
        files_status.append("[UYARI] .env bulunamadı!")

    # 2. allowed_clients.json
    clients_file = BACKEND_DIR / "allowed_clients.json"
    if not clients_file.exists():
        with open(clients_file, "w", encoding="utf-8") as f:
            f.write("{\n  \"clients\": []\n}\n")
        files_status.append("allowed_clients.json (oluşturuldu)")
    else:
        files_status.append("allowed_clients.json (mevcut)")

    # 3. blocked_ips.json
    blocked_file = BACKEND_DIR / "blocked_ips.json"
    if not blocked_file.exists():
        with open(blocked_file, "w", encoding="utf-8") as f:
            f.write("{\n  \"blocked_ips\": []\n}\n")
        files_status.append("blocked_ips.json (oluşturuldu)")
    else:
        files_status.append("blocked_ips.json (mevcut)")

    # 4. ayetler.json
    ayetler_file = BACKEND_DIR / "uploads" / "quran_text" / "ayetler.json"
    if ayetler_file.exists():
        files_status.append("ayetler.json (mevcut)")
    else:
        # Otomatik quran_data'dan üret
        try:
            sys.path.insert(0, str(BACKEND_DIR))
            from backend.services.quran_service import QuranService
            qs = QuranService(str(BACKEND_DIR))
            qs._load_data()
            if ayetler_file.exists():
                files_status.append("ayetler.json (otomatik üretildi)")
            else:
                files_status.append("[UYARI] ayetler.json eksik")
        except Exception:
            files_status.append("[UYARI] ayetler.json eksik")

    return True, ", ".join(files_status[:2])


def check_and_repair_database():
    """Veritabanındaki tabloları ve eksik kolonları otomatik onar"""
    db_path = BACKEND_DIR / "data" / "fikir_app.db"
    if not db_path.exists():
        return True, "Veritabanı henüz oluşturulmamış (ilk başlatmada oluşacak)"

    try:
        conn = sqlite3.connect(str(db_path))
        cursor = conn.cursor()

        # Tablolardaki kontrol edilecek kolonlar: (Tablo, Kolon, Veri Tipi)
        schema_definitions = {
            "user_badge": [
                ("is_celebrated", "BOOLEAN DEFAULT 0")
            ],
            "user": [
                ("telegram_id", "VARCHAR(50)"),
                ("telegram_otp", "VARCHAR(10)"),
                ("telegram_otp_expires_at", "TIMESTAMP"),
                ("github_id", "VARCHAR(100)"),
                ("apple_id", "VARCHAR(100)"),
                ("discord_id", "VARCHAR(100)"),
                ("is_2fa_enabled", "BOOLEAN DEFAULT 0"),
                ("push_2fa_enabled", "BOOLEAN DEFAULT 0"),
                ("two_fa_method", "VARCHAR(20) DEFAULT 'email'"),
                ("last_telegram_activity_at", "TIMESTAMP"),
                ("email_notifications_enabled", "BOOLEAN DEFAULT 1"),
                ("graduation_status", "VARCHAR(50)"),
                ("student_number", "VARCHAR(50)"),
                ("department", "VARCHAR(100)"),
                ("faculty", "VARCHAR(100)")
            ],
            "user_session": [
                ("email_notification_sent", "BOOLEAN DEFAULT 0"),
                ("device_name", "VARCHAR(100)"),
                ("location", "VARCHAR(100)"),
                ("ip_address", "VARCHAR(50)")
            ],
            "feedbacks": [
                ("source", "VARCHAR(50)")
            ],
            "bug_reports": [
                ("source", "VARCHAR(50)")
            ]
        }

        repaired_columns = []

        # Mevcut tabloları al
        cursor.execute("SELECT name FROM sqlite_master WHERE type='table';")
        tables = {row[0] for row in cursor.fetchall()}

        # 1. Eksik olabilecek kritik aggregate tablolarını oluştur
        if "user_quiz_stats" not in tables:
            cursor.execute("""
                CREATE TABLE IF NOT EXISTS user_quiz_stats (
                    user_id INTEGER PRIMARY KEY,
                    total_quizzes INTEGER NOT NULL DEFAULT 0,
                    total_correct INTEGER NOT NULL DEFAULT 0,
                    total_wrong INTEGER NOT NULL DEFAULT 0,
                    total_points INTEGER NOT NULL DEFAULT 0,
                    daily_quizzes INTEGER NOT NULL DEFAULT 0,
                    daily_correct INTEGER NOT NULL DEFAULT 0,
                    daily_wrong INTEGER NOT NULL DEFAULT 0,
                    daily_points INTEGER NOT NULL DEFAULT 0,
                    last_daily_reset DATE,
                    updated_at TIMESTAMP
                );
            """)
            conn.commit()
            repaired_columns.append("user_quiz_stats (tablo oluşturuldu)")
            tables.add("user_quiz_stats")

        if "user_game_stats" not in tables:
            cursor.execute("""
                CREATE TABLE IF NOT EXISTS user_game_stats (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    user_id INTEGER NOT NULL,
                    game_id VARCHAR(50) NOT NULL,
                    total_plays INTEGER NOT NULL DEFAULT 0,
                    best_score INTEGER NOT NULL DEFAULT 0,
                    total_score INTEGER NOT NULL DEFAULT 0,
                    daily_plays INTEGER NOT NULL DEFAULT 0,
                    daily_best_score INTEGER NOT NULL DEFAULT 0,
                    last_daily_reset DATE,
                    last_played_at TIMESTAMP,
                    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                    updated_at TIMESTAMP,
                    UNIQUE(user_id, game_id)
                );
            """)
            conn.commit()
            repaired_columns.append("user_game_stats (tablo oluşturuldu)")
            tables.add("user_game_stats")

        for table_name, columns in schema_definitions.items():
            if table_name in tables:
                cursor.execute(f"PRAGMA table_info({table_name});")
                existing_cols = {col[1] for col in cursor.fetchall()}

                for col_name, col_def in columns:
                    if col_name not in existing_cols:
                        try:
                            cursor.execute(f"ALTER TABLE {table_name} ADD COLUMN {col_name} {col_def};")
                            conn.commit()
                            repaired_columns.append(f"{table_name}.{col_name}")
                        except Exception as alter_err:
                            pass

        conn.close()

        if repaired_columns:
            return True, f"Otomatik onarıldı: {', '.join(repaired_columns)}"
        else:
            return True, "Tüm kolonlar güncel ve eksiksiz"

    except Exception as e:
        return False, f"Veritabanı kontrol hatası: {e}"


def check_python_packages():
    """Kritik Python paketlerini kontrol et"""
    critical_modules = [
        ("flask", "Flask"),
        ("flask_sqlalchemy", "Flask-SQLAlchemy"),
        ("dotenv", "python-dotenv"),
        ("jwt", "PyJWT"),
        ("requests", "Requests")
    ]
    missing = []
    for mod_name, disp_name in critical_modules:
        try:
            __import__(mod_name)
        except ImportError:
            missing.append(disp_name)

    if missing:
        return False, f"Eksik modüller: {', '.join(missing)} (pip install -r requirements.txt önerilir)"
    return True, "Tüm temel modüller yüklü"


def main():
    print(f"\n{CYAN}╔═══════════════════════════════════════════════════════════════════╗{RESET}")
    print(f"{CYAN}║     {BOLD}🔍 FİKİR SİSTEM SAĞLIK & OTOMATİK ONARIM KONTROLÜ{RESET}{CYAN}             ║{RESET}")
    print(f"{CYAN}╚═══════════════════════════════════════════════════════════════════╝{RESET}\n")

    steps = [
        ("1. Klasörler & İzinler", check_directories),
        ("2. Sistem Dosyaları", check_essential_files),
        ("3. Veritabanı Şeması", check_and_repair_database),
        ("4. Python Bağımlılıkları", check_python_packages),
    ]

    all_ok = True
    for label, func in steps:
        success, details = func()
        if success:
            status_icon = f"{GREEN}[✓]{RESET}"
        else:
            status_icon = f"{YELLOW}[⚠]{RESET}"
            all_ok = False

        print(f" {status_icon} {BOLD}{label:<26}{RESET} : {details}")

    print(f"\n{CYAN}───────────────────────────────────────────────────────────────────{RESET}")
    if all_ok:
        print(f" {GREEN}{BOLD}🚀 Sistem başlatılmaya hazır ve tüm kontroller tamamlandı!{RESET}\n")
    else:
        print(f" {YELLOW}{BOLD}⚠ Bazı uyarılar tespit edildi ancak sistem çalışmaya devam edebilir.{RESET}\n")

    return 0 if all_ok else 1


if __name__ == "__main__":
    sys.exit(main())
