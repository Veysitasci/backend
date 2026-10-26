# -*- coding: utf-8 -*-
"""
FİKİR Backend WSGI Giriş Noktası (Gunicorn / uWSGI / Production)
Kullanım:
    gunicorn -c gunicorn.conf.py wsgi:app
    veya
    gunicorn -w 4 -b 0.0.0.0:5000 wsgi:app
"""
import os
import sys

# Dizinleri sys.path'e ve çalışma dizinine ekle
BASE_DIR = os.path.dirname(os.path.abspath(__file__))
PARENT_DIR = os.path.dirname(BASE_DIR)

if BASE_DIR not in sys.path:
    sys.path.insert(0, BASE_DIR)
if PARENT_DIR not in sys.path:
    sys.path.insert(0, PARENT_DIR)

try:
    os.chdir(BASE_DIR)
except Exception:
    pass

try:
    from backend.app import create_app
except ImportError:
    from app import create_app

# Gunicorn / WSGI sunucusu için app örneği
app = create_app()

if __name__ == "__main__":
    port = int(os.getenv("PORT", 5000))
    app.run(host="0.0.0.0", port=port, debug=False)
