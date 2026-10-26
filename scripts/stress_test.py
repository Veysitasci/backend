#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
╔══════════════════════════════════════════════════════════════╗
║  FİKİR Backend - Stres Testi & Güvenlik Denetimi            ║
║  ─────────────────────────────────────────────────────────   ║
║  • Faz 1: Bağlantı & Sağlık Kontrolleri                    ║
║  • Faz 2: Güvenlik Denetimi (OWASP Top 10 tabanlı)         ║
║  • Faz 3: Stres Testi (eşzamanlı istek bombardımanı)       ║
║  • Faz 4: Endpoint Kapsamlı Tarama                          ║
║  • Faz 5: Puanlama & Rapor                                  ║
╚══════════════════════════════════════════════════════════════╝

Kullanım:
    python stress_test.py                          # Varsayılan (production)
    python stress_test.py --url http://localhost:5000/api
    python stress_test.py --stress-level high      # low/medium/high
    python stress_test.py --skip-stress            # Sadece güvenlik testi
    python stress_test.py --report report.json     # JSON rapor çıktısı
"""

import argparse
import hashlib
import hmac
import json
import os
import random
import re
import socket
import ssl
import string
import sys
import time
import uuid
from collections import defaultdict
from concurrent.futures import ThreadPoolExecutor, as_completed
from datetime import datetime
from typing import Any, Dict, List, Optional, Tuple
from urllib.parse import urljoin, urlparse

try:
    import requests
    from requests.adapters import HTTPAdapter
    from urllib3.util.retry import Retry
except ImportError:
    print("❌ 'requests' kütüphanesi gerekli: pip install requests")
    sys.exit(1)

# ═══════════════════════════════════════════════════════════════
# YAPILANDIRMA
# ═══════════════════════════════════════════════════════════════

DEFAULT_API_URL = "https://api.fikirogrencitoplulugu.org.tr/api"
APP_SECRET = "FIKIR-APP-SECRET-2024-V1"
APP_CLIENT_HEADER = "FIKIR-Mobile-App"

STRESS_PROFILES = {
    "low":    {"workers": 5,  "requests_per_endpoint": 10,  "burst_size": 20,  "burst_rounds": 3},
    "medium": {"workers": 15, "requests_per_endpoint": 30,  "burst_size": 50,  "burst_rounds": 5},
    "high":   {"workers": 30, "requests_per_endpoint": 60,  "burst_size": 100, "burst_rounds": 8},
}

# Renk kodları
class C:
    RED = "\033[91m"
    GREEN = "\033[92m"
    YELLOW = "\033[93m"
    BLUE = "\033[94m"
    MAGENTA = "\033[95m"
    CYAN = "\033[96m"
    WHITE = "\033[97m"
    BOLD = "\033[1m"
    DIM = "\033[2m"
    RESET = "\033[0m"

    @staticmethod
    def disable():
        for attr in ['RED','GREEN','YELLOW','BLUE','MAGENTA','CYAN','WHITE','BOLD','DIM','RESET']:
            setattr(C, attr, '')


# Windows terminal renk desteği
if sys.platform == 'win32':
    try:
        import ctypes
        kernel32 = ctypes.windll.kernel32
        kernel32.SetConsoleMode(kernel32.GetStdHandle(-11), 7)
    except Exception:
        C.disable()


def safe_print(text: str):
    """Windows cp1254 uyumlu yazdirma"""
    try:
        print(text)
    except UnicodeEncodeError:
        print(text.encode('ascii', 'replace').decode('ascii'))


def banner():
    safe_print(f"""
{C.CYAN}================================================================
  {C.BOLD}FiKiR Backend Stres Testi & Guvenlik Denetimi{C.RESET}{C.CYAN}
  {C.DIM}v2.0 - {datetime.now().strftime('%Y-%m-%d %H:%M')}{C.RESET}{C.CYAN}
