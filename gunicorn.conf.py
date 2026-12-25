import multiprocessing
import os
import sys

# Dizin tespiti ve otomatik logs klasörü oluşturma
BASE_DIR = os.path.dirname(os.path.abspath(__file__))
LOG_DIR = os.path.join(BASE_DIR, "logs")
os.makedirs(LOG_DIR, exist_ok=True)

# Port ve Bind ayarı (Render/Cloud $PORT ortam değişkenine dinamik uyum)
PORT = os.getenv("PORT", "5000")
bind = os.getenv("GUNICORN_BIND", f"0.0.0.0:{PORT}")

workers = int(os.getenv("GUNICORN_WORKERS", max(2, min(4, multiprocessing.cpu_count() // 2 or 2))))
threads = int(os.getenv("GUNICORN_THREADS", "4"))
worker_class = os.getenv("GUNICORN_WORKER_CLASS", "gthread")
timeout = int(os.getenv("GUNICORN_TIMEOUT", "120"))
graceful_timeout = int(os.getenv("GUNICORN_GRACEFUL_TIMEOUT", "30"))

# Keepalive: Mobil ve web ardışık isteklerinde bağlantıyı açık tutarak TCP handshake overhead'ini azaltır
keepalive = int(os.getenv("GUNICORN_KEEPALIVE", "30"))

# Worker max requests: Bellek sızıntısı (memory leak) koruması
max_requests = int(os.getenv("GUNICORN_MAX_REQUESTS", "2000"))
max_requests_jitter = int(os.getenv("GUNICORN_MAX_REQUESTS_JITTER", "200"))

# Log yönetimi (Render/Cloud'da doğrudan konsola '-', yerelde log dosyasına)
if os.getenv("RENDER") or os.getenv("PORT"):
    accesslog = os.getenv("GUNICORN_ACCESS_LOG", "-")
    errorlog = os.getenv("GUNICORN_ERROR_LOG", "-")
else:
    accesslog = os.getenv("GUNICORN_ACCESS_LOG", os.path.join(LOG_DIR, "gunicorn-access.log"))
    errorlog = os.getenv("GUNICORN_ERROR_LOG", os.path.join(LOG_DIR, "gunicorn-error.log"))
loglevel = os.getenv("GUNICORN_LOG_LEVEL", "info")

capture_output = True

preload_app = False
daemon = False
proc_name = "fikir-backend"

# Worker tmp dizini — Linux'ta RAM'den çalışır, disk I/O azaltır
worker_tmp_dir = "/dev/shm" if os.path.exists("/dev/shm") else None

# ==================== TELEGRAM BOT LIFECYCLE HOOKS ====================
import subprocess

_bot_process = None

def on_starting(server):
    """Gunicorn master süreci ayağa kalktığında Telegram botunu (etkinse) otomatik başlat"""
    global _bot_process
    _default_enable = "false" if os.getenv("SPACE_ID") else "true"
    if os.getenv("ENABLE_TELEGRAM_BOT", _default_enable).lower() != "true":
        server.log.info("ℹ [TELEGRAM BOT] ENABLE_TELEGRAM_BOT=false, bot başlatılmadı.")
        return

    token = os.getenv("TELEGRAM_BOT_TOKEN")
    bot_script = os.path.join(BASE_DIR, "scripts", "quran_telegram_bot.py")

    if token and os.path.exists(bot_script):
        server.log.info("🤖 [TELEGRAM BOT] quran_telegram_bot.py arka planda başlatılıyor...")
        try:
            env = os.environ.copy()
            env["PYTHONPATH"] = BASE_DIR + (":" + env.get("PYTHONPATH", "") if env.get("PYTHONPATH") else "")
            _bot_process = subprocess.Popen([sys.executable, bot_script], env=env)
            server.log.info(f"✓ [TELEGRAM BOT] Başarıyla başlatıldı (PID: {_bot_process.pid})")
        except Exception as e:
            server.log.warning(f"⚠ [TELEGRAM BOT] Başlatılamadı: {e}")
    else:
        if not token:
            server.log.info("ℹ [TELEGRAM BOT] TELEGRAM_BOT_TOKEN tanımlı değil, bot başlatılmadı.")

def on_exit(server):
    """Gunicorn kapandığında bot sürecini de kapat"""
    global _bot_process
    if _bot_process:
        try:
            _bot_process.terminate()
            _bot_process.wait(timeout=5)
        except Exception:
            pass

