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
import types

# Dizinleri sys.path'e ve çalışma dizinine ekle
BASE_DIR = os.path.dirname(os.path.abspath(__file__))
if BASE_DIR not in sys.path:
    sys.path.insert(0, BASE_DIR)

try:
    os.chdir(BASE_DIR)
except Exception:
    pass

# 'backend' modülünü root dizine bağla (Render/Cloud/Docker uyumluluğu için)
if 'backend' not in sys.modules:
    backend_pkg = types.ModuleType('backend')
    backend_pkg.__path__ = [BASE_DIR]
    backend_pkg.__file__ = os.path.join(BASE_DIR, '__init__.py')
    sys.modules['backend'] = backend_pkg

try:
    from app import create_app
except ImportError:
    from backend.app import create_app

# Gunicorn / WSGI sunucusu için app örneği
app = create_app()

if __name__ == "__main__":
    port = int(os.getenv("PORT", 5000))
    app.run(host="0.0.0.0", port=port, debug=False)