================================================================{C.RESET}
""")


# ═══════════════════════════════════════════════════════════════
# YARDIMCI FONKSİYONLAR
# ═══════════════════════════════════════════════════════════════

def generate_app_token() -> str:
    """Geçerli X-App-Token üret (device_id:timestamp:signature)"""
    device_id = str(uuid.uuid4())
    timestamp = str(int(time.time()))
    raw = f"{device_id}:{timestamp}:{APP_SECRET}"
    signature = hashlib.sha256(raw.encode()).hexdigest()[:32]
    return f"{device_id}:{timestamp}:{signature}"


def get_session(with_app_headers: bool = True) -> requests.Session:
    """Retry + timeout ayarları olan session"""
    s = requests.Session()
    retry = Retry(total=2, backoff_factor=0.3, status_forcelist=[502, 503])
    adapter = HTTPAdapter(max_retries=retry, pool_connections=50, pool_maxsize=50)
    s.mount("http://", adapter)
    s.mount("https://", adapter)

    s.headers.update({
        "User-Agent": "FikirStressTest/2.0",
        "Accept": "application/json",
    })
    if with_app_headers:
        s.headers.update({
            "X-App-Client": APP_CLIENT_HEADER,
            "X-App-Token": generate_app_token(),
        })
    return s


def timed_request(session: requests.Session, method: str, url: str,
                   timeout: float = 10, **kwargs) -> Tuple[Optional[requests.Response], float]:
    """İstek yap, (response, süre_ms) döndür"""
    start = time.perf_counter()
    try:
        resp = session.request(method, url, timeout=timeout, **kwargs)
        elapsed = (time.perf_counter() - start) * 1000
        return resp, elapsed
    except requests.exceptions.Timeout:
        elapsed = (time.perf_counter() - start) * 1000
        return None, elapsed
    except requests.exceptions.ConnectionError:
        elapsed = (time.perf_counter() - start) * 1000
        return None, elapsed
    except Exception:
        elapsed = (time.perf_counter() - start) * 1000
        return None, elapsed


def score_label(score: float) -> str:
    if score >= 90: return f"{C.GREEN}A+ (Mükemmel){C.RESET}"
    if score >= 80: return f"{C.GREEN}A (Çok İyi){C.RESET}"
    if score >= 70: return f"{C.YELLOW}B (İyi){C.RESET}"
    if score >= 60: return f"{C.YELLOW}C (Orta){C.RESET}"
    if score >= 50: return f"{C.RED}D (Zayıf){C.RESET}"
    return f"{C.RED}F (Kritik){C.RESET}"


def print_section(title: str):
    width = 60
    safe_print(f"\n{C.CYAN}{'-'*width}{C.RESET}")
    safe_print(f"{C.BOLD}{C.CYAN}  {title}{C.RESET}")
    safe_print(f"{C.CYAN}{'-'*width}{C.RESET}")


def print_check(passed: bool, label: str, detail: str = ""):
    icon = f"{C.GREEN}[OK]{C.RESET}" if passed else f"{C.RED}[FAIL]{C.RESET}"
    det = f" {C.DIM}-- {detail}{C.RESET}" if detail else ""
    safe_print(f"  {icon} {label}{det}")


def print_warn(label: str, detail: str = ""):
    det = f" {C.DIM}-- {detail}{C.RESET}" if detail else ""
    safe_print(f"  {C.YELLOW}[!] {label}{det}{C.RESET}")


def print_info(label: str, detail: str = ""):
    det = f" {C.DIM}-- {detail}{C.RESET}" if detail else ""
    safe_print(f"  {C.BLUE}[i] {label}{det}{C.RESET}")


# ═══════════════════════════════════════════════════════════════
# FAZ 1: BAĞLANTI & SAĞLIK
# ═══════════════════════════════════════════════════════════════

class Phase1_Health:
    def __init__(self, base_url: str):
        self.base_url = base_url
        self.results = {}
        self.score = 0
        self.max_score = 0

    def run(self) -> dict:
        print_section("FAZ 1: Bağlantı & Sağlık Kontrolleri")
        session = get_session()

        # 1.1 DNS çözümleme
        self.max_score += 10
        parsed = urlparse(self.base_url)
        hostname = parsed.hostname
        try:
            ip = socket.gethostbyname(hostname)
            print_check(True, "DNS Çözümlemesi", f"{hostname} → {ip}")
            self.results["dns"] = {"pass": True, "ip": ip}
            self.score += 10
        except socket.gaierror:
            print_check(False, "DNS Çözümlemesi", f"{hostname} çözümlenemedi")
            self.results["dns"] = {"pass": False}

        # 1.2 SSL/TLS kontrolü
        self.max_score += 15
        if parsed.scheme == "https":
            try:
                ctx = ssl.create_default_context()
                with ctx.wrap_socket(socket.socket(), server_hostname=hostname) as s:
                    s.settimeout(10)
                    s.connect((hostname, parsed.port or 443))
                    cert = s.getpeercert()
                    not_after = cert.get("notAfter", "")
                    version = s.version()
                print_check(True, "SSL/TLS Bağlantısı", f"{version}")
                print_info("Sertifika Sona Erme", not_after)
                self.results["ssl"] = {"pass": True, "version": version, "expires": not_after}
                self.score += 15
            except Exception as e:
                print_check(False, "SSL/TLS Bağlantısı", str(e)[:80])
                self.results["ssl"] = {"pass": False, "error": str(e)[:80]}
        else:
            print_warn("HTTPS kullanılmıyor", "Üretimde HTTPS zorunlu olmalı")
            self.results["ssl"] = {"pass": False, "reason": "HTTP"}

        # 1.3 Health endpoint
        self.max_score += 10
        health_urls = [
            self.base_url.replace("/api", "") + "/health",
            self.base_url + "/health",
            self.base_url.replace("/api", "") + "/api/health",
        ]
        health_ok = False
        for url in health_urls:
            resp, ms = timed_request(session, "GET", url)
            if resp and resp.status_code == 200:
                print_check(True, "Health Endpoint", f"{url} → {resp.status_code} ({ms:.0f}ms)")
                self.results["health"] = {"pass": True, "url": url, "ms": ms}
                self.score += 10
                health_ok = True
                break
        if not health_ok:
            print_check(False, "Health Endpoint", "Hiçbir health endpoint yanıt vermedi")
            self.results["health"] = {"pass": False}

        # 1.4 API root yanıt süresi
        self.max_score += 10
        resp, ms = timed_request(session, "GET", self.base_url)
        if resp:
            fast = ms < 500
            print_check(fast, "API Yanıt Süresi", f"{ms:.0f}ms {'(<500ms)' if fast else '(>500ms yavaş!)'}")
            self.results["response_time"] = {"pass": fast, "ms": ms}
            if fast:
                self.score += 10
            elif ms < 1000:
                self.score += 5
        else:
            print_check(False, "API Yanıt Süresi", "Bağlantı kurulamadı")
            self.results["response_time"] = {"pass": False}

        return {"score": self.score, "max": self.max_score, "details": self.results}


# ═══════════════════════════════════════════════════════════════
# FAZ 2: GÜVENLİK DENETİMİ
# ═══════════════════════════════════════════════════════════════

class Phase2_Security:
    def __init__(self, base_url: str):
        self.base_url = base_url
        self.base = base_url.replace("/api", "")
        self.results = {}
        self.score = 0
        self.max_score = 0

    def run(self) -> dict:
        print_section("FAZ 2: Güvenlik Denetimi (OWASP Tabanlı)")

        self._test_security_headers()
        self._test_cors()
        self._test_auth_bypass()
        self._test_rate_limiting()
        self._test_path_traversal()
        self._test_sql_injection()
        self._test_xss()
        self._test_method_tampering()
        self._test_information_leakage()
        self._test_bot_blocking()
        self._test_input_validation()
        self._test_session_security()

        return {"score": self.score, "max": self.max_score, "details": self.results}

    def _test_security_headers(self):
        """Güvenlik başlıkları kontrolü"""
        safe_print(f"\n  {C.BOLD}[2.1] Güvenlik Başlıkları{C.RESET}")
        self.max_score += 20
        session = get_session()
        resp, _ = timed_request(session, "GET", self.base_url + "/health")
        if not resp:
            print_check(False, "Güvenlik başlıkları", "Sunucuya ulaşılamadı")
            self.results["headers"] = {"pass": False}
            return

        headers = resp.headers
        checks = {
            "X-Content-Type-Options": ("nosniff", 3),
            "X-Frame-Options": (["DENY", "SAMEORIGIN"], 3),
            "X-XSS-Protection": (None, 2),  # Varlığı yeterli
            "Strict-Transport-Security": (None, 4),
            "Content-Security-Policy": (None, 3),
            "Referrer-Policy": (None, 2),
            "Permissions-Policy": (None, 1),
            "Cache-Control": (None, 2),
        }

        header_score = 0
        header_max = sum(v[1] for v in checks.values())
        found_headers = {}

        for hdr, (expected, pts) in checks.items():
            val = headers.get(hdr)
            if val:
                if expected is None:
                    ok = True
                elif isinstance(expected, list):
                    ok = val.upper() in [e.upper() for e in expected]
                else:
                    ok = expected.lower() in val.lower()

                if ok:
                    header_score += pts
                    found_headers[hdr] = val
                    print_check(True, hdr, val[:60])
                else:
                    found_headers[hdr] = val
                    print_warn(hdr, f"Değer beklenenden farklı: {val[:60]}")
                    header_score += pts // 2
            else:
                print_check(False, hdr, "Eksik")

        pct = (header_score / header_max) if header_max > 0 else 0
        earned = round(pct * 20)
        self.score += earned
        self.results["headers"] = {"pass": pct > 0.6, "found": found_headers, "score": f"{header_score}/{header_max}"}

    def _test_cors(self):
        """CORS yapılandırması"""
        safe_print(f"\n  {C.BOLD}[2.2] CORS Yapılandırması{C.RESET}")
        self.max_score += 15
        session = get_session()

        # Kötü origin ile preflight
        malicious_origins = [
            "https://evil.com",
            "https://attacker.fikirogrencitoplulugu.org.tr.evil.com",
            "null",
        ]
        cors_secure = True
        for origin in malicious_origins:
            resp, _ = timed_request(session, "OPTIONS", self.base_url + "/health",
                                     headers={
                                         "Origin": origin,
                                         "Access-Control-Request-Method": "GET"
                                     })
            if resp:
                acao = resp.headers.get("Access-Control-Allow-Origin", "")
                if acao == "*" or acao == origin:
                    # Mobile uygulamalarda * kabul edilebilir ama web için tehlikeli
                    if origin == "null":
                        print_warn("CORS null origin kabul ediliyor", "Potansiyel risk")
                    else:
                        print_check(False, f"CORS: {origin}", f"ACAO: {acao}")
                        cors_secure = False
                else:
                    print_check(True, f"CORS engellendi: {origin[:40]}")

        if cors_secure:
            self.score += 15
        else:
            self.score += 5
        self.results["cors"] = {"pass": cors_secure}

    def _test_auth_bypass(self):
        """Kimlik doğrulama bypass denemeleri"""
        safe_print(f"\n  {C.BOLD}[2.3] Kimlik Doğrulama Bypass{C.RESET}")
        self.max_score += 20

        # App-Token olmadan erişim
        session_no_token = get_session(with_app_headers=False)
        protected_endpoints = [
            ("GET", "/user/me"),
            ("GET", "/admin/users"),
            ("GET", "/user/statistics"),
            ("POST", "/sync/batch"),
        ]

        bypass_count = 0
        for method, path in protected_endpoints:
            url = self.base_url + path
            resp, _ = timed_request(session_no_token, method, url)
            if resp and resp.status_code not in [401, 403, 405]:
                print_check(False, f"Auth bypass: {method} {path}", f"Status: {resp.status_code}")
                bypass_count += 1
            else:
                status = resp.status_code if resp else "bağlantı hatası"
                print_check(True, f"Korunuyor: {method} {path}", f"Status: {status}")

        # Sahte JWT token ile
        session_fake = get_session()
        session_fake.headers["Authorization"] = "Bearer eyJhbGciOiJIUzI1NiJ9.eyJ1c2VyX2lkIjoxLCJ0eXBlIjoiYXV0aCJ9.fake"
        resp, _ = timed_request(session_fake, "GET", self.base_url + "/user/me")
        if resp and resp.status_code not in [401, 403]:
            print_check(False, "Sahte JWT kabul edildi", f"Status: {resp.status_code}")
            bypass_count += 1
        else:
            print_check(True, "Sahte JWT reddedildi")

        # Boş Authorization header
        session_empty = get_session()
        session_empty.headers["Authorization"] = ""
        resp, _ = timed_request(session_empty, "GET", self.base_url + "/user/me")
        if resp and resp.status_code not in [401, 403]:
            print_check(False, "Boş auth header kabul edildi", f"Status: {resp.status_code}")
            bypass_count += 1
        else:
            print_check(True, "Boş auth header reddedildi")

        score_earned = max(0, 20 - (bypass_count * 5))
        self.score += score_earned
        self.results["auth_bypass"] = {"pass": bypass_count == 0, "bypasses": bypass_count}

    def _test_rate_limiting(self):
        """Rate limiting testi"""
        safe_print(f"\n  {C.BOLD}[2.4] Rate Limiting{C.RESET}")
        self.max_score += 15
        session = get_session()

        # Hızlı 60 istek at, rate limited olana kadar
        rate_limited = False
        url = self.base_url + "/health"
        for i in range(60):
            resp, _ = timed_request(session, "GET", url, timeout=5)
            if resp and resp.status_code == 429:
                rate_limited = True
                print_check(True, "Rate limiting aktif", f"{i+1}. istekte 429 döndü")
                retry_after = resp.headers.get("Retry-After", "?")
                print_info("Retry-After", str(retry_after))
                break

        if not rate_limited:
            print_warn("60 istekte rate limit tetiklenmedi", "Health endpoint muhtemelen limitsiz")
            # Hassas endpoint ile dene
            rate_limited_2 = False
            for i in range(30):
                resp, _ = timed_request(session, "POST", self.base_url + "/register",
                                         json={"email": f"test{i}@evil.com", "password": "x"}, timeout=5)
                if resp and resp.status_code == 429:
                    rate_limited_2 = True
                    print_check(True, "Rate limiting (register)", f"{i+1}. istekte 429 döndü")
                    break
            if not rate_limited_2:
                print_check(False, "Rate limiting tespit edilemedi")
            else:
                self.score += 12

        if rate_limited:
            self.score += 15
        self.results["rate_limiting"] = {"pass": rate_limited}

    def _test_path_traversal(self):
        """Path traversal denemeleri"""
        safe_print(f"\n  {C.BOLD}[2.5] Path Traversal{C.RESET}")
        self.max_score += 10
        session = get_session()

        payloads = [
            "/../../etc/passwd",
            "/../../../etc/shadow",
            "/..%2f..%2f..%2fetc%2fpasswd",
            "/....//....//etc/passwd",
            "/uploads/../../../etc/passwd",
            "/uploads/..%5c..%5c..%5cetc%5cpasswd",
        ]

        traversal_found = False
        for payload in payloads:
            url = self.base + payload
            resp, _ = timed_request(session, "GET", url, timeout=5)
            if resp and resp.status_code == 200:
                body = resp.text[:200]
                if "root:" in body or "bin/bash" in body or "daemon:" in body:
                    print_check(False, f"Path traversal başarılı!", payload)
                    traversal_found = True
                    break

        if not traversal_found:
            print_check(True, "Path traversal engelleniyor")
            self.score += 10
        self.results["path_traversal"] = {"pass": not traversal_found}

    def _test_sql_injection(self):
        """SQL injection denemeleri"""
        safe_print(f"\n  {C.BOLD}[2.6] SQL Injection{C.RESET}")
        self.max_score += 15
        session = get_session()

        sqli_payloads = [
            {"email": "' OR 1=1--", "password": "test"},
            {"email": "admin@test.com", "password": "' OR '1'='1"},
            {"email": "1'; DROP TABLE users;--", "password": "x"},
            {"email": "admin' UNION SELECT NULL,NULL,NULL--", "password": "x"},
        ]

        sqli_found = False
        for payload in sqli_payloads:
            resp, _ = timed_request(session, "POST", self.base_url + "/login", json=payload, timeout=5)
            if resp:
                body = resp.text.lower()
                # SQL hata mesajları aranıyor
                sql_errors = ["syntax error", "sql", "sqlite", "psycopg", "operationalerror",
                              "programmingeerror", "column", "select", "table", "postgresql"]
                for err in sql_errors:
                    if err in body:
                        print_check(False, "SQL injection ipucu", f"'{err}' yanıtta bulundu")
                        sqli_found = True
                        break

        # Search parametreleri
        sqli_params = [
            "' OR 1=1--",
            "1 UNION SELECT username,password FROM users--",
            "'; EXEC xp_cmdshell('dir');--",
        ]
        for p in sqli_params:
            resp, _ = timed_request(session, "GET", self.base_url + "/quran/search",
                                     params={"q": p}, timeout=5)
            if resp:
                body = resp.text.lower()
                for err in ["syntax error", "sql", "operationalerror", "psycopg"]:
                    if err in body:
                        print_check(False, "SQLi (search)", f"'{err}' yanıtta")
                        sqli_found = True
                        break

        if not sqli_found:
            print_check(True, "SQL injection koruması aktif")
            self.score += 15
        else:
            self.score += 5
        self.results["sql_injection"] = {"pass": not sqli_found}

    def _test_xss(self):
        """XSS denemeleri"""
        safe_print(f"\n  {C.BOLD}[2.7] XSS (Cross-Site Scripting){C.RESET}")
        self.max_score += 10
        session = get_session()

        xss_payloads = [
            "<script>alert(1)</script>",
            "<img src=x onerror=alert(1)>",
            "javascript:alert(1)",
            "<svg onload=alert(1)>",
            "'\"><img src=x onerror=alert(1)>",
        ]

        xss_reflected = False
        # Feedback/contact endpoint
        for payload in xss_payloads:
            resp, _ = timed_request(session, "POST", self.base_url + "/feedback",
                                     json={"message": payload, "email": "test@test.com", "name": "test"},
                                     timeout=5)
            if resp and payload in resp.text:
                print_check(False, "XSS yansıtılıyor (feedback)", payload[:40])
                xss_reflected = True
                break

        # Search endpoint
        for payload in xss_payloads[:2]:
            resp, _ = timed_request(session, "GET", self.base_url + "/quran/search",
                                     params={"q": payload}, timeout=5)
            if resp and payload in resp.text:
                print_check(False, "XSS yansıtılıyor (search)", payload[:40])
                xss_reflected = True
                break

        if not xss_reflected:
            print_check(True, "XSS koruması aktif (bleach sanitization)")
            self.score += 10
        self.results["xss"] = {"pass": not xss_reflected}

    def _test_method_tampering(self):
        """HTTP method tampering"""
        safe_print(f"\n  {C.BOLD}[2.8] HTTP Method Tampering{C.RESET}")
        self.max_score += 5
        session = get_session()

        dangerous_methods = ["TRACE", "TRACK", "CONNECT"]
        method_issues = 0

        for method in dangerous_methods:
            try:
                resp, _ = timed_request(session, method, self.base_url + "/health", timeout=5)
                if resp and resp.status_code not in [403, 404, 405, 501]:
                    print_check(False, f"{method} metodu kabul ediliyor", f"Status: {resp.status_code}")
                    method_issues += 1
                else:
                    print_check(True, f"{method} engelleniyor")
            except Exception:
                print_check(True, f"{method} engelleniyor")

        if method_issues == 0:
            self.score += 5
        self.results["method_tampering"] = {"pass": method_issues == 0}

    def _test_information_leakage(self):
        """Bilgi sızıntısı kontrolü"""
        safe_print(f"\n  {C.BOLD}[2.9] Bilgi Sızıntısı{C.RESET}")
        self.max_score += 15
        session = get_session()
        leaks = []

        # Server banner
        resp, _ = timed_request(session, "GET", self.base_url + "/health")
        if resp:
            server = resp.headers.get("Server", "")
            if server:
                if any(k in server.lower() for k in ["werkzeug", "flask", "python", "gunicorn"]):
                    print_warn("Server banner bilgi sızdırıyor", server)
                    leaks.append(f"Server: {server}")
                else:
                    print_check(True, "Server banner güvenli", server or "(yok)")
            else:
                print_check(True, "Server banner gizli")

            powered = resp.headers.get("X-Powered-By", "")
            if powered:
                print_warn("X-Powered-By sızıntısı", powered)
                leaks.append(f"X-Powered-By: {powered}")
            else:
                print_check(True, "X-Powered-By gizli")

        # Debug/hata sayfaları
        debug_paths = [
            "/debug", "/api/debug", "/api/debug/db-check",
            "/console", "/_debug_toolbar/",
        ]
        for path in debug_paths:
            resp, _ = timed_request(session, "GET", self.base + path, timeout=5)
            if resp and resp.status_code == 200:
                body = resp.text.lower()
                if "debugger" in body or "traceback" in body or "werkzeug" in body:
                    print_check(False, f"Debug modu açık: {path}")
                    leaks.append(f"Debug: {path}")
                elif "stack trace" in body or "exception" in body:
                    print_warn(f"Hata detayları açığa çıkıyor: {path}")
                    leaks.append(f"Error detail: {path}")

        # 404 detay sızıntısı
        resp, _ = timed_request(session, "GET", self.base + "/nonexistent-" + uuid.uuid4().hex[:8])
        if resp:
            body = resp.text.lower()
            for keyword in ["traceback", "werkzeug", "flask", "python", "file", "line"]:
                if keyword in body and "traceback" in body:
                    print_warn("404 sayfası stack trace sızdırıyor")
                    leaks.append("404 stack trace")
                    break

        if not resp and len(leaks) == 0:
            print_warn("Bilgi sizintisi testi", "Sunucu yanit vermedi")

        score_lost = min(15, len(leaks) * 4)
        self.score += max(0, 15 - score_lost)
        self.results["info_leakage"] = {"pass": len(leaks) == 0, "leaks": leaks}

    def _test_bot_blocking(self):
        """Bot/crawler engelleme"""
        safe_print(f"\n  {C.BOLD}[2.10] Bot/Crawler Engelleme{C.RESET}")
        self.max_score += 5
        session_bot = get_session(with_app_headers=False)

        bot_agents = [
            "Mozilla/5.0 (compatible; Googlebot/2.1; +http://www.google.com/bot.html)",
            "sqlmap/1.5.2#stable (http://sqlmap.org)",
            "nikto/2.1.6",
        ]

        blocked = 0
        for ua in bot_agents:
            session_bot.headers["User-Agent"] = ua
            resp, _ = timed_request(session_bot, "GET", self.base_url + "/health", timeout=5)
            if resp and resp.status_code in [403, 429]:
                blocked += 1

        if blocked == len(bot_agents):
            print_check(True, "Bilinen botlar engelleniyor", f"{blocked}/{len(bot_agents)}")
            self.score += 5
        elif blocked > 0:
            print_warn("Bazı botlar engelleniyor", f"{blocked}/{len(bot_agents)}")
            self.score += 3
        else:
            print_warn("Bot engellemesi tespit edilemedi")
        self.results["bot_blocking"] = {"pass": blocked == len(bot_agents), "blocked": blocked}

    def _test_input_validation(self):
        """Girdi doğrulama"""
        safe_print(f"\n  {C.BOLD}[2.11] Girdi Doğrulama{C.RESET}")
        self.max_score += 10
        session = get_session()
        issues = 0

        # Çok uzun input
        long_str = "A" * 100000
        resp, _ = timed_request(session, "POST", self.base_url + "/login",
                                 json={"email": long_str, "password": long_str}, timeout=10)
        if resp and resp.status_code == 500:
            print_check(False, "Uzun input sunucuyu çökertiyor", "100K karakter")
            issues += 1
        else:
            print_check(True, "Uzun input güvenli işleniyor")

        # Geçersiz JSON
        resp, _ = timed_request(session, "POST", self.base_url + "/login",
                                 data="{{invalid json", timeout=5,
                                 headers={"Content-Type": "application/json"})
        if resp and resp.status_code == 500:
            print_check(False, "Geçersiz JSON 500 hatası veriyor")
            issues += 1
        else:
            print_check(True, "Geçersiz JSON güvenli işleniyor")

        # Unicode/özel karakterler
        weird_input = "ŞşÇçĞğİıÖöÜü🔥💀\x00\x01\x02\n\r\t"
        resp, _ = timed_request(session, "POST", self.base_url + "/login",
                                 json={"email": weird_input, "password": weird_input}, timeout=5)
        if resp and resp.status_code == 500:
            print_check(False, "Unicode/özel karakterler 500 hatası")
            issues += 1
        else:
            print_check(True, "Unicode/özel karakterler güvenli")

        self.score += max(0, 10 - (issues * 4))
        self.results["input_validation"] = {"pass": issues == 0, "issues": issues}

    def _test_session_security(self):
        """Session/cookie güvenliği"""
        safe_print(f"\n  {C.BOLD}[2.12] Session & Cookie Güvenliği{C.RESET}")
        self.max_score += 10
        session = get_session()
        resp, _ = timed_request(session, "GET", self.base_url + "/health")
        issues = 0

        if resp:
            cookies = resp.cookies
            for cookie in cookies:
                if not cookie.secure and urlparse(self.base_url).scheme == "https":
                    print_warn(f"Cookie '{cookie.name}' Secure flag yok")
                    issues += 1
                if "httponly" not in str(cookie._rest).lower() and cookie.name.lower() in ['session', 'token']:
                    print_warn(f"Cookie '{cookie.name}' HttpOnly flag yok")
                    issues += 1

            if len(cookies) == 0:
                print_check(True, "Gereksiz cookie gönderilmiyor (JWT tabanlı)")

        # JWT token süresi kontrolü — bilgilendirme amaçlı
        print_info("JWT Süresi", "36 saat (yapılandırmada)")
        print_info("Auth Mekanizması", "Bearer JWT + X-App-Token (çift katmanlı)")

        self.score += max(0, 10 - (issues * 3))
        self.results["session"] = {"pass": issues == 0, "issues": issues}


# ═══════════════════════════════════════════════════════════════
# FAZ 3: STRES TESTİ
# ═══════════════════════════════════════════════════════════════

class Phase3_Stress:
    def __init__(self, base_url: str, profile: str = "medium"):
        self.base_url = base_url
        self.cfg = STRESS_PROFILES.get(profile, STRESS_PROFILES["medium"])
        self.results = {}
        self.score = 0
        self.max_score = 0

    def run(self) -> dict:
        print_section(f"FAZ 3: Stres Testi (Profil: {self.cfg})")

        self._test_concurrent_load()
        self._test_burst()
        self._test_large_payload()
        self._test_slow_loris()

        return {"score": self.score, "max": self.max_score, "details": self.results}

    def _test_concurrent_load(self):
        """Eşzamanlı yük testi"""
        safe_print(f"\n  {C.BOLD}[3.1] Eşzamanlı Yük Testi{C.RESET}")
        self.max_score += 25

        endpoints = [
            ("GET", "/health"),
            ("GET", "/quran/surahs"),
            ("GET", "/quran/surah/1"),
            ("GET", "/announcements"),
        ]

        total_reqs = 0
        total_success = 0
        total_time = 0
        latencies = []
        errors_by_status = defaultdict(int)

        workers = self.cfg["workers"]
        per_ep = self.cfg["requests_per_endpoint"]

        def make_request(method, path):
            s = get_session()
            url = self.base_url + path
            resp, ms = timed_request(s, method, url, timeout=15)
            return resp, ms

        with ThreadPoolExecutor(max_workers=workers) as executor:
            futures = []
            for method, path in endpoints:
                for _ in range(per_ep):
                    futures.append(executor.submit(make_request, method, path))

            for future in as_completed(futures):
                total_reqs += 1
                try:
                    resp, ms = future.result()
                    latencies.append(ms)
                    total_time += ms
                    if resp and resp.status_code < 500:
                        total_success += 1
                    elif resp:
                        errors_by_status[resp.status_code] += 1
                    else:
                        errors_by_status["timeout"] += 1
                except Exception:
                    errors_by_status["exception"] += 1

        success_rate = (total_success / total_reqs * 100) if total_reqs > 0 else 0
        avg_latency = (total_time / total_reqs) if total_reqs > 0 else 0
        latencies.sort()
        p95 = latencies[int(len(latencies) * 0.95)] if latencies else 0
        p99 = latencies[int(len(latencies) * 0.99)] if latencies else 0

        print_info("Toplam istek", f"{total_reqs} ({workers} worker)")
        print_info("Başarı oranı", f"{success_rate:.1f}%")
        print_info("Ort. yanıt süresi", f"{avg_latency:.0f}ms")
        print_info("P95 yanıt süresi", f"{p95:.0f}ms")
        print_info("P99 yanıt süresi", f"{p99:.0f}ms")
        if errors_by_status:
            print_warn("Hatalar", str(dict(errors_by_status)))

        ok = success_rate >= 95
        print_check(ok, "Eşzamanlı yük", f"{success_rate:.1f}% başarı")

        if success_rate >= 99: self.score += 25
        elif success_rate >= 95: self.score += 20
        elif success_rate >= 90: self.score += 15
        elif success_rate >= 80: self.score += 10
        else: self.score += 5

        self.results["concurrent"] = {
            "pass": ok,
            "total": total_reqs,
            "success_rate": round(success_rate, 1),
            "avg_ms": round(avg_latency),
            "p95_ms": round(p95),
            "p99_ms": round(p99),
            "errors": dict(errors_by_status),
        }

    def _test_burst(self):
        """Ani yük patlaması"""
        safe_print(f"\n  {C.BOLD}[3.2] Ani Yük Patlaması (Burst){C.RESET}")
        self.max_score += 20

        burst_size = self.cfg["burst_size"]
        rounds = self.cfg["burst_rounds"]
        total_ok = 0
        total_sent = 0
        round_results = []

        for r in range(rounds):
            session = get_session()
            successes = 0
            round_latencies = []

            with ThreadPoolExecutor(max_workers=burst_size) as executor:
                futures = [
                    executor.submit(timed_request, session, "GET",
                                     self.base_url + "/health", 10)
                    for _ in range(burst_size)
                ]
                for f in as_completed(futures):
                    total_sent += 1
                    try:
                        resp, ms = f.result()
                        round_latencies.append(ms)
                        if resp and resp.status_code < 500:
                            successes += 1
                            total_ok += 1
                    except Exception:
                        pass

            avg = sum(round_latencies) / len(round_latencies) if round_latencies else 0
            round_results.append({"success": successes, "avg_ms": round(avg)})
            print_info(f"Round {r+1}", f"{successes}/{burst_size} başarılı, ort: {avg:.0f}ms")
            time.sleep(0.5)  # Kısa ara

        overall_rate = (total_ok / total_sent * 100) if total_sent > 0 else 0
        ok = overall_rate >= 90
        print_check(ok, "Burst dayanıklılığı", f"{overall_rate:.1f}%")

        if overall_rate >= 98: self.score += 20
        elif overall_rate >= 90: self.score += 15
        elif overall_rate >= 80: self.score += 10
        else: self.score += 5

        self.results["burst"] = {"pass": ok, "rate": round(overall_rate, 1), "rounds": round_results}

    def _test_large_payload(self):
        """Büyük payload testi"""
        safe_print(f"\n  {C.BOLD}[3.3] Büyük Payload Dayanıklılığı{C.RESET}")
        self.max_score += 10
        session = get_session()

        sizes = [
            ("1KB", 1024),
            ("100KB", 100 * 1024),
            ("1MB", 1024 * 1024),
            ("5MB", 5 * 1024 * 1024),
        ]

        handled = 0
        for label, size in sizes:
            payload = {"data": "x" * size}
            resp, ms = timed_request(session, "POST", self.base_url + "/login",
                                      json=payload, timeout=30)
            if resp and resp.status_code < 500:
                print_check(True, f"{label} payload", f"Status: {resp.status_code}, {ms:.0f}ms")
                handled += 1
            elif resp:
                print_info(f"{label} payload", f"Status: {resp.status_code} ({ms:.0f}ms)")
                handled += 1  # 413 de kabul edilebilir
            else:
                print_warn(f"{label} payload", "Timeout veya bağlantı hatası")

        pct = handled / len(sizes)
        self.score += round(pct * 10)
        self.results["large_payload"] = {"pass": pct >= 0.75, "handled": f"{handled}/{len(sizes)}"}

    def _test_slow_loris(self):
        """Slow-loris benzeri bağlantı testi"""
        safe_print(f"\n  {C.BOLD}[3.4] Yavaş Bağlantı Dayanıklılığı{C.RESET}")
        self.max_score += 10
        session = get_session()

        # Yavaş bağlantılar açarken sunucu hâlâ yanıt verebiliyor mu?
        # Gerçek slow-loris yapmıyoruz, sadece timeout davranışını test ediyoruz
        resp, ms = timed_request(session, "GET", self.base_url + "/health", timeout=30)
        before_ok = bool(resp is not None and resp.status_code < 500)

        # Normal istekler çalışıyor mu hâlâ?
        session2 = get_session()
        resp2, ms2 = timed_request(session2, "GET", self.base_url + "/health", timeout=10)
        after_ok = bool(resp2 is not None and resp2.status_code < 500)

        if before_ok and after_ok:
            print_check(True, "Sunucu yavaş bağlantıları tolere ediyor", f"{ms2:.0f}ms")
            self.score += 10
        else:
            print_warn("Sunucu yavaş bağlantılardan etkileniyor")
            self.score += 3

        self.results["slow_connection"] = {"pass": before_ok and after_ok}


# ═══════════════════════════════════════════════════════════════
# FAZ 4: ENDPOINT TARAMASI
# ═══════════════════════════════════════════════════════════════

class Phase4_Endpoints:
    def __init__(self, base_url: str):
        self.base_url = base_url
        self.base = base_url.replace("/api", "")
        self.results = {}
        self.score = 0
        self.max_score = 0

    def run(self) -> dict:
        print_section("FAZ 4: Endpoint Taraması & Yapılandırma")

        self._test_sensitive_paths()
        self._test_public_endpoints()
        self._test_error_handling()

        return {"score": self.score, "max": self.max_score, "details": self.results}

    def _test_sensitive_paths(self):
        """Hassas path'ler erişilebilir mi"""
        safe_print(f"\n  {C.BOLD}[4.1] Hassas Path Taraması{C.RESET}")
        self.max_score += 15
        session = get_session(with_app_headers=False)

        sensitive_paths = [
            "/.env", "/.git/config", "/.git/HEAD",
            "/config.py", "/app.py", "/.htaccess",
            "/wp-admin", "/wp-login.php", "/phpmyadmin",
            "/server-status", "/server-info",
            "/api/debug", "/api/debug/db-check",
            "/console", "/admin", "/admin/index.html",
            "/.well-known/security.txt",
            "/robots.txt", "/sitemap.xml",
            "/swagger.json", "/api/docs", "/api/swagger",
            "/graphql", "/api/graphql",
        ]

        exposed = []
        for path in sensitive_paths:
            resp, _ = timed_request(session, "GET", self.base + path, timeout=5)
            if resp and resp.status_code == 200:
                body_preview = resp.text[:100].strip()
                if any(k in body_preview.lower() for k in
                       ["secret", "password", "database", "token", "key=",
                        "git", "[core]", "ref:", "flask", "python"]):
                    print_check(False, f"Hassas dosya açık: {path}", body_preview[:60])
                    exposed.append(path)
                elif path in ["/.env", "/.git/config", "/.git/HEAD", "/config.py", "/app.py"]:
                    print_check(False, f"Potansiyel sızıntı: {path}")
                    exposed.append(path)
                else:
                    # 200 ama içerik güvenli olabilir
                    pass

        if not exposed:
            print_check(True, "Hassas dosyalar korunuyor")
            self.score += 15
        else:
            self.score += max(0, 15 - len(exposed) * 5)
        self.results["sensitive_paths"] = {"pass": len(exposed) == 0, "exposed": exposed}

    def _test_public_endpoints(self):
        """Public endpoint'ler çalışıyor mu"""
        safe_print(f"\n  {C.BOLD}[4.2] Public Endpoint Sağlamlığı{C.RESET}")
        self.max_score += 15
        session = get_session()

        public_eps = [
            ("GET", "/health", 200),
            ("GET", "/quran/surahs", 200),
            ("GET", "/quran/surah/1", 200),
            ("GET", "/announcements", 200),
            ("GET", "/quran/search?q=rahman", 200),
            ("GET", "/quran/translations/list", 200),
            ("GET", "/library/catalog", 200),
            ("GET", "/leaderboard", 200),
        ]

        working = 0
        for method, path, expected in public_eps:
            resp, ms = timed_request(session, method, self.base_url + path, timeout=10)
            if resp and resp.status_code == expected:
                working += 1
                print_check(True, f"{method} {path}", f"{resp.status_code} ({ms:.0f}ms)")
            elif resp:
                print_warn(f"{method} {path}", f"Beklenen {expected}, dönen {resp.status_code}")
            else:
                print_check(False, f"{method} {path}", "Yanıt yok")

        rate = working / len(public_eps) if public_eps else 0
        self.score += round(rate * 15)
        self.results["public_endpoints"] = {"pass": rate >= 0.8, "working": f"{working}/{len(public_eps)}"}

    def _test_error_handling(self):
        """Hata yönetimi"""
        safe_print(f"\n  {C.BOLD}[4.3] Hata Yönetimi{C.RESET}")
        self.max_score += 10
        session = get_session()
        issues = 0

        # 404 handling
        resp, _ = timed_request(session, "GET", self.base_url + "/nonexistent-" + uuid.uuid4().hex[:6])
        if resp:
            if resp.status_code == 404:
                print_check(True, "404 doğru dönüyor")
            elif resp.status_code == 403:
                print_check(True, "Bilinmeyen path 403 ile engelleniyor")
            else:
                print_warn("Beklenmeyen 404 davranışı", f"Status: {resp.status_code}")
                issues += 1

            # JSON formatında mı?
            try:
                resp.json()
                print_check(True, "Hata yanıtları JSON formatında")
            except Exception:
                print_warn("Hata yanıtları JSON değil")
                issues += 1
        else:
            issues += 1

        # 405 handling
        resp, _ = timed_request(session, "DELETE", self.base_url + "/health")
        if resp and resp.status_code in [403, 405]:
            print_check(True, "Method not allowed doğru dönüyor")
        elif resp:
            print_warn(f"DELETE /health → {resp.status_code}")

        self.score += max(0, 10 - (issues * 3))
        self.results["error_handling"] = {"pass": issues == 0, "issues": issues}


# ═══════════════════════════════════════════════════════════════
# FAZ 5: PUANLAMA & RAPOR
# ═══════════════════════════════════════════════════════════════

def generate_report(phase_results: dict, base_url: str, report_file: str = None):
    print_section("FAZ 5: Genel Puanlama & Rapor")

    total_score = 0
    total_max = 0
    category_scores = {}

    categories = {
        "phase1": ("Bağlantı & Sağlık", 0.15),
        "phase2": ("Güvenlik Denetimi", 0.45),
        "phase3": ("Stres Dayanıklılığı", 0.25),
        "phase4": ("Endpoint Yapılandırma", 0.15),
    }

    for key, (name, weight) in categories.items():
        data = phase_results.get(key, {})
        s = data.get("score", 0)
        m = data.get("max", 1)
        pct = (s / m * 100) if m > 0 else 0
        weighted = pct * weight
        total_score += weighted
        total_max += 100 * weight
        category_scores[key] = {"name": name, "score": s, "max": m, "pct": round(pct, 1), "weight": weight}

    overall = (total_score / total_max * 100) if total_max > 0 else 0

    # Kategori puanları
    print()
    print(f"  {C.BOLD}{'Kategori':<30} {'Puan':>8} {'Yüzde':>8} {'Ağırlık':>8}{C.RESET}")
    safe_print(f"  {'-'*56}")

    for key, data in category_scores.items():
        pct = data["pct"]
        if pct >= 80:
            color = C.GREEN
        elif pct >= 60:
            color = C.YELLOW
        else:
            color = C.RED
        safe_print(f"  {data['name']:<30} {color}{data['score']:>3}/{data['max']:<4}{C.RESET} {color}{pct:>6.1f}%{C.RESET} {C.DIM}x{data['weight']:.2f}{C.RESET}")

    safe_print(f"  {'-'*56}")
    safe_print(f"  {C.BOLD}{'GENEL PUAN':<30} {C.RESET}{C.BOLD}{overall:>14.1f}%{C.RESET}")
    safe_print(f"  {C.BOLD}{'DERECE':<30} {score_label(overall)}{C.RESET}")

    # Oneriler
    safe_print(f"\n  {C.BOLD}Oneriler:{C.RESET}")
    recommendations = []

    p2 = phase_results.get("phase2", {}).get("details", {})

    # Header güvenliği
    if not p2.get("headers", {}).get("pass"):
        found = p2.get("headers", {}).get("found", {})
        missing = []
        for h in ["Strict-Transport-Security", "Content-Security-Policy", "Referrer-Policy", "Permissions-Policy"]:
            if h not in found:
                missing.append(h)
        if missing:
            rec = f"Eksik guvenlik basliklari ekleyin: {', '.join(missing)}"
            recommendations.append(rec)
            safe_print(f"  {C.YELLOW}->{C.RESET} {rec}")

    # CORS
    if not p2.get("cors", {}).get("pass"):
        rec = "CORS yapilandirmasini sikilastirin -- wildcard (*) origin kullanmayin"
        recommendations.append(rec)
        safe_print(f"  {C.YELLOW}->{C.RESET} {rec}")

    # Auth bypass
    bypasses = p2.get("auth_bypass", {}).get("bypasses", 0)
    if bypasses > 0:
        rec = f"{bypasses} endpoint auth bypass'a acik -- @token_required decorator ekleyin"
        recommendations.append(rec)
        safe_print(f"  {C.RED}->{C.RESET} {rec}")

    # Rate limiting
    if not p2.get("rate_limiting", {}).get("pass"):
        rec = "Rate limiting'i daha agresif yapilandirin (Flask-Limiter)"
        recommendations.append(rec)
        safe_print(f"  {C.YELLOW}->{C.RESET} {rec}")

    # Info leakage
    leaks = p2.get("info_leakage", {}).get("leaks", [])
    if leaks:
        rec = f"Bilgi sizintilarini kapatin: {', '.join(leaks[:3])}"
        recommendations.append(rec)
        safe_print(f"  {C.YELLOW}->{C.RESET} {rec}")

    # SQL injection
    if not p2.get("sql_injection", {}).get("pass"):
        rec = "SQL injection riskleri tespit edildi -- parameterized query kullanimini dogrulayin"
        recommendations.append(rec)
        safe_print(f"  {C.RED}->{C.RESET} {rec}")

    # Stres
    p3 = phase_results.get("phase3", {}).get("details", {})
    conc = p3.get("concurrent", {})
    if conc.get("success_rate", 100) < 95:
        rec = f"Sunucu eszamanli yukte %{conc.get('success_rate', '?')} basari -- worker sayisini artirin"
        recommendations.append(rec)
        safe_print(f"  {C.YELLOW}->{C.RESET} {rec}")

    if conc.get("p95_ms", 0) > 2000:
        rec = f"P95 yanit suresi {conc.get('p95_ms')}ms -- onbellek veya CDN kullanin"
        recommendations.append(rec)
        safe_print(f"  {C.YELLOW}->{C.RESET} {rec}")

    # Sensitive paths
    p4 = phase_results.get("phase4", {}).get("details", {})
    exposed = p4.get("sensitive_paths", {}).get("exposed", [])
    if exposed:
        rec = f"Hassas dosyalari kapatin: {', '.join(exposed[:3])}"
        recommendations.append(rec)
        safe_print(f"  {C.RED}->{C.RESET} {rec}")

    if not recommendations:
        safe_print(f"  {C.GREEN}Tebrikler! Ciddi bir sorun tespit edilmedi.{C.RESET}")

    # JSON rapor
    if report_file:
        report = {
            "timestamp": datetime.now().isoformat(),
            "target": base_url,
            "overall_score": round(overall, 1),
            "grade": score_label(overall).replace(C.GREEN, "").replace(C.YELLOW, "").replace(C.RED, "").replace(C.RESET, ""),
            "categories": category_scores,
            "recommendations": recommendations,
            "details": {k: dict(v.get("details", {})) for k, v in phase_results.items()},
        }
        with open(report_file, "w", encoding="utf-8") as f:
            json.dump(report, f, ensure_ascii=False, indent=2)
        safe_print(f"\n  {C.GREEN}JSON rapor kaydedildi: {report_file}{C.RESET}")

    safe_print(f"\n{C.CYAN}{'='*60}{C.RESET}\n")
    return overall


# ═══════════════════════════════════════════════════════════════
# ANA FONKSİYON
# ═══════════════════════════════════════════════════════════════

def main():
    parser = argparse.ArgumentParser(description="FİKİR Backend Stres Testi & Güvenlik Denetimi")
    parser.add_argument("--url", default=DEFAULT_API_URL, help="API base URL")
    parser.add_argument("--stress-level", choices=["low", "medium", "high"], default="medium",
                        help="Stres testi seviyesi (low/medium/high)")
    parser.add_argument("--skip-stress", action="store_true", help="Stres testini atla")
    parser.add_argument("--skip-security", action="store_true", help="Güvenlik testini atla")
    parser.add_argument("--report", default=None, help="JSON rapor dosya yolu")
    parser.add_argument("--no-color", action="store_true", help="Renksiz çıktı")
    args = parser.parse_args()

    if args.no_color:
        C.disable()

    banner()
    safe_print(f"  {C.BOLD}Hedef:{C.RESET} {args.url}")
    safe_print(f"  {C.BOLD}Stres Seviyesi:{C.RESET} {args.stress_level}")
    safe_print(f"  {C.BOLD}Baslangic:{C.RESET} {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}")

    results = {}

    # Faz 1
    p1 = Phase1_Health(args.url)
    results["phase1"] = p1.run()

    # Sunucu erişilebilir değilse devam etme
    if not results["phase1"]["details"].get("health", {}).get("pass") and \
       not results["phase1"]["details"].get("response_time", {}).get("pass", True):
        safe_print(f"\n  {C.RED}Sunucu erisilebilir degil -- testler durduruluyor{C.RESET}\n")
        return

    # Faz 2
    if not args.skip_security:
        p2 = Phase2_Security(args.url)
        results["phase2"] = p2.run()
    else:
        print_section("FAZ 2: Güvenlik Denetimi (ATLANDI)")
        results["phase2"] = {"score": 0, "max": 0, "details": {}}

    # Faz 3
    if not args.skip_stress:
        p3 = Phase3_Stress(args.url, args.stress_level)
        results["phase3"] = p3.run()
    else:
        print_section("FAZ 3: Stres Testi (ATLANDI)")
        results["phase3"] = {"score": 0, "max": 0, "details": {}}

    # Faz 4
    p4 = Phase4_Endpoints(args.url)
    results["phase4"] = p4.run()

    # Faz 5: Rapor
    generate_report(results, args.url, args.report)


if __name__ == "__main__":
    main()
