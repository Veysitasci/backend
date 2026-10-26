#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
Backend Server Başlatma Scripti - HTTPS/HTTP Otomatik Seçimi
Kullanım: python start_server.py
"""
import os
import sys
import io
import json
import ssl

# Windows terminal encoding sorununu çöz
if sys.platform == 'win32':
    try:
        sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding='utf-8', errors='replace')
        sys.stderr = io.TextIOWrapper(sys.stderr.buffer, encoding='utf-8', errors='replace')
    except AttributeError:
        pass

# Backend dizinine geç
backend_dir = os.path.dirname(os.path.abspath(__file__))
parent_dir = os.path.dirname(backend_dir)
os.chdir(backend_dir)

# Python path'e ekle
sys.path.insert(0, parent_dir)
sys.path.insert(0, backend_dir)

if os.getenv('DEBUG_IMPORTS', '').lower() == 'true':
    print(f"Parent dir: {parent_dir}")
    print(f"Backend dir: {backend_dir}")
    print(f"Python path: {sys.path[:3]}")

print("")
print("╔══════════════════════════════════════════════════════════════════════════════╗")
print("║           FIKIR Backend Server - Starting                                    ║")
print("╚══════════════════════════════════════════════════════════════════════════════╝")

try:
    from app import create_app

    app = create_app()

    port = int(os.getenv('PORT', 5000))

    # ── HTTPS/HTTP seçimi ────────────────────────────────────────────────────
    flask_env   = os.getenv('FLASK_ENV', 'production').lower()
    debug       = flask_env == 'development'
    build_type  = os.getenv('BUILD_TYPE', 'release').lower()
    force_http  = os.getenv('USE_HTTP', '').lower() == 'true'
    force_https = os.getenv('USE_HTTPS', '').lower() == 'true'

    if force_http:
        use_https   = False
        mode_reason = "Manual: USE_HTTP=true"
    elif force_https:
        use_https   = True
        mode_reason = "Manual: USE_HTTPS=true"
    elif debug or build_type == 'debug':
        use_https   = False
        mode_reason = f"Gelistirme ({flask_env}, {build_type})"
    else:
        use_https   = True
        mode_reason = f"Production ({flask_env}, {build_type})"

    # ── SSL Kontrolü ─────────────────────────────────────────────────────────
    ssl_context = None
    if use_https:
        domain        = os.getenv('DOMAIN', 'fikirogrencitoplulugu.org.tr')
        letsencrypt_c = f'/etc/letsencrypt/live/{domain}/fullchain.pem'
        letsencrypt_k = f'/etc/letsencrypt/live/{domain}/privkey.pem'

        if os.path.exists(letsencrypt_c) and os.path.exists(letsencrypt_k):
            cert_file = letsencrypt_c
            key_file  = letsencrypt_k
            print(f"[SSL] Let's Encrypt sertifikasi bulundu: {domain}")
        else:
            cert_file = os.getenv('CERT_FILE', '/etc/ssl/certs/cert.pem')
            key_file  = os.getenv('KEY_FILE',  '/etc/ssl/private/key.pem')

        if os.path.exists(cert_file) and os.path.exists(key_file):
            try:
                ssl_context = ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER)
                ssl_context.load_cert_chain(certfile=cert_file, keyfile=key_file)
                print(f"[SSL] Sertifika yuklendi: {cert_file}")
            except Exception as e:
                print(f"[SSL] Sertifika yukleme hatasi ({e}) — HTTP modunda baslatiliyor.")
                use_https = False
                ssl_context = None
        else:
            print("[SSL] Sertifika bulunamadi — HTTP modunda baslatiliyor.")
            use_https = False

    protocol = 'HTTPS' if use_https else 'HTTP'

    print(f"  Protocol: {protocol:15} ({mode_reason})")
    print(f"  Port:     {port}")

    # ── IP tespiti ───────────────────────────────────────────────────────────
    import socket
    import urllib.request

    public_ip = None
    try:
        public_ip = urllib.request.urlopen(
            'http://169.254.169.254/latest/meta-data/public-ipv4', timeout=2
        ).read().decode('utf-8')
        print(f"  Public IP:   {public_ip}")
    except:
        public_ip = os.getenv('PUBLIC_IP', None)
        if public_ip:
            print(f"  Public IP:   {public_ip} (from env)")
        else:
            print("  Public IP:   Not found (checking env vars...)")

    try:
        s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        s.connect(("8.8.8.8", 80))
        local_ip = s.getsockname()[0]
        s.close()
        print(f"  Local IP:    {local_ip}")
    except:
        local_ip = "127.0.0.1"
        print(f"  Local IP:    {local_ip} (default)")

    frontend_ip     = public_ip if public_ip else local_ip
    frontend_domain = os.getenv('FRONTEND_DOMAIN', '')
    frontend_url    = frontend_domain if frontend_domain else frontend_ip

    # ── Config dosyası ───────────────────────────────────────────────────────
    config_ip   = public_ip if public_ip else os.getenv('ELASTIC_IP', frontend_ip)
    config_data = {
        'ip':       config_ip,
        'port':     port,
        'domain':   frontend_domain if frontend_domain else None,
        'protocol': protocol.lower(),
        'baseUrl':  f'{protocol.lower()}://{config_ip}:{port}',
        'apiUrl':   f'{protocol.lower()}://{config_ip}:{port}/api',
        'localUrl': f'{protocol.lower()}://localhost:{port}/api',
    }

    # Hem üst dizine hem mobil klasörüne yaz
    target_config_paths = [
        os.path.join(parent_dir, 'backend-config.json'),
        os.path.join(parent_dir, 'mobil', 'backend-config.json')
    ]
    for c_path in target_config_paths:
        try:
            if os.path.exists(os.path.dirname(c_path)):
                with open(c_path, 'w', encoding='utf-8') as f:
                    json.dump(config_data, f, indent=2, ensure_ascii=False)
                print(f"[CONFIG] Backend config dosyasi guncellendi: {c_path}")
        except Exception as e:
            print(f"[UYARI] Config dosyasi yazilamadi ({c_path}): {e}")

    # ── Namaz vakitleri ──────────────────────────────────────────────────────
    import time as _time
    _time.sleep(0.3)   # logger çıktılarının bitmesini bekle

    VAKIT_SEHIR = os.getenv('VAKIT_SEHIR', 'elazig')
    VAKIT_ILCE  = os.getenv('VAKIT_ILCE', '') or None

    vakit      = None
    vakit_hata = None
    try:
        with app.app_context():
            from backend.services.diyanet_scraper import get_or_fetch_city_prayer_times
            vakit = get_or_fetch_city_prayer_times(VAKIT_SEHIR, VAKIT_ILCE)
    except Exception as _e:
        vakit_hata = str(_e)

    def _v(d, *keys):
        """Birden fazla olası key'i dener, nested 'times' dict'ini de kontrol eder."""
        times = d.get('times', {}) if isinstance(d, dict) else {}
        for k in keys:
            val = d.get(k) if isinstance(d, dict) else None
            if val:
                return str(val)
            val = times.get(k) if isinstance(times, dict) else None
            if val:
                return str(val)
        return '--:--'

    from datetime import date as _date
    bugun    = _date.today().strftime("%d.%m.%Y")
    lokasyon = VAKIT_SEHIR.capitalize()
    if VAKIT_ILCE:
        lokasyon += f" / {VAKIT_ILCE.capitalize()}"

    SEP  = "=" * 72
    SEP2 = "-" * 72

    print(f"\n{SEP}")
    print(f"  FIKIR BACKEND  |  {protocol}  |  Port {port}  |  {bugun}")
    print(SEP2)
    print(f"  Yerel    : {protocol.lower()}://localhost:{port}")
    print(f"  Dahili IP: {protocol.lower()}://{local_ip}:{port}")
    if public_ip:
        print(f"  Public IP: {protocol.lower()}://{public_ip}:{port}")
    if frontend_domain:
        print(f"  Domain   : {protocol.lower()}://{frontend_domain}")
    print(f"  API URL  : {protocol.lower()}://{frontend_url}:{port}/api")
    print(f"  Debug    : {'Evet' if debug else 'Hayir'}  |  "
          f"HTTPS: {'Evet' if use_https else 'Hayir'}  |  "
          f"DB: {'PostgreSQL' if 'postgresql' in app.config['SQLALCHEMY_DATABASE_URI'] else 'SQLite'}")
    print(SEP2)

    if vakit and isinstance(vakit, dict):
        vakit_tarih = vakit.get('date', bugun)
        print(f"  NAMAZ VAKİTLERİ  |  {lokasyon}  |  {vakit_tarih}")
        print(f"  {'İmsak':<8} {_v(vakit, 'imsak'):<10}"
              f"  {'Güneş':<8} {_v(vakit, 'gunes', 'gunes', 'sunrise'):<10}"
              f"  {'Öğle':<8} {_v(vakit, 'ogle', 'dhuhr')}")
        print(f"  {'İkindi':<8} {_v(vakit, 'ikindi', 'asr'):<10}"
              f"  {'Akşam':<8} {_v(vakit, 'aksam', 'maghrib'):<10}"
              f"  {'Yatsı':<8} {_v(vakit, 'yatsi', 'isha')}")
    elif vakit_hata:
        print(f"  NAMAZ: Hata — {vakit_hata}")
    else:
        print(f"  NAMAZ: '{lokasyon}' icin veri yok — ilk API isteğinde otomatik çekilecek.")

    print(f"{SEP}\n")
    print("[BILGI] Sunucuyu durdurmak icin Ctrl+C tuslarina basin\n")

    # ── Sunucuyu başlat ──────────────────────────────────────────────────────
    try:
        app.run(
            host='0.0.0.0',
            port=port,
            ssl_context=ssl_context,
            debug=debug,
            threaded=True,
            use_reloader=debug,
        )
    except OSError as e:
        if 'Address already in use' in str(e) or 'already in use' in str(e).lower():
            print(f"\n[HATA] Port {port} zaten kullaniliyor!")
            print(f"  Linux: lsof -i :{port}  sonra: kill -9 <PID>")
            print(f"  Veya farkli port: PORT=5001 python start_server.py")
        else:
            print(f"\n[HATA] {e}")
        sys.exit(1)

except KeyboardInterrupt:
    print("\n\n[DURDURULDU] Sunucu durduruldu.")
    sys.exit(0)
except Exception as e:
    print(f"\n[HATA] {e}")
    import traceback
    traceback.print_exc()
    sys.exit(1)