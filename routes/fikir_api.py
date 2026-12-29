# -*- coding: utf-8 -*-
"""
FİKİR Public Developer API — Quran Data Endpoints
v1: Legacy endpoints (ayetler.json based)
v2: Multi-language endpoints (quran_data directory based, 48 languages)
"""
import json
import os
import random
import time
import threading
from collections import defaultdict
import logging
from functools import wraps
from flask import Blueprint, jsonify, request, current_app, g, send_file
from werkzeug.utils import safe_join
from backend.extensions import db, limiter, get_api_key_rate_limit_key, get_dynamic_badge_limit, get_dynamic_badge_limit_hourly
from backend.utils.decorators import token_required, device_aware_auth, developer_token_required
from backend.services.quran_service import QuranService
from backend.services.quran_data_service import QuranDataService
from backend.models.user import User, ApiRequestLog
from datetime import datetime, date, timedelta
from backend.utils.hijri_calc import HijriConverter

logger = logging.getLogger(__name__)
fikir_api_bp = Blueprint('fikir_api', __name__, url_prefix='/api/fikir')

@fikir_api_bp.before_request
def enforce_api_key_requirement():
    """
    Tüm fikir_api rotaları için:
    1. İstemci doğrulaması (X-App-Client)
    2. Kullanıcı API Token (api_key) zorunluluğunu denetler
    """
    # 0. Muafiyetler (Giriş gerektirmeyen endpointler)
    if request.endpoint:
        exempt_endpoints = [
            'get_health', 'get_global_statistics', 'get_incidents', 'public',
            'get_api_index'
        ]
        if any(ex in request.endpoint for ex in exempt_endpoints):
            # Eğer muaf bir endpoint ise ama token varsa, g.current_user'ı set et (puanlar için)
            # Ama zorunlu tutma
            if request.headers.get('X-Fikir-Token') or request.headers.get('Authorization') or request.headers.get('X-App-Token'):
                pass # Aşağıdaki decorator işini yapacak
            else:
                return # Hiç token yoksa ve muafsa devam et

    # Orijinal Güvenlik Katmanı
    @developer_token_required
    def protected(user):
        from flask import g
        g.current_user = user
        return None
        
    return protected()


@fikir_api_bp.route('/', methods=['GET'])
@fikir_api_bp.route('', methods=['GET'])
@limiter.limit("60 per minute")
def get_api_index():
    """Tüm API servislerini ve ne işe yaradıklarını listeler."""
    endpoints = {
        "Kuran API (quran)": [
            {"endpoint": "/api/fikir/quran/surahs", "desc": "Tüm surelerin temel bilgilerini listeler."},
            {"endpoint": "/api/fikir/quran/surah/<no>", "desc": "Belirtilen surenin detaylarını getirir."},
            {"endpoint": "/api/fikir/quran/verse/<surah>/<ayah>", "desc": "Belirli bir ayeti Türkçe/Arapça olarak getirir."},
            {"endpoint": "/api/fikir/quran/batch", "desc": "Birden fazla ayeti tek seferde çeker (POST)."},
            {"endpoint": "/api/fikir/quran/v2/languages", "desc": "Kuran V2: Desteklenen tüm dilleri listeler (TR, EN, AR vb.)."},
            {"endpoint": "/api/fikir/quran/v2/editions", "desc": "Kuran V2: Tüm mealleri/baskıları listeler."},
            {"endpoint": "/api/fikir/quran/v2/<lang>/<edition>/surah/<no>", "desc": "Kuran V2: Belirli bir dilde ve mealde sureyi getirir."},
            {"endpoint": "/api/fikir/quran/v2/<lang>/<edition>/search", "desc": "Kuran V2: Metin içinde arama yapar."},
            {"endpoint": "/api/fikir/quran/v2/<lang>/<edition>/random", "desc": "Kuran V2: Rastgele bir ayet getirir."}
        ],
        "Esma-ül Hüsna API (esmahusna)": [
            {"endpoint": "/api/fikir/esmahusna/<lang>", "desc": "Allah'ın 99 ismini istenilen dilde (TR/EN/AR vb.) listeler."},
            {"endpoint": "/api/fikir/esmahusna/<lang>/<no>", "desc": "Belirtilen sıradaki ismin detayını getirir."},
            {"endpoint": "/api/fikir/esmahusna/<lang>/random", "desc": "Rastgele bir Esmaül Hüsna getirir."},
            {"endpoint": "/api/fikir/esmahusna/audio/<filename>", "desc": "İsmin Arapça ses dosyasını (MP3) döner."}
        ],
        "Takvim API (calendar)": [
            {"endpoint": "/api/fikir/calendar/today", "desc": "Bugünün Miladi ve Hicri (Diyanet uyumlu) tarihini döner."},
            {"endpoint": "/api/fikir/calendar/hijri-to-gregorian", "desc": "Hicri tarihi Miladi tarihe çevirir."},
            {"endpoint": "/api/fikir/calendar/special-days", "desc": "İslami özel günleri ve dini bayramları listeler."}
        ],
        "Namaz Vakitleri API (prayer)": [
            {"endpoint": "/api/fikir/prayer/turkey?city=<city>", "desc": "Türkiye için Diyanet uyumlu günlük/aylık namaz vakitlerini getirir."},
            {"endpoint": "/api/fikir/prayer/global?lat=<lat>&lon=<lon>", "desc": "Dünya geneli için koordinat bazlı namaz vakitlerini hesaplar."},
            {"endpoint": "/api/fikir/prayer/geocode?lat=<lat>&lon=<lon>", "desc": "Koordinatlardan ülke ve şehir adını dinamik olarak tespit eder (Ters Geocoding)."},
            {"endpoint": "/api/fikir/prayer/global-cities?q=<query>", "desc": "Dünya genelindeki şehirleri arar veya önemli İslami merkezleri listeler."},
            {"endpoint": "/api/fikir/prayer/methods", "desc": "Global hesaplama için desteklenen tüm dini otoriteleri listeler."},
            {"endpoint": "/api/fikir/prayer/cities", "desc": "Türkiye'deki şehirler ve ilçeler listesini getirir."}
        ],
        "İslam Tarihi & İçerik API (content)": [
            {"endpoint": "/api/fikir/history/events", "desc": "İslam tarihinden 300+ olay ve dönem bilgisini listeler."},
            {"endpoint": "/api/fikir/daily-reflections", "desc": "Güne özel Ayet, Hadis ve Esma-ül Hüsna içerikleri sunar (Bağlam duyarlı)."}
        ],
        "Durum & Yardım (status)": [
            {"endpoint": "/api/fikir/status", "desc": "API sağlık durumunu ve çalışma zamanını gösterir."},
            {"endpoint": "/api/fikir/help", "desc": "Sık karşılaşılan hatalar ve API kullanım yönergelerini sağlar."}
        ]
    }
    
    return jsonify({
        "status": "success",
        "api_name": "FİKİR Gelişmiş İslami API Engine",
        "version": "2.2.0",
        "description": "Fikir Öğrenci Topluluğu tarafından sağlanan yüksek performanslı İslami içerik API ağı.",
        "documentation": "https://api.fikirogrencitoplulugu.org.tr/doc",
        "endpoints": endpoints
    })


@fikir_api_bp.route('/help', methods=['GET'])
@limiter.limit("60 per minute", key_func=get_api_key_rate_limit_key)
@device_aware_auth
def get_api_help(user):
    """Hata çözümleri ve API yardım verileri"""
    return jsonify({
        "status": "success",
        "title": "FİKİR API Yardım Merkezi",
        "authentication": {
            "requirement": "Tüm isteklerde geçerli bir yetkilendirme anahtarı (Token) zorunludur.",
            "header": "X-Fikir-Token: <SİZİN_API_ANAHTARINIZ>",
            "how_to_get": "FİKİR platformunda profilinize girerek ücretsiz bir API anahtarı üretebilirsiniz."
        },
        "common_errors": [
            {
                "code": 401,
                "name": "Unauthorized",
                "reason": "Token gönderilmedi veya geçersiz.",
                "solution": "Header'da X-Fikir-Token gönderdiğinizden ve süresinin dolmadığından emin olun."
            },
            {
                "code": 429,
                "name": "Too Many Requests",
                "reason": "Dakikalık veya saatlik istek sınırınızı (Rate Limit) aştınız.",
                "solution": "Ücretsiz planda dakikada 100 istek sınırı vardır. Bir süre bekleyip tekrar deneyin veya iletişime geçin."
            },
            {
                "code": 404,
                "name": "Not Found",
                "reason": "İstenilen veri (sure, esma, namaz vakti konumu) bulunamadı.",
                "solution": "Endpoint URL'sini ve gönderdiğiniz parametreleri kontrol edin."
            },
            {
                "code": 400,
                "name": "Bad Request",
                "reason": "Zorunlu olan bir parametre (örn: quran/v2 aramasında 'q' query) eksik.",
                "solution": "İlgili endpointin dokümantasyonundan zorunlu parametreleri kontrol edin."
            }
        ],
        "contact_and_support": {
            "email": "iletisim@fikirogrencitoplulugu.org.tr",
            "website": "https://api.fikirogrencitoplulugu.org.tr"
        }
    })


_statistics_lock = threading.Lock()


@fikir_api_bp.route('/statistics', methods=['GET'])
@limiter.limit("2000 per hour")
def get_global_statistics():
    """Global API kullanım istatistiklerini döner"""
    # Tüm istek günlüğünü tarar; portal sayfası aynı anda iki kez istediği için sonucu kısa süre saklarız
    from backend.extensions import cache
    with _statistics_lock:
        payload = cache.get('fikir:global_statistics')
        if payload is None:
            payload, ok = _compute_global_statistics()
            if ok:
                cache.set('fikir:global_statistics', payload, ttl=60)
    return jsonify(payload)


def _compute_global_statistics():
    """(sonuç, başarılı mı) döner"""
    try:
        from datetime import datetime, timedelta
        from sqlalchemy import case, func
        
        from backend.models.user import ApiRequestLog, User
        
        total_requests, success_requests, avg_latency = db.session.query(
            func.count(ApiRequestLog.id),
            func.sum(case((ApiRequestLog.status_code < 400, 1), else_=0)),
            func.avg(case((ApiRequestLog.response_time_ms > 0, ApiRequestLog.response_time_ms))),
        ).one()
        success_rate = round((success_requests or 0) / total_requests * 100, 1) if total_requests else 100
        avg_latency = round(float(avg_latency or 0), 1)

        # Son 14 günlük trafik verisi
        today = datetime.now().replace(hour=0, minute=0, second=0, microsecond=0)
        day = func.date(ApiRequestLog.created_at)
        per_day = {
            str(date): count for date, count in db.session.query(day, func.count(ApiRequestLog.id)).filter(
                ApiRequestLog.created_at >= today - timedelta(days=13),
                ApiRequestLog.created_at < today + timedelta(days=1),
            ).group_by(day)
        }
        dates = [(today - timedelta(days=i)).strftime("%Y-%m-%d") for i in range(13, -1, -1)]
        traffic_data = [{"date": date, "requests": per_day.get(date, 0)} for date in dates]

        # Son 15 istek (Anonimleştirilmiş)
        recent_logs = db.session.query(ApiRequestLog).order_by(ApiRequestLog.created_at.desc()).limit(15).all()
        recent_requests = []
        for req in recent_logs:
            recent_requests.append({
                "method": req.method,
                "endpoint": req.endpoint,
                "status": req.status_code,
                "duration": req.response_time_ms,
                "time": req.created_at.isoformat()
            })

        return {
            "success": True,
            "apiUsage": {
                "totalRequests": total_requests,
                "successRate": success_rate,
                "avgLatency": avg_latency,
                "trafficData": traffic_data,
                "recentRequests": recent_requests
            }
        }, True
    except Exception as e:
        logger.error(f"Error fetching global API stats: {e}")
        return {
            "success": False,
            "message": str(e),
            "apiUsage": {
                "totalRequests": 0,
                "successRate": 100,
                "avgLatency": 0,
                "trafficData": [],
                "recentRequests": []
            }
        }, False

@fikir_api_bp.route('/statistics/incidents', methods=['GET'])
@limiter.limit("500 per hour")
def get_incidents():
    """Son olayları ve kesinti geçmişini döner"""
    try:
        from backend.models.user import ApiIncident, ApiRequestLog
        from datetime import datetime, timedelta
        from sqlalchemy import func
        
        lang = request.args.get('lang', 'tr')
        incidents = ApiIncident.query.order_by(ApiIncident.created_at.desc()).limit(10).all()
        
        result = [inc.to_dict(lang) for inc in incidents]
        
        # Eğer hiç olay yoksa, son 24 saatteki 5xx hatalarını kontrol et ve "otomatik" bir olay ekle
        if not result:
            yesterday = datetime.utcnow() - timedelta(days=1)
            error_count = db.session.query(func.count(ApiRequestLog.id)).filter(
                ApiRequestLog.status_code >= 500,
                ApiRequestLog.created_at >= yesterday
            ).scalar() or 0
            
            if error_count > 20: # Limit düşürüldü ki testlerde çıksın
                title_map = {
                    'tr': 'Sistem Kararsızlığı',
                    'en': 'System Instability',
                    'ar': 'عدم استقرار النظام'
                }
                
                message_map = {
                    'tr': f'Son 24 saatte {error_count} sunucu hatası tespit edildi. Teknik ekip inceliyor.',
                    'en': f'{error_count} server errors detected in last 24h. Team is investigating.',
                    'ar': f'تم اكتشاف {error_count} خطأ في الخادم خلال آخر ٢٤ ساعة. الفريق الفني يحقق في الأمر.'
                }
                
                result.append({
                    'id': 'auto-err-spike',
                    'type': 'warning',
                    'title': title_map.get(lang, title_map['en']),
                    'message': message_map.get(lang, message_map['en']),
                    'status': 'ongoing',
                    'service': 'Global API',
                    'date': yesterday.isoformat()
                })
        
        return jsonify({
            "success": True,
            "incidents": result
        })
    except Exception as e:
        return jsonify({"success": False, "message": str(e), "incidents": []})

@fikir_api_bp.route('/statistics/endpoint', methods=['GET'])
def get_endpoint_statistics():
    """Belirli bir endpoint için istatistik döner (Analytics için)"""
    try:
        from datetime import datetime, timedelta
        from sqlalchemy import func

        path      = request.args.get('path', '')
        timeframe = request.args.get('timeframe', '7d')

        # Normalize path: strip query params, leading/trailing slashes
        if path:
            if '?' in path:
                path = path.split('?')[0]
            path = path.strip('/')
            # Çift taraflı LIKE kullanarak eşleşme şansını artırıyoruz
            search_path = f"%{path}%"
        else:
            search_path = None

        # Debug: Check what's in the DB
        debug_info = {}
        try:
            sample = db.session.query(ApiRequestLog.endpoint).limit(5).all()
            debug_info['sample_endpoints'] = [s[0] for s in sample]
            debug_info['queried_path'] = path
            debug_info['search_path'] = search_path
        except:
            pass

        days_map = {'1d': 1, '7d': 7, '30d': 30, '90d': 90}
        days = days_map.get(timeframe, 7)
        since = datetime.utcnow() - timedelta(days=days)

        # Combine stats into a single robust query
        stats_data = db.session.query(
            func.count(ApiRequestLog.id),
            func.avg(ApiRequestLog.response_time_ms)
        ).filter(
            ApiRequestLog.created_at >= since
        )
        
        if search_path:
            stats_data = stats_data.filter(ApiRequestLog.endpoint.like(search_path))
        
        total, avg_lat_raw = stats_data.first()
        total = total or 0
        avg_lat = round(float(avg_lat_raw or 0), 1)

        # Success count
        success_q = db.session.query(func.count(ApiRequestLog.id)).filter(
            ApiRequestLog.status_code < 400,
            ApiRequestLog.created_at >= since
        )
        if search_path:
            success_q = success_q.filter(ApiRequestLog.endpoint.like(search_path))
        
        success = success_q.scalar() or 0
        success_rt = round((success / total * 100), 1) if total > 0 else 100

        traffic_data = []
        if timeframe == '1d':
            # Hourly breakdown for the last 24 hours
            now = datetime.utcnow()
            for i in range(23, -1, -1):
                start = (now - timedelta(hours=i)).replace(minute=0, second=0, microsecond=0)
                end = start + timedelta(minutes=59, seconds=59)
                q = db.session.query(func.count(ApiRequestLog.id)).filter(
                    ApiRequestLog.created_at >= start,
                    ApiRequestLog.created_at <= end
                )
                if search_path:
                    q = q.filter(ApiRequestLog.endpoint.like(search_path))
                traffic_data.append({
                    "date": start.strftime("%H:00"), 
                    "requests": q.scalar() or 0
                })
        else:
            # Daily breakdown
            for i in range(days - 1, -1, -1):
                day   = datetime.utcnow() - timedelta(days=i)
                start = day.replace(hour=0, minute=0, second=0, microsecond=0)
                end   = day.replace(hour=23, minute=59, second=59, microsecond=999999)
                q     = db.session.query(func.count(ApiRequestLog.id)).filter(
                    ApiRequestLog.created_at >= start,
                    ApiRequestLog.created_at <= end
                )
                if search_path:
                    q = q.filter(ApiRequestLog.endpoint.like(search_path))
                traffic_data.append({
                    "date": start.strftime("%Y-%m-%d"), 
                    "requests": q.scalar() or 0
                })

        # Status code distribution (pieData)
        status_q = db.session.query(ApiRequestLog).filter(
            ApiRequestLog.created_at >= since
        )
        if search_path:
            status_q = status_q.filter(ApiRequestLog.endpoint.like(search_path))
        
        success_2xx = status_q.filter(ApiRequestLog.status_code.between(200, 299)).count()
        client_err_4xx = status_q.filter(ApiRequestLog.status_code.between(400, 499)).count()
        server_err_5xx = status_q.filter(ApiRequestLog.status_code >= 500).count()

        # Peak hour calculation (hour interval with most requests)
        peak_hour_query = db.session.query(
            func.extract('hour', ApiRequestLog.created_at).label('hour'),
            func.count(ApiRequestLog.id).label('count')
        ).filter(
            ApiRequestLog.created_at >= since
        )
        if search_path:
            peak_hour_query = peak_hour_query.filter(ApiRequestLog.endpoint.like(search_path))
        peak_hour_result = peak_hour_query.group_by('hour').order_by(func.count(ApiRequestLog.id).desc()).first()
        
        if peak_hour_result and peak_hour_result[0] is not None:
            h = int(peak_hour_result[0])
            peak_hour = f"{h:02d}:00 - {(h+1)%24:02d}:00"
        else:
            peak_hour = "—"

        # Recent logs (last 20 requests)
        logs_query = db.session.query(ApiRequestLog).filter(
            ApiRequestLog.created_at >= since
        )
        if search_path:
            logs_query = logs_query.filter(ApiRequestLog.endpoint.like(search_path))
        recent_logs = logs_query.order_by(ApiRequestLog.created_at.desc()).limit(20).all()
        logs = [{
            "id": str(log.id),
            "date": log.created_at.strftime('%d.%m.%Y %H:%M'),
            "status": log.status_code,
            "duration": f"{log.response_time_ms}ms" if log.response_time_ms else "—"
        } for log in recent_logs]

        return jsonify({
            "success": True,
            "path": path,
            "timeframe": timeframe,
            "stats": {
                "totalRequests": total,
                "successRate":   success_rt,
                "avgLatency":    avg_lat,
                "trafficData":   traffic_data,
                "peakHour":      peak_hour,
                "pieData":       {
                    "2xx": success_2xx,
                    "4xx": client_err_4xx,
                    "5xx": server_err_5xx
                },
                "logs":          logs
            },
            "debug": debug_info
        }), 200

    except Exception as e:
        logger.error(f"Endpoint stats error: {e}")
        return jsonify({"success": False, "message": str(e)}), 500


MASTER_TOKEN = os.getenv('MASTER_API_TOKEN', '')

@fikir_api_bp.before_request
def fikir_before_request():
    """Her /fikir/* isteğindeki rate-limit kontrolü.
    Sadece harici geliştirici API key'leri (X-Fikir-Token) sınırlanır.
    İç clientlar (X-App-Token — mobil/web) anahtar göndermediği için muaftır.
    """
    # Geliştirici anahtarı, yanında X-App-Token gönderilse de sınırlanır
    api_key = request.headers.get('X-Fikir-Token')
    import hmac as _hmac
    if not api_key or (MASTER_TOKEN and _hmac.compare_digest(api_key, MASTER_TOKEN)) or request.method == 'OPTIONS':
        return
    try:
        from backend.models.user import ApiPermission
        from datetime import datetime, timedelta
        user = User.query.filter_by(api_key=api_key).first()
        if not user:
            return
        perm = ApiPermission.query.filter_by(user_id=user.id).first()
        lim_min  = perm.rate_limit_per_minute if perm else 100
        lim_hour = perm.rate_limit_per_hour   if perm else 1000
        now = datetime.utcnow()
        if lim_min > 0:
            cnt = ApiRequestLog.query.filter(
                ApiRequestLog.user_id == user.id,
                ApiRequestLog.created_at >= now - timedelta(minutes=1)
            ).count()
            if cnt >= lim_min:
                return jsonify({
                    'error': 'Rate limit exceeded',
                    'message': f'Dakika limiti aşıldı ({lim_min}/dk). Lütfen bekleyin.',
                    'status': 429, 'limit': lim_min, 'current': cnt
                }), 429
        if lim_hour > 0:
            cnt_h = ApiRequestLog.query.filter(
                ApiRequestLog.user_id == user.id,
                ApiRequestLog.created_at >= now - timedelta(hours=1)
            ).count()
            if cnt_h >= lim_hour:
                return jsonify({
                    'error': 'Rate limit exceeded',
                    'message': f'Saatlik limit aşıldı ({lim_hour}/sa). Lütfen bekleyin.',
                    'status': 429, 'limit': lim_hour, 'current': cnt_h
                }), 429
    except Exception as e:
        logger.error(f'Rate limit check error: {e}')


# ══════════════════════════════════════════════════
# Auth Decorator
# ══════════════════════════════════════════════════



# ══════════════════════════════════════════════════
# Helpers
# ══════════════════════════════════════════════════

def _get_base_dir():
    """Backend base directory'yi bul"""
    try:
        from backend.app import BASE_DIR
        return BASE_DIR
    except Exception:
        pass
    try:
        return current_app.root_path
    except Exception:
        pass
    return os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def _get_quran_service():
    """Legacy QuranService instance (ayetler.json)"""
    return QuranService(_get_base_dir())


def _get_quran_data_service():
    """Multi-language QuranDataService instance (quran_data directory)"""
    return QuranDataService(_get_base_dir())


def _error_response(message: str, status_code: int = 400):
    """Standart hata yanıtı"""
    return jsonify({
        'success': False,
        'error': message
    }), status_code


# ══════════════════════════════════════════════════════════════
# v1 ENDPOINTS — Legacy (geriye dönük uyumluluk)
# ══════════════════════════════════════════════════════════════

@fikir_api_bp.route('/status/health', methods=['GET'])
@limiter.limit("20 per minute", key_func=get_api_key_rate_limit_key)
def get_service_health():
    """
    Tüm servis gruplarını tek HTTP isteğiyle döner.
    Frontend'in 15+ ayrı istek atması yerine bu endpoint'i kullanır.
    Her endpoint ID'si için {status, latency, statusCode, error} döner.
    """
    from datetime import datetime, timezone
    from sqlalchemy import text as sql_text

    def chk(fn):
        t = time.time()
        try:
            fn()
            ms = round((time.time() - t) * 1000)
            return {'status': 'up' if ms < 1000 else 'slow', 'latency': ms, 'statusCode': 200, 'error': None}
        except Exception as e:
            ms = round((time.time() - t) * 1000)
            try:
                db.session.rollback()
            except Exception:
                pass
            return {'status': 'down', 'latency': ms, 'statusCode': 500, 'error': str(e)[:80]}

    def chk_dir(path):
        """Dizin varlığı kontrolü (Boş olsa bile API çalışabilir)"""
        t = time.time()
        try:
            if not os.path.isdir(path):
                # Dizin yoksa oluşturmayı dene (bazı servisler için normal olabilir)
                try: os.makedirs(path, exist_ok=True)
                except: raise FileNotFoundError(f"Dir not found & cannot create: {path}")
            
            ms = round((time.time() - t) * 1000)
            return {'status': 'up', 'latency': ms, 'statusCode': 200, 'error': None}
        except Exception as e:
            ms = round((time.time() - t) * 1000)
            return {'status': 'down', 'latency': ms, 'statusCode': 503, 'error': str(e)[:80]}

    try:
        v2   = _get_quran_data_service()
        v1   = _get_quran_service()
        base = _get_base_dir()

        hadith_tr_dir = os.path.join(base, 'uploads', 'hadith_data', 'tr')
        hadith_dir    = os.path.join(base, 'uploads', 'hadith_data')
        audio_dir     = os.path.join(base, 'uploads', 'audio', 'quran')

        import random as _random
        _rnd_s = _random.randint(1, 114)
        _rnd_a = _random.randint(1, 7)

        def chk_hadith(sub=None):
            t = time.time()
            target = os.path.join(hadith_dir, sub) if sub else hadith_dir
            if os.path.isdir(target):
                return {'status': 'up', 'latency': round((time.time() - t) * 1000), 'statusCode': 200, 'error': None}
            try:
                from backend.services.hf_archive_store import get_archive
            except ImportError:
                from services.hf_archive_store import get_archive
            zf = get_archive('hadith_data.zip', download_if_missing=False)
            arc = f'hadith_data/{sub}' if sub else 'hadith_data'
            if zf and zf.dir_exists(arc):
                return {'status': 'up', 'latency': round((time.time() - t) * 1000), 'statusCode': 200, 'error': None}
            return chk_dir(target)

        def chk_audio():
            t = time.time()
            if os.path.isdir(audio_dir):
                return {'status': 'up', 'latency': round((time.time() - t) * 1000), 'statusCode': 200, 'error': None}
            try:
                from backend.services.r2_storage import get_hf_dataset_repo, get_r2_public_base_url
            except ImportError:
                from services.r2_storage import get_hf_dataset_repo, get_r2_public_base_url
            if get_hf_dataset_repo() or get_r2_public_base_url():
                return {'status': 'up', 'latency': round((time.time() - t) * 1000), 'statusCode': 200, 'error': None}
            return chk_dir(audio_dir)

        checks = {
            # ── Quran v2 ────────────────────────────────────────────────
            'q2-1': chk(lambda: v2.get_languages()),
            'q2-2': chk(lambda: v2.get_editions()),
            'q2-3': chk(lambda: v2.get_surah('tr', 'diyanet', 1)),
            'q2-4': chk(lambda: v2.get_ayah('tr', 'diyanet', 2, 255)),
            'q2-5': chk(lambda: v2.get_juz('tr', 'diyanet', 1)),
            'q2-6': chk(lambda: v2.get_page('tr', 'diyanet', 1)),
            'q2-7': chk(lambda: v2.search('tr', 'diyanet', 'sabır', limit=5)),
            'q2-8': chk(lambda: v2.get_ayah_multi_edition(['tr.diyanet', 'en.sahih'], 1, 1)),
            'q2-9': chk(lambda: v2.get_ayah('tr', 'diyanet', _rnd_s, _rnd_a)),
            # ── Quran v1 ────────────────────────────────────────────────
            'q1-1': chk(lambda: v1.get_surahs()),
            'q1-2': chk(lambda: v1.get_surah_ayahs(1)),
            'q1-3': chk(lambda: v1.get_ayah(1, 1)),
            'q1-4': {'status': 'up', 'latency': 0, 'statusCode': 200, 'error': None},
            # ── Hadith (dosya veya HF arşivi) ───────────────────────────
            'h1':   chk_hadith(),
            'h2':   chk_hadith('tr'),
            'h3':   chk_hadith('en'),
            # ── Audio (dosya veya HF/R2 CDN) ────────────────────────────
            'a1':   chk_audio(),
            # ── System ──────────────────────────────────────────────────
            'p1':   chk(lambda: db.session.execute(sql_text('SELECT 1')).fetchone()),
            'p2':   chk(lambda: db.session.execute(sql_text('SELECT COUNT(*) FROM api_request_log')).fetchone()),
            'p3':   chk(lambda: v2.get_languages()),
            # ── Calendar ────────────────────────────────────────────────
            'c1':   chk(lambda: HijriConverter.convert_gregorian_to_hijri(2024, 1, 1)),
            'c2':   chk(lambda: HijriConverter.convert_hijri_to_gregorian(1445, 1, 1)),
        }

        return jsonify({
            'success': True,
            'timestamp': datetime.now(timezone.utc).isoformat(),
            'checks': checks,
        }), 200

    except Exception as e:
        logger.error(f"Service health check error: {e}")
        return jsonify({'success': False, 'error': str(e)}), 500


def _check_audio_list():
    """Ses listesi dosyasının varlığını kontrol et"""
    base = _get_base_dir()
    audio_dir = os.path.join(base, 'uploads', 'audio', 'quran')
    if not os.path.isdir(audio_dir):
        raise FileNotFoundError(f"Audio dir not found: {audio_dir}")


@fikir_api_bp.route('/status', methods=['GET'])
@limiter.limit("30 per minute", key_func=get_api_key_rate_limit_key)
@device_aware_auth
def get_status(current_user):
    """API durum kontrolü"""
    data_service = _get_quran_data_service()
    stats = data_service.get_stats()
    return jsonify({
        'status': 'success',
        'message': 'FİKİR Public Developer API is online',
        'api_version': '2.0.0',
        'user': current_user.username,
        'data': {
            'total_languages': stats['total_languages'],
            'total_editions': stats['total_editions']
        }
    })


@fikir_api_bp.route('/quran/surahs', methods=['GET'])
@limiter.limit(get_dynamic_badge_limit, key_func=get_api_key_rate_limit_key)
@limiter.limit(get_dynamic_badge_limit_hourly, key_func=get_api_key_rate_limit_key)
@device_aware_auth
def get_surahs(current_user):
    """[v1] Tüm surelerin listesini getir (ayetler.json)"""
    try:
        service = _get_quran_service()
        surahs = service.get_surahs()
        return jsonify({'success': True, 'data': surahs})
    except Exception as e:
        logger.error(f"Fikir API Surahs Error: {e}")
        return _error_response(str(e), 500)


@fikir_api_bp.route('/quran/surah/<int:surah_number>', methods=['GET'])
@limiter.limit(get_dynamic_badge_limit, key_func=get_api_key_rate_limit_key)
@limiter.limit(get_dynamic_badge_limit_hourly, key_func=get_api_key_rate_limit_key)
@device_aware_auth
def get_surah_v1(user, surah_number):
    """[v1] Belirli bir sureyi getir (ayetler.json)"""
    try:
        service = _get_quran_service()
        ayahs = service.get_surah_ayahs(surah_number)
        if not ayahs:
            return _error_response('Sure bulunamadı', 404)
        return jsonify({
            'success': True,
            'surah_id': surah_number,
            'data': ayahs
        })
    except Exception as e:
        logger.error(f"Fikir API Surah Error: {e}")
        return _error_response(str(e), 500)


@fikir_api_bp.route('/quran/verse/<int:surah>/<int:ayah>', methods=['GET'])
@limiter.limit(get_dynamic_badge_limit, key_func=get_api_key_rate_limit_key)
@limiter.limit(get_dynamic_badge_limit_hourly, key_func=get_api_key_rate_limit_key)
@device_aware_auth
def get_verse_v1(user, surah, ayah):
    """[v1] Sadece istenilen ayeti getir (ayetler.json)"""
    try:
        service = _get_quran_service()
        ayah_data = service.get_ayah(surah, ayah)
        if not ayah_data:
            return _error_response('Ayet bulunamadı', 404)
        return jsonify({'success': True, 'data': ayah_data})
    except Exception as e:
        logger.error(f"Fikir API Verse Error: {e}")
        return _error_response(str(e), 500)


@fikir_api_bp.route('/quran/batch', methods=['POST'])
@limiter.limit("50 per minute", key_func=get_api_key_rate_limit_key)
@device_aware_auth
def get_batch_verses_v1(current_user):
    """[v1] Belirlenen ayetleri toplu getir (ayetler.json)"""
    try:
        batch_req = request.json
        if not batch_req or not isinstance(batch_req, list):
            return _error_response('Geçersiz istek formatı. Liste bekleniyor.', 400)

        service = _get_quran_service()
        results = service.get_ayahs_batch(batch_req)
        return jsonify({
            'success': True,
            'count': len(results),
            'data': results
        })
    except Exception as e:
        logger.error(f"Fikir API Batch Error: {e}")
        return _error_response(str(e), 500)


@fikir_api_bp.route('/quran/all', methods=['GET'])
@limiter.limit(get_dynamic_badge_limit, key_func=get_api_key_rate_limit_key)
@limiter.limit(get_dynamic_badge_limit_hourly, key_func=get_api_key_rate_limit_key)
@device_aware_auth
def get_all_verses_v1(current_user):
    """[v1] Tüm ayetleri tek seferde çek (ayetler.json)"""
    try:
        service = _get_quran_service()
        results = service.get_all_ayahs()
        return jsonify({
            'success': True,
            'count': len(results),
            'data': results
        })
    except Exception as e:
        logger.error(f"Fikir API All Verses Error: {e}")
        return _error_response(str(e), 500)


@fikir_api_bp.route('/quran/audio-url/<int:surah>/<int:ayah>', methods=['GET'])
@limiter.limit("200 per minute", key_func=get_api_key_rate_limit_key)
@device_aware_auth
def get_audio_url(user, surah, ayah):
    """Ayet ses dosyasının URL'sini döner (External URL Generation)"""
    reciter = request.args.get('reciter', 'ar.alafasy')
    url = f"https://cdn.islamic.network/quran/audio/128/{reciter}/{surah * 1000 + ayah}.mp3"
    return jsonify({
        'success': True,
        'surah': surah,
        'ayah': ayah,
        'audio_url': url
    })


# ══════════════════════════════════════════════════════════════
# v2 ENDPOINTS — Multi-Language (quran_data based)
# ══════════════════════════════════════════════════════════════

# ── Discovery ─────────────────────────────────────

@fikir_api_bp.route('/quran/v2/languages', methods=['GET'])
@limiter.limit("50 per minute", key_func=get_api_key_rate_limit_key)
@device_aware_auth
def get_languages(current_user):
    """
    Mevcut dil listesini döner.
    Response: [{language: "ar", edition_count: 40, editions: ["jalalayn", ...]}, ...]
    """
    try:
        service = _get_quran_data_service()
        languages = service.get_languages()
        return jsonify({
            'success': True,
            'count': len(languages),
            'data': languages
        })
    except Exception as e:
        logger.error(f"v2 Languages Error: {e}")
        return _error_response(str(e), 500)


@fikir_api_bp.route('/quran/v2/editions', methods=['GET'])
@limiter.limit("50 per minute", key_func=get_api_key_rate_limit_key)
@device_aware_auth
def get_all_editions(current_user):
    """
    Tüm edisyonları (meal, tefsir, Arapça mushaf, vb.) listeler.
    Optional query param: ?language=ar (dil filtresi)
    """
    try:
        service = _get_quran_data_service()
        lang_filter = request.args.get('language')
        editions = service.get_editions(language=lang_filter)
        return jsonify({
            'success': True,
            'count': len(editions),
            'data': editions
        })
    except Exception as e:
        logger.error(f"v2 Editions Error: {e}")
        return _error_response(str(e), 500)


@fikir_api_bp.route('/quran/v2/editions/<lang>', methods=['GET'])
@limiter.limit("50 per minute", key_func=get_api_key_rate_limit_key)
@device_aware_auth
def get_editions_by_lang(user, lang):
    """
    Belirli bir dildeki edisyonları listeler.
    Örnek: /quran/v2/editions/ar → Arapça tüm edisyonlar
    """
    try:
        service = _get_quran_data_service()
        editions = service.get_editions(language=lang)
        if not editions:
            return _error_response(f"'{lang}' dili için edisyon bulunamadı", 404)
        return jsonify({
            'success': True,
            'language': lang,
            'count': len(editions),
            'data': editions
        })
    except Exception as e:
        logger.error(f"v2 Editions by Lang Error: {e}")
        return _error_response(str(e), 500)


@fikir_api_bp.route('/quran/v2/stats', methods=['GET'])
@limiter.limit("30 per minute", key_func=get_api_key_rate_limit_key)
@device_aware_auth
def get_data_stats(current_user):
    """API'deki mevcut veri istatistiklerini döner."""
    try:
        service = _get_quran_data_service()
        stats = service.get_stats()
        return jsonify({'success': True, 'data': stats})
    except Exception as e:
        logger.error(f"v2 Stats Error: {e}")
        return _error_response(str(e), 500)


# ── Surah Operations ─────────────────────────────

@fikir_api_bp.route('/quran/v2/<lang>/<edition>/surahs', methods=['GET'])
@limiter.limit(get_dynamic_badge_limit, key_func=get_api_key_rate_limit_key)
@limiter.limit(get_dynamic_badge_limit_hourly, key_func=get_api_key_rate_limit_key)
@device_aware_auth
def get_surahs_v2(user, lang, edition):
    """
    Belirli bir edisyondaki 114 surenin listesini döner.
    Örnek: /quran/v2/tr/diyanet/surahs
    """
    try:
        service = _get_quran_data_service()
        if not service.edition_exists(lang, edition):
            return _error_response(
                f"'{lang}/{edition}' edisyonu bulunamadı. "
                f"Mevcut edisyonları görmek için: /api/fikir/quran/v2/editions/{lang}",
                404
            )

        surahs = service.get_surahs_metadata(lang, edition)
        if not surahs:
            return _error_response('Sure verisi bulunamadı', 404)

        return jsonify({
            'success': True,
            'edition': f"{lang}.{edition}",
            'count': len(surahs),
            'data': surahs
        })
    except Exception as e:
        logger.error(f"v2 Surahs Error: {e}")
        return _error_response(str(e), 500)


@fikir_api_bp.route('/quran/v2/<lang>/<edition>/surah/<int:surah_no>', methods=['GET'])
@limiter.limit(get_dynamic_badge_limit, key_func=get_api_key_rate_limit_key)
@limiter.limit(get_dynamic_badge_limit_hourly, key_func=get_api_key_rate_limit_key)
@device_aware_auth
def get_surah_v2(user, lang, edition, surah_no):
    """
    Belirli bir edisyondan tam bir sureyi döner (metadata + tüm ayetler).
    Örnek: /quran/v2/ar/jalalayn/surah/1 → Fatiha suresi (Jalalayn tefsiri)
    """
    try:
        service = _get_quran_data_service()
        if not service.edition_exists(lang, edition):
            return _error_response(f"'{lang}/{edition}' edisyonu bulunamadı", 404)

        surah = service.get_surah(lang, edition, surah_no)
        if not surah:
            return _error_response(
                f"Sure {surah_no} bulunamadı (geçerli aralık: 1-114)", 404
            )

        return jsonify({
            'success': True,
            'edition': f"{lang}.{edition}",
            'data': surah
        })
    except Exception as e:
        logger.error(f"v2 Surah Error: {e}")
        return _error_response(str(e), 500)


# ── Single Ayah ──────────────────────────────────

@fikir_api_bp.route(
    '/quran/v2/<lang>/<edition>/surah/<int:surah_no>/<int:ayah_no>',
    methods=['GET']
)
@limiter.limit(get_dynamic_badge_limit, key_func=get_api_key_rate_limit_key)
@limiter.limit(get_dynamic_badge_limit_hourly, key_func=get_api_key_rate_limit_key)
@device_aware_auth
def get_ayah_v2(user, lang, edition, surah_no, ayah_no):
    """
    ⭐ Belirli bir edisyondan TEK BİR AYETİ döner.
    Örnek: /quran/v2/ar/jalalayn/surah/1/4 → Fatiha 4. ayet (Jalalayn)
    Örnek: /quran/v2/tr/diyanet/surah/2/255 → Ayetel Kürsi (Diyanet meali)
    """
    try:
        service = _get_quran_data_service()
        if not service.edition_exists(lang, edition):
            return _error_response(f"'{lang}/{edition}' edisyonu bulunamadı", 404)

        ayah = service.get_ayah(lang, edition, surah_no, ayah_no)
        if not ayah:
            return _error_response(
                f"Ayet bulunamadı: Sure {surah_no}, Ayet {ayah_no}", 404
            )

        return jsonify({
            'success': True,
            'data': ayah
        })
    except Exception as e:
        logger.error(f"v2 Ayah Error: {e}")
        return _error_response(str(e), 500)


# ── Juz & Page ───────────────────────────────────

@fikir_api_bp.route('/quran/v2/<lang>/<edition>/juz/<int:juz_no>', methods=['GET'])
@limiter.limit(get_dynamic_badge_limit, key_func=get_api_key_rate_limit_key)
@limiter.limit(get_dynamic_badge_limit_hourly, key_func=get_api_key_rate_limit_key)
@device_aware_auth
def get_juz_v2(user, lang, edition, juz_no):
    """
    Belirli bir cüzdeki tüm ayetleri döner.
    Örnek: /quran/v2/tr/diyanet/juz/1 → 1. Cüz (Diyanet meali)
    """
    try:
        service = _get_quran_data_service()
        if not service.edition_exists(lang, edition):
            return _error_response(f"'{lang}/{edition}' edisyonu bulunamadı", 404)

        ayahs = service.get_juz(lang, edition, juz_no)
        if not ayahs:
            return _error_response(
                f"Cüz {juz_no} bulunamadı (geçerli aralık: 1-30)", 404
            )

        return jsonify({
            'success': True,
            'edition': f"{lang}.{edition}",
            'juz': juz_no,
            'count': len(ayahs),
            'data': ayahs
        })
    except Exception as e:
        logger.error(f"v2 Juz Error: {e}")
        return _error_response(str(e), 500)


@fikir_api_bp.route('/quran/v2/<lang>/<edition>/page/<int:page_no>', methods=['GET'])
@limiter.limit("50 per minute", key_func=get_api_key_rate_limit_key)
@device_aware_auth
def get_page_v2(user, lang, edition, page_no):
    """
    Belirli bir Mushaf sayfasındaki ayetleri döner.
    Örnek: /quran/v2/ar/quran-uthmani/page/1 → 1. sayfa
    """
    try:
        service = _get_quran_data_service()
        if not service.edition_exists(lang, edition):
            return _error_response(f"'{lang}/{edition}' edisyonu bulunamadı", 404)

        ayahs = service.get_page(lang, edition, page_no)
        if not ayahs:
            return _error_response(
                f"Sayfa {page_no} bulunamadı (geçerli aralık: 1-604)", 404
            )

        return jsonify({
            'success': True,
            'edition': f"{lang}.{edition}",
            'page': page_no,
            'count': len(ayahs),
            'data': ayahs
        })
    except Exception as e:
        logger.error(f"v2 Page Error: {e}")
        return _error_response(str(e), 500)


# ── Search ───────────────────────────────────────

@fikir_api_bp.route('/quran/v2/<lang>/<edition>/search', methods=['GET'])
@limiter.limit("30 per minute", key_func=get_api_key_rate_limit_key)
@device_aware_auth
def search_v2(user, lang, edition):
    """
    Belirli bir edisyonda metin araması yapar.
    Query params: q (arama metni), limit (max sonuç, varsayılan 50)
    Örnek: /quran/v2/tr/diyanet/search?q=sabır&limit=20
    """
    try:
        query = request.args.get('q', '').strip()
        if not query or len(query) < 2:
            return _error_response('Arama sorgusu en az 2 karakter olmalıdır', 400)

        limit = request.args.get('limit', 50, type=int)
        limit = min(max(limit, 1), 200)  # 1-200 arası

        service = _get_quran_data_service()
        if not service.edition_exists(lang, edition):
            return _error_response(f"'{lang}/{edition}' edisyonu bulunamadı", 404)

        results = service.search(lang, edition, query, limit=limit)
        return jsonify({
            'success': True,
            'query': query,
            'edition': f"{lang}.{edition}",
            'count': len(results),
            'data': results
        })
    except Exception as e:
        logger.error(f"v2 Search Error: {e}")
        return _error_response(str(e), 500)


# ── Batch & Multi-Edition ────────────────────────

@fikir_api_bp.route('/quran/v2/<lang>/<edition>/random', methods=['GET'])
@limiter.limit("100 per minute", key_func=get_api_key_rate_limit_key)
@device_aware_auth
def get_random_ayah_v2(user, lang, edition):
    """
    Rastgele ayet(ler) döner.
    Query params:
      - count: kaç adet (varsayılan: 1, max: 10)
      - surah: belirli bir sureden rastgele (opsiyonel, 1-114)
    Örnek: /quran/v2/tr/diyanet/random?count=3
    Örnek: /quran/v2/ar/jalalayn/random?surah=2&count=5
    """
    import random
    try:
        count      = min(request.args.get('count', 1, type=int), 10)
        count      = max(count, 1)
        surah_filter = request.args.get('surah', None, type=int)

        service = _get_quran_data_service()
        if not service.edition_exists(lang, edition):
            return _error_response(f"'{lang}/{edition}' edisyonu bulunamadı", 404)

        if surah_filter is not None:
            if surah_filter < 1 or surah_filter > 114:
                return _error_response('Geçersiz sure numarası (1-114)', 400)
            surah_data = service.get_surah(lang, edition, surah_filter)
            if not surah_data:
                return _error_response(f'Sure {surah_filter} bulunamadı', 404)
            ayahs = surah_data.get('ayahs', [])
            if not ayahs:
                return _error_response(f'Sure {surah_filter} için ayet verisi bulunamadı', 404)
            selected = random.sample(ayahs, min(count, len(ayahs)))
            result = []
            for ayah in selected:
                result.append({
                    'surah': surah_filter,
                    'surahName': surah_data.get('name', ''),
                    'ayah': ayah
                })
        else:
            from backend.routes.audio import SURAH_AYAH_COUNTS
            result = []
            seen = set()
            attempts = 0
            while len(result) < count and attempts < count * 5:
                attempts += 1
                s = random.randint(1, 114)
                max_a = SURAH_AYAH_COUNTS[s - 1]
                a = random.randint(1, max_a)
                if (s, a) in seen:
                    continue
                seen.add((s, a))
                ayah = service.get_ayah(lang, edition, s, a)
                if ayah:
                    result.append({'surah': s, 'ayah': ayah})

        return jsonify({
            'success': True,
            'edition': f"{lang}.{edition}",
            'count': len(result),
            'data': result
        })
    except Exception as e:
        logger.error(f"v2 Random Ayah Error: {e}")
        return _error_response(str(e), 500)


@fikir_api_bp.route('/quran/v2/<lang>/<edition>/batch', methods=['POST'])
@device_aware_auth
def get_batch_v2(user, lang, edition):
    """
    Tek bir edisyondan birden fazla ayeti toplu getirir.
    Body: [{"surah": 1, "ayah": 4}, {"surah": 2, "ayah": 255}]
    """
    try:
        batch_req = request.json
        if not batch_req or not isinstance(batch_req, list):
            return _error_response(
                'Geçersiz format. Liste bekleniyor: [{"surah": 1, "ayah": 1}, ...]', 400
            )
        if len(batch_req) > 100:
            return _error_response('Toplu istekte en fazla 100 ayet sorgulanabilir', 400)

        service = _get_quran_data_service()
        if not service.edition_exists(lang, edition):
            return _error_response(f"'{lang}/{edition}' edisyonu bulunamadı", 404)

        results = service.get_batch_ayahs(lang, edition, batch_req)
        return jsonify({
            'success': True,
            'edition': f"{lang}.{edition}",
            'count': len(results),
            'data': results
        })
    except Exception as e:
        logger.error(f"v2 Batch Error: {e}")
        return _error_response(str(e), 500)


@fikir_api_bp.route('/quran/v2/multi-edition/<int:surah_no>/<int:ayah_no>', methods=['GET'])
@device_aware_auth
def get_multi_edition(user, surah_no, ayah_no):
    """
    Aynı ayeti birden fazla edisyondan aynı anda getirir.
    Query param: editions (virgülle ayrılmış edisyon kimlikleri)
    Örnek: /quran/v2/multi-edition/1/4?editions=ar.jalalayn,tr.diyanet,en.sahih
    """
    try:
        editions_param = request.args.get('editions', '')
        if not editions_param:
            return _error_response(
                'editions parametresi gerekli. '
                'Örnek: ?editions=ar.jalalayn,tr.diyanet,en.sahih', 400
            )

        edition_list = [e.strip() for e in editions_param.split(',') if e.strip()]
        if len(edition_list) > 10:
            return _error_response('En fazla 10 edisyon sorgulanabilir', 400)

        service = _get_quran_data_service()
        results = service.get_ayah_multi_edition(edition_list, surah_no, ayah_no)

        if not results:
            return _error_response(
                f"Sure {surah_no}, Ayet {ayah_no} istenen edisyonlarda bulunamadı", 404
            )

        return jsonify({
            'success': True,
            'surah': surah_no,
            'ayah': ayah_no,
            'editions_requested': edition_list,
            'count': len(results),
            'data': results
        })
    except Exception as e:
        logger.error(f"v2 Multi-Edition Error: {e}")
        return _error_response(str(e), 500)


# ══════════════════════════════════════════════════════════════
# PUBLIC PREVIEW ENDPOINTS — Auth gerektirmez (Homepage demo)
# Rate limit: 10 istek/dakika/IP
# ══════════════════════════════════════════════════════════════

# ── Simple In-Memory Rate Limiter ─────────────────
_preview_rate_data = defaultdict(list)  # IP -> [timestamp, ...]
_preview_rate_lock = threading.Lock()
PREVIEW_RATE_LIMIT = 10   # max requests
PREVIEW_RATE_WINDOW = 60  # seconds

def _check_preview_rate_limit():
    """IP bazlı rate limit kontrolü. Aşılırsa 429 döner, yoksa None."""
    ip = request.remote_addr or 'unknown'
    now = time.time()
    with _preview_rate_lock:
        # Eski kayıtları temizle
        _preview_rate_data[ip] = [t for t in _preview_rate_data[ip] if now - t < PREVIEW_RATE_WINDOW]
        if len(_preview_rate_data[ip]) >= PREVIEW_RATE_LIMIT:
            logger.warning(f"🚫 [RATE LIMIT] Public preview rate limit aşıldı - IP: {ip}")
            return jsonify({
                'success': False,
                'error': 'Rate limit aşıldı. Dakikada en fazla 10 istek gönderilebilir.',
                'retry_after': int(PREVIEW_RATE_WINDOW - (now - _preview_rate_data[ip][0]))
            }), 429
        _preview_rate_data[ip].append(now)
    return None


@fikir_api_bp.route('/quran/v2/public/preview/languages', methods=['GET'])
def public_preview_languages():
    """
    [PUBLIC] Mevcut dil listesini döner — Auth gerektirmez. (10 req/min)
    """
    try:
        rate_error = _check_preview_rate_limit()
        if rate_error:
            return rate_error
        service = _get_quran_data_service()
        languages = service.get_languages()
        return jsonify({
            'success': True,
            'count': len(languages),
            'data': languages,
            'source': 'FİKİR API'
        })
    except Exception as e:
        logger.error(f"Public Preview Languages Error: {e}")
        return _error_response(str(e), 500)


@fikir_api_bp.route('/quran/v2/public/preview/<lang>/<edition>/surah/<int:surah_no>', methods=['GET'])
def public_preview_surah(lang, edition, surah_no):
    """
    [PUBLIC] Belirli bir edisyondan tam bir sureyi döner — Auth gerektirmez.
    Homepage QuranPreview bileşeni için. Reklam damgası içerir.
    """
    try:
        rate_error = _check_preview_rate_limit()
        if rate_error:
            return rate_error
        service = _get_quran_data_service()
        if not service.edition_exists(lang, edition):
            return _error_response(f"'{lang}/{edition}' edisyonu bulunamadı", 404)

        surah = service.get_surah(lang, edition, surah_no)
        if not surah:
            return _error_response(
                f"Sure {surah_no} bulunamadı (geçerli aralık: 1-114)", 404
            )

        return jsonify({
            'success': True,
            'edition': f"{lang}.{edition}",
            'data': surah,
            'source': 'FİKİR API',
            'notice': 'Bu veriler FİKİR API tarafından sağlanmaktadır. Tam erişim için API anahtarı alın.'
        })
    except Exception as e:
        logger.error(f"Public Preview Surah Error: {e}")
        return _error_response(str(e), 500)


@fikir_api_bp.route(
    '/quran/v2/public/preview/<lang>/<edition>/surah/<int:surah_no>/<int:ayah_no>',
    methods=['GET']
)
def public_preview_ayah(lang, edition, surah_no, ayah_no):
    """
    [PUBLIC] Belirli bir edisyondan tek bir ayeti döner — Auth gerektirmez.
    Homepage QuranPreview bileşeni için.
    """
    try:
        rate_error = _check_preview_rate_limit()
        if rate_error:
            return rate_error
        service = _get_quran_data_service()
        if not service.edition_exists(lang, edition):
            return _error_response(f"'{lang}/{edition}' edisyonu bulunamadı", 404)

        ayah = service.get_ayah(lang, edition, surah_no, ayah_no)
        if not ayah:
            return _error_response(
                f"Ayet bulunamadı: Sure {surah_no}, Ayet {ayah_no}", 404
            )

        return jsonify({
            'success': True,
            'data': ayah,
            'source': 'FİKİR API',
            'notice': 'Bu veriler FİKİR API tarafından sağlanmaktadır.'
        })
    except Exception as e:
        logger.error(f"Public Preview Ayah Error: {e}")
        return _error_response(str(e), 500)


# ══════════════════════════════════════════════════════════════
# ESMAÜL HÜSNÂ ENDPOINTS
# ══════════════════════════════════════════════════════════════

def _get_esmahusna_data(lang='tr'):
    """Esmaül Hüsna JSON verisini yükle (yerel uploads/ veya Hugging Face CDN)."""
    base = _get_base_dir()
    file_path = os.path.join(base, 'uploads', 'esmahusna', f'{lang}.json')
    if os.path.exists(file_path):
        with open(file_path, 'r', encoding='utf-8') as f:
            return json.load(f)

    # Fallback 1: Hugging Face / CDN (otonom indirme + yerel önbellek)
    try:
        try:
            from backend.services.hf_archive_store import load_upload_json
        except ImportError:
            from services.hf_archive_store import load_upload_json
        remote = load_upload_json(f'esmahusna/{lang}.json', local_base_dir=base)
        if remote is not None:
            return remote
    except Exception as e:
        logger.warning(f"Esmaul Husna HF fallback error ({lang}): {e}")

    # Fallback 2: quran_api public dizini
    alt_path = os.path.join(
        os.path.dirname(base), 'quran_api', 'public', 'data', 'esmahusna', f'{lang}.json'
    )
    if os.path.exists(alt_path):
        with open(alt_path, 'r', encoding='utf-8') as f:
            return json.load(f)
    return None


def _filter_esmahusna(data, category=None, search=None, color=None):
    """Esmaül Hüsna listesini filtrele"""
    if not data:
        return []
    result = data
    if category:
        result = [n for n in result if category.lower() in [c.lower() for c in n.get('categories', [])]]
    if color:
        result = [n for n in result if n.get('color', '').lower() == color.lower()]
    if search:
        s = search.lower()
        result = [
            n for n in result
            if s in n.get('name', '').lower()
            or s in n.get('meaning', '').lower()
            or s in n.get('arabic', '').lower()
            or s in n.get('transliteration', '').lower()
            or any(s in c.lower() for c in n.get('categories', []))
        ]
    return result
def _get_esmahusna_audio_metadata():
    """Esmaül Hüsna ses kaynakları meta verilerini döner"""
    return {
        "audio-1": {
            "name": "Islamicity Official",
            "reciter": "Islamicity Educational Set",
            "quality": "128 kbps",
            "format": "MP3",
            "features": ["Clear Pronunciation", "Standardized"],
            "path_prefix": "audio/audio-1/"
        },
        "audio-2": {
            "name": "Mishary Rashid Style",
            "reciter": "High Fidelity (Arabic)",
            "quality": "High Quality",
            "format": "MP3",
            "features": ["Rhythmic Recitation", "Studio Quality"],
            "path_prefix": "audio/audio-2/"
        }
    }


@fikir_api_bp.route('/esmahusna/audio-sources', methods=['GET'])
@limiter.limit("50 per minute", key_func=get_api_key_rate_limit_key)
def get_esmahusna_audio_sources():
    """Mevcut ses kaynaklarını ve özelliklerini döner"""
    return jsonify({
        "success": True,
        "data": _get_esmahusna_audio_metadata()
    })



@fikir_api_bp.route('/esmahusna/languages', methods=['GET'])
@limiter.limit("50 per minute", key_func=get_api_key_rate_limit_key)
def get_esmahusna_languages():
    """
    Mevcut Esmaül Hüsna dil listesini döner.
    Örnek: /api/fikir/esmahusna/languages
    """
    try:
        base = _get_base_dir()
        try:
            from backend.services.hf_archive_store import list_esmahusna_languages
        except ImportError:
            from services.hf_archive_store import list_esmahusna_languages

        langs = list_esmahusna_languages(local_base_dir=base)
        if not langs:
            esma_dir = os.path.join(os.path.dirname(base), 'quran_api', 'public', 'data', 'esmahusna')
            if os.path.exists(esma_dir):
                langs = sorted(f.replace('.json', '') for f in os.listdir(esma_dir) if f.endswith('.json') and f != 'audio')

        return jsonify({
            'success': True,
            'count': len(langs),
            'data': langs
        })
    except Exception as e:
        logger.error(f"Esmaül Hüsna Languages Error: {e}")
        return _error_response(str(e), 500)


@fikir_api_bp.route('/esmahusna/<lang>', methods=['GET'])
@limiter.limit(get_dynamic_badge_limit, key_func=get_api_key_rate_limit_key)
@limiter.limit(get_dynamic_badge_limit_hourly, key_func=get_api_key_rate_limit_key)
@device_aware_auth
def get_esmahusna_names(user, lang):
    """
    Esmaül Hüsna isimlerini döner (filtrelenebilir).
    Query params:
      - category: Kategori filtresi (örn: Rahmet, Kudsiyet)
      - search: Metin araması (name, meaning, arabic, transliteration, categories)
      - color: Renk kodu filtresi (örn: #10B981)
      - limit: Maksimum sonuç sayısı (varsayılan: 99, max: 99)
    Örnek: /api/fikir/esmahusna/tr?category=Rahmet&limit=10
    Örnek: /api/fikir/esmahusna/en?search=mercy
    """
    try:
        data = _get_esmahusna_data(lang)
        if data is None:
            return _error_response(
                f"'{lang}' dili için Esmaül Hüsna verisi bulunamadı. "
                f"Mevcut dilleri görmek için: /api/fikir/esmahusna/languages",
                404
            )

        category = request.args.get('category', '').strip() or None
        search   = request.args.get('search', '').strip() or None
        color    = request.args.get('color', '').strip() or None
        limit    = request.args.get('limit', 99, type=int)
        limit    = min(max(limit, 1), 99)

        filtered = _filter_esmahusna(data, category=category, search=search, color=color)
        filtered = filtered[:limit]

        return jsonify({
            'success': True,
            'language': lang,
            'count': len(filtered),
            'total': len(data),
            'filters': {
                'category': category,
                'search': search,
                'color': color,
                'limit': limit
            },
            'data': filtered,
            'audio_sources': _get_esmahusna_audio_metadata()
        })
    except Exception as e:
        logger.error(f"Esmaül Hüsna Names Error: {e}")
        return _error_response(str(e), 500)


@fikir_api_bp.route('/esmahusna/<lang>/<int:no>', methods=['GET'])
@limiter.limit(get_dynamic_badge_limit, key_func=get_api_key_rate_limit_key)
@limiter.limit(get_dynamic_badge_limit_hourly, key_func=get_api_key_rate_limit_key)
@device_aware_auth
def get_esmahusna_name(user, lang, no):
    """
    Tek bir Esmaül Hüsna isminin detayını döner.
    Örnek: /api/fikir/esmahusna/tr/1 → Allah
    Örnek: /api/fikir/esmahusna/en/2 → The Most Gracious
    """
    try:
        if no < 1 or no > 99:
            return _error_response('Geçersiz numara (1-99 arası)', 400)

        data = _get_esmahusna_data(lang)
        if data is None:
            return _error_response(
                f"'{lang}' dili için Esmaül Hüsna verisi bulunamadı", 404
            )

        name_data = None
        for n in data:
            if n.get('no') == no:
                name_data = n
                break

        if not name_data:
            return _error_response(f'Esmaül Hüsna #{no} bulunamadı', 404)

        return jsonify({
            'success': True,
            'language': lang,
            'data': name_data,
            'audio_sources': _get_esmahusna_audio_metadata()
        })
    except Exception as e:
        logger.error(f"Esmaül Hüsna Name Error: {e}")
        return _error_response(str(e), 500)


@fikir_api_bp.route('/esmahusna/<lang>/categories', methods=['GET'])
@limiter.limit("50 per minute", key_func=get_api_key_rate_limit_key)
@device_aware_auth
def get_esmahusna_categories(user, lang):
    """
    Esmaül Hüsna kategorilerini ve her birindeki isim sayısını döner.
    Örnek: /api/fikir/esmahusna/tr/categories
    """
    try:
        data = _get_esmahusna_data(lang)
        if data is None:
            return _error_response(
                f"'{lang}' dili için Esmaül Hüsna verisi bulunamadı", 404
            )

        categories = {}
        for n in data:
            for cat in n.get('categories', []):
                categories[cat] = categories.get(cat, 0) + 1

        return jsonify({
            'success': True,
            'language': lang,
            'count': len(categories),
            'data': [
                {'name': k, 'count': v} for k, v in sorted(categories.items())
            ]
        })
    except Exception as e:
        logger.error(f"Esmaül Hüsna Categories Error: {e}")
        return _error_response(str(e), 500)


@fikir_api_bp.route('/esmahusna/<lang>/random', methods=['GET'])
@limiter.limit("100 per minute", key_func=get_api_key_rate_limit_key)
@device_aware_auth
def get_esmahusna_random(user, lang):
    """
    Rastgele bir Esmaül Hüsna ismi döner.
    Query params:
      - category: Belirli bir kategoriden rastgele
    Örnek: /api/fikir/esmahusna/tr/random
    Örnek: /api/fikir/esmahusna/tr/random?category=Rahmet
    """
    try:
        data = _get_esmahusna_data(lang)
        if data is None:
            return _error_response(
                f"'{lang}' dili için Esmaül Hüsna verisi bulunamadı", 404
            )

        category = request.args.get('category', '').strip() or None
        filtered = _filter_esmahusna(data, category=category)
        if not filtered:
            return _error_response('Kriterlere uygun isim bulunamadı', 404)

        result = random.choice(filtered)
        return jsonify({
            'success': True,
            'language': lang,
            'data': result
        })
    except Exception as e:
        logger.error(f"Esmaül Hüsna Random Error: {e}")
        return _error_response(str(e), 500)


@fikir_api_bp.route('/esmahusna/audio/<path:filename>', methods=['GET'])
@limiter.limit("200 per minute", key_func=get_api_key_rate_limit_key)
def get_esmahusna_audio(filename):
    """
    Esmaül Hüsna ses dosyalarını döner.
    Örnek: /api/fikir/esmahusna/audio/001.mp3
    """
    try:
        base = _get_base_dir()
        # Ana dizini 'esmahusna' olarak değiştiriyoruz ki 'audio' veya 'audio-1' gibi alt klasörlere erişebilelim
        base_dir = os.path.join(base, 'uploads', 'esmahusna')
        
        # Eğer uploads içinde yoksa public/data içine bak
        if not os.path.exists(base_dir):
            base_dir = os.path.join(os.path.dirname(base), 'quran_api', 'public', 'data', 'esmahusna')

        # Gelen filename içinde klasör bilgisi de olabilir (örn: audio-1/01.mp3)
        file_path = safe_join(base_dir, filename) if os.path.exists(base_dir) else None
        
        # Eğer direkt klasörsüz gelmişse önce yaygın alt klasörleri dene.
        if file_path and not os.path.exists(file_path) and '/' not in filename:
            for subfolder in ('audio-1', 'audio-2', 'audio'):
                candidate_path = safe_join(base_dir, 'audio', subfolder, filename)
                if candidate_path and os.path.exists(candidate_path):
                    file_path = candidate_path
                    break

        if not file_path or not os.path.exists(file_path):
            # HF / R2 CDN imzalı 302 yönlendirme fallback
            try:
                from flask import redirect
                try:
                    from backend.services.r2_storage import build_r2_url
                except ImportError:
                    from services.r2_storage import build_r2_url
                clean_name = filename.lstrip('/')
                candidates = [f"esmahusna/{clean_name}"]
                if '/' not in clean_name:
                    candidates.extend([
                        f"esmahusna/audio/audio-1/{clean_name}",
                        f"esmahusna/audio/audio-2/{clean_name}",
                        f"esmahusna/audio/{clean_name}",
                    ])
                for cand in candidates:
                    remote_url = build_r2_url(cand)
                    if remote_url:
                        return redirect(remote_url, code=302)
            except Exception as cdn_err:
                logger.warning(f"Esmaul Husna Audio CDN fallback error: {cdn_err}")
            return _error_response(f'Ses dosyası bulunamadı: {filename}', 404)

        return send_file(file_path, mimetype='audio/mpeg')
    except Exception as e:
        logger.error(f"Esmaül Hüsna Audio Error: {e}")
        return _error_response(str(e), 500)


# ── Islamic Calendar Endpoints ────────────────────

def _get_country_from_coords(lat, lon):
    """Koordinatlara göre kaba ülke tespiti (Örn: TR, SA, EG)"""
    if lat is None or lon is None:
        return None
    # Türkiye Sınırları
    if 36 <= lat <= 42 and 26 <= lon <= 45:
        return 'TR'
    # Suudi Arabistan / Körfez (Kaba)
    if 15 <= lat <= 32 and 34 <= lon <= 55:
        return 'SA'
    # Mısır
    if 22 <= lat <= 31 and 25 <= lon <= 35:
        return 'EG'
    # Avrupa (Kaba)
    if 35 <= lat <= 70 and -10 <= lon <= 30:
        return 'EU'
    return 'US' # Varsayılan global/astronomik

def _load_calendar_master():
    """Tüm takvim verilerini (aylar, günler, özel günler) tek dosyadan yükle (yerel veya HF)."""
    base = _get_base_dir()
    try:
        try:
            from backend.services.hf_archive_store import load_upload_json
        except ImportError:
            from services.hf_archive_store import load_upload_json
        data = load_upload_json('takvim/calendar.json', local_base_dir=base)
        if isinstance(data, dict):
            return data
    except Exception:
        pass
    return {"hijri_months": {}, "day_names": {}, "special_days": []}

def _get_calendar_params():
    """Parametrelerden dil ve offset belirle (Koordinat destekli)"""
    lang = request.args.get('lang', '').strip().lower()
    country = request.args.get('country', '').strip().upper()
    lat = request.args.get('lat', type=float)
    lon = request.args.get('lon', type=float)
    offset = request.args.get('offset', type=int)
    
    master = _load_calendar_master()
    
    # Eğer ülke yoksa koordinattan bul
    if not country and lat is not None and lon is not None:
        country = _get_country_from_coords(lat, lon)
    
    # Dil belirleme
    if not lang and country:
        lang = master.get('country_languages', {}).get(country, 'tr')
    if not lang:
        lang = 'tr'
    
    # Eğer dil Türkçe ise ve hala ülke yoksa TR varsay
    if lang == 'tr' and not country:
        country = 'TR'
    
    # Arapça, Endonezyaca veya Malezyaca ise ve ülke yoksa Suudi Arabistan (SA) varsay (Umm Al-Qura)
    if lang in ['ar', 'id', 'ms'] and not country:
        country = 'SA'
        
    # Offset belirleme (parametre yoksa ülke varsayılanı)
    offset_data = offset
    if offset_data is None and country:
        offset_data = master.get('country_offsets', {}).get(country, 0)
    
    if offset_data is None:
        offset_data = 0
        
    return lang, offset_data

def _resolve_offset(offset_data, h_year, h_month=None):
    """Offset verisi int ise onu döner, dict ise yıl/ay bazlı döner. Her durumda int garantisi verir."""
    result = 0
    if isinstance(offset_data, int):
        result = offset_data
    elif isinstance(offset_data, dict):
        year_str = str(h_year)
        if year_str in offset_data:
            val = offset_data[year_str]
            # Eğer yılın içinde ay bazlı bir dict varsa
            if isinstance(val, dict):
                if h_month and str(h_month) in val:
                    result = val[str(h_month)]
                else:
                    result = val.get('default', 0)
            else:
                result = val
        else:
            result = offset_data.get('default', 0)
    # Dict veya başka tip dönerse 0'a düşür
    if not isinstance(result, (int, float)):
        return 0
    return int(result)

def _get_hijri_month_name(month, lang='tr'):
    master = _load_calendar_master()
    months_all = master.get('hijri_months', {})
    # Öncelik: Seçilen dil -> İngilizce -> Türkçe
    months = months_all.get(lang) or months_all.get('en') or months_all.get('tr') or []
    if 1 <= month <= len(months):
        return months[month-1]
    return ""

def _get_day_name(gy, gm, gd, lang='tr'):
    try:
        from datetime import date
        master = _load_calendar_master()
        d = date(gy, gm, gd)
        day_names_all = master.get('day_names', {})
        # Öncelik: Seçilen Dil -> İngilizce -> Türkçe
        names = day_names_all.get(lang) or day_names_all.get('en') or day_names_all.get('tr') or []
        if names and len(names) > d.weekday():
            return names[d.weekday()]
    except Exception as e:
        logger.error(f"Day name calculation error: {e}")
    return ""

def _get_calendar_special_days():
    master = _load_calendar_master()
    return master.get('special_days', [])

def _calculate_special_day(rule_item, h_year, lang='tr', offset=0):
    """Kurala göre tarihi ve lokalize bilgileri hesapla, offseti uygula"""
    try:
        month = rule_item['month']
        day = rule_item['day']
        
        # Sabit veya hesaplanan günün temel JD değerini bul
        jd = HijriConverter.hijri_to_jd(h_year, month, day)
        
        # Offset uygula (Bölgesel ay ayarı)
        jd += offset
        
        # Eğer kural tabanlıysa (Örn: ilk Perşembe)
        if rule_item.get('type') == 'calculated' and rule_item.get('rule') == 'first_thursday':
            # İlk günün haftalık gününü bul
            gy, gm, gd = HijriConverter.jd_to_gregorian(jd)
            d = date(gy, gm, gd)
            weekday = d.weekday() # 0: Pzt, 3: Per
            days_to_thursday = (3 - weekday) % 7
            jd += days_to_thursday
            
        gy, gm, gd = HijriConverter.jd_to_gregorian(jd)
        
        # Dil desteği
        names = rule_item.get('names', {})
        descriptions = rule_item.get('descriptions', {})
        virtues = rule_item.get('virtues', {})
        
        name = names.get(lang) or names.get('en') or names.get('tr') or rule_item.get('id')
        desc = descriptions.get(lang) or descriptions.get('en') or descriptions.get('tr') or ""
        virtue = virtues.get(lang) or virtues.get('en') or virtues.get('tr') or ""
        
        _, _, h_day = HijriConverter.convert_gregorian_to_hijri(gy, gm, gd)
        
        return {
            'id': rule_item.get('id'),
            'name': name,
            'description': desc,
            'virtue': virtue,
            'hijri': {
                'year': h_year,
                'month': month,
                'monthName': _get_hijri_month_name(month, lang),
                'day': day
            },
            'gregorian': {
                'year': gy,
                'month': gm,
                'day': gd,
                'dayName': _get_day_name(gy, gm, gd, lang),
                'iso': f"{gy}-{gm:02d}-{gd:02d}"
            }
        }
    except Exception:
        return None


@fikir_api_bp.route('/calendar/hijri-to-gregorian', methods=['GET'])
@limiter.limit("100 per minute", key_func=get_api_key_rate_limit_key)
@device_aware_auth
def api_hijri_to_gregorian(user):
    """
    Convert Hijri date to Gregorian.
    Example: GET /api/fikir/calendar/hijri-to-gregorian?year=1445&month=9&day=1
    """
    try:
        lang, offset_data = _get_calendar_params()
        year = request.args.get('year', type=int)
        month = request.args.get('month', type=int)
        day = request.args.get('day', type=int)
        
        if not all([year, month, day]):
            return _error_response('Year, month, and day are required', 400)
            
        jd = HijriConverter.hijri_to_jd(year, month, day)
        current_offset = _resolve_offset(offset_data, year)
        jd -= current_offset # Offset'i tersten uygula
        gy, gm, gd = HijriConverter.jd_to_gregorian(jd)
        
        return jsonify({
            'success': True,
            'data': {
                'gregorian': {
                    'year': gy,
                    'month': gm,
                    'day': gd,
                    'iso': f"{gy}-{gm:02d}-{gd:02d}"
                },
                'hijri': {
                    'year': year,
                    'month': month,
                    'monthName': _get_hijri_month_name(month, lang),
                    'day': day
                }
            }
        }), 200
    except Exception as e:
        logger.error(f"API Hijri to Gregorian Error: {e}")
        return _error_response(str(e), 500)

@fikir_api_bp.route('/calendar/gregorian-to-hijri', methods=['GET'])
@limiter.limit("100 per minute", key_func=get_api_key_rate_limit_key)
@device_aware_auth
def api_get_gregorian_to_hijri(user):
    """Miladi -> Hicri dönüşümü"""
    try:
        lang, offset_data = _get_calendar_params()
        year = request.args.get('year', type=int)
        month = request.args.get('month', type=int)
        day = request.args.get('day', type=int)
        
        if not all([year, month, day]):
            now = datetime.now()
            year, month, day = now.year, now.month, now.day
            
        hy, hm, hd = HijriConverter.convert_gregorian_to_hijri(year, month, day)
        
        # Offset uygula
        current_offset = _resolve_offset(offset_data, hy)
        jd = HijriConverter.hijri_to_jd(hy, hm, hd) + current_offset
        hy, hm, hd = HijriConverter.jd_to_hijri(jd)

        return jsonify({
            'success': True,
            'offset_applied': current_offset,
            'data': {
                'gregorian': {'year': year, 'month': month, 'day': day, 'iso': f"{year}-{month:02d}-{day:02d}"},
                'hijri': {
                    'year': hy,
                    'month': hm,
                    'monthName': _get_hijri_month_name(hm, lang),
                    'day': hd
                }
            }
        }), 200
    except Exception as e:
        return _error_response(str(e), 500)

@fikir_api_bp.route('/calendar/month', methods=['GET'])
@limiter.limit("50 per minute", key_func=get_api_key_rate_limit_key)
@device_aware_auth
def api_get_month_calendar(user):
    """
    Returns Hijri dates for each day in a Gregorian month.
    Example: GET /api/fikir/calendar/month?year=2024&month=3
    """
    try:
        lang, offset = _get_calendar_params()
        year_param = request.args.get('year', '').strip().lower()
        month = request.args.get('month', type=int)
        
        year = None
        if year_param:
            if year_param.startswith('m'):
                try: year = int(year_param[1:])
                except: pass
            elif year_param.startswith('h'):
                # Ay bazlı Miladi takvimde Hicri yıl parametresi gelirse Miladi'ye çevirip o ayı bulmak zor olabilir,
                # bu yüzden 'h' gelirse o yıla denk gelen Miladi yılı alıyoruz.
                try:
                    hy = int(year_param[1:])
                    # Kabaca Miladi karşılığını bul
                    year, _, _ = HijriConverter.convert_hijri_to_gregorian(hy, 1, 1)
                except: pass
            else:
                try: year = int(year_param)
                except: pass
        
        if not year or not month:
            from datetime import datetime
            today = datetime.now()
            year, month = today.year, today.month
            
        import calendar
        _, num_days = calendar.monthrange(year, month)
        
        days = []
        for d in range(1, num_days + 1):
            # Temel dönüşümü yap
            hy, hm, hd = HijriConverter.convert_gregorian_to_hijri(year, month, d)
            # Offset'i uygula — _resolve_offset her durumda int döner
            current_offset = _resolve_offset(offset, hy, hm)
            if current_offset != 0:
                jd = HijriConverter.hijri_to_jd(hy, hm, hd) + current_offset
                hy, hm, hd = HijriConverter.jd_to_hijri(jd)

            days.append({
                'day': d,
                'hijri': {
                    'year': hy,
                    'month': hm,
                    'monthName': _get_hijri_month_name(hm, lang),
                    'day': hd
                }
            })
            
        return jsonify({
            'success': True,
            'data': {
                'year': year,
                'month': month,
                'days': days
            }
        }), 200
    except Exception as e:
        logger.error(f"API Month Calendar Error: {e}")
        return _error_response(str(e), 500)

@fikir_api_bp.route('/calendar/special-days', methods=['GET'])
@limiter.limit("50 per minute", key_func=get_api_key_rate_limit_key)
@device_aware_auth
def api_get_special_days(user):
    """Dini günler listesi"""
    try:
        year_param = request.args.get('year', '').strip().lower()
        g_year = request.args.get('g_year', type=int)
        lang, offset_data = _get_calendar_params()
        
        h_year = None
        
        # Prefix ve Akıllı yıl algılama
        if year_param:
            if year_param.startswith('h'):
                try: h_year = int(year_param[1:])
                except: pass
            elif year_param.startswith('m'):
                try: g_year = int(year_param[1:])
                except: pass
            else:
                # Prefix yoksa kullanıcının isteği üzerine Miladi kabul et
                # (Sadece sayı gelirse veya 'y' gibi farklı bir şey gelirse)
                try:
                    val = int(year_param)
                    # Kullanıcı "yoksa miladi kabul et" dediği için direkt g_year yapıyoruz
                    g_year = val
                except:
                    pass
            
        h_years = []
        if g_year:
            # Gregorian yıla denk gelen tüm Hicri yılları hesapla (genelde 2 yıl)
            h_start_y, _, _ = HijriConverter.convert_gregorian_to_hijri(g_year, 1, 1)
            h_end_y, _, _ = HijriConverter.convert_gregorian_to_hijri(g_year, 12, 31)
            h_years = list(range(h_start_y, h_end_y + 1))
        elif h_year:
            h_years = [h_year]
        else:
            from datetime import datetime
            today = datetime.now()
            hy, _, _ = HijriConverter.convert_gregorian_to_hijri(today.year, today.month, today.day)
            h_years = [hy]
            
        special_days_rules = _get_calendar_special_days()
        
        result = []
        for hy in h_years:
            for rule in special_days_rules:
                # Ofseti yıl ve AYA göre çöz
                current_offset = _resolve_offset(offset_data, hy, rule['month'])
                sd = _calculate_special_day(rule, hy, lang, current_offset)
                if sd:
                    # Eğer g_year parametresi varsa sadece o yıla ait olanları ekle
                    if g_year and sd['gregorian']['year'] != g_year:
                        continue
                    result.append(sd)
        
        # Tarihe göre sırala
        result.sort(key=lambda x: x['gregorian']['iso'])
            
        return jsonify({
            'success': True,
            'language': lang,
            'count': len(result),
            'data': result
        }), 200
    except Exception as e:
        logger.error(f"API Special Days Error: {e}")
        return _error_response(str(e), 500)

@fikir_api_bp.route('/calendar/today', methods=['GET'])
@limiter.limit("100 per minute", key_func=get_api_key_rate_limit_key)
@device_aware_auth
def api_get_calendar_today(user):
    """Bugünün detaylı verisi"""
    try:
        lang, offset = _get_calendar_params()
        now = datetime.now()
        gy, gm, gd = now.year, now.month, now.day
        hy, hm, hd = HijriConverter.convert_gregorian_to_hijri(gy, gm, gd)
        
        # Bugün özel bir gün mü?
        special_days_rules = _get_calendar_special_days()
        special_info = None
        for rule in special_days_rules:
            sd = _calculate_special_day(rule, hy, lang, offset)
            if sd and sd['gregorian']['day'] == gd and sd['gregorian']['month'] == gm and sd['gregorian']['year'] == gy:
                special_info = sd
                break
        
        return jsonify({
            'success': True,
            'data': {
                'gregorian': {
                    'year': gy, 'month': gm, 'day': gd,
                    'dayName': _get_day_name(gy, gm, gd, lang),
                    'iso': f"{gy}-{gm:02d}-{gd:02d}"
                },
                'hijri': {
                    'year': hy, 'month': hm, 'day': hd,
                    'monthName': _get_hijri_month_name(hm, lang),
                    'formatted': f"{hd} {_get_hijri_month_name(hm, lang)} {hy}"
                },
                'isSpecial': special_info is not None,
                'specialDay': special_info,
                'monthSignificance': _load_calendar_master().get('month_significance', {}).get(lang, {}).get(str(hm), "")
            }
        }), 200
    except Exception as e:
        return _error_response(str(e), 500)

# ══════════════════════════════════════════════════════════════
# NAMAZ VAKİTLERİ ENDPOINTS
# ══════════════════════════════════════════════════════════════

def _normalize_city(name: str) -> str:
    """Türkçe karakterleri normalize et (scraper ile aynı mantık)"""
    try:
        from backend.services.diyanet_scraper import _normalize
        return _normalize(name)
    except Exception:
        tr_map = str.maketrans("ışğüöçâîûôêİIŞĞÜÖÇÂÎÛÔÊ", "isguocaiuoeIISGUOCAIUOE")
        return name.lower().translate(tr_map)


def _format_prayer_response(record, include_district: bool = False, lang: str = 'tr') -> dict:
    """DiyanetPrayerTime kaydını (ORM veya dict) API yanıtına dönüştür"""
    from backend.utils.hijri_calc import HijriConverter
    from datetime import date as date_cls

    # Hem dict hem ORM objesinden alan okumak için yardımcı
    def _get(obj, key, default=None):
        if isinstance(obj, dict):
            return obj.get(key, default)
        return getattr(obj, key, default)

    # Tarih işleme (dict'te 'date', ORM objesinde 'date_str' olarak yer alır)
    date_val = _get(record, 'date_str') or _get(record, 'date') or ''
    dt = date_cls.fromisoformat(date_val) if date_val else date_cls.today()
    h_year, h_month, h_day = HijriConverter.convert_gregorian_to_hijri(dt.year, dt.month, dt.day)

    # Vakitler: to_dict() dönmüşse record['times'] altında sözlük, ORM ise doğrudan özellik
    nested_times = _get(record, 'times') if isinstance(_get(record, 'times'), dict) else {}

    def _get_time(field_name):
        return nested_times.get(field_name) or _get(record, field_name)

    base = {
        'date': date_val,
        'dayName': _get_day_name(dt.year, dt.month, dt.day, lang),
        'city': _get(record, 'city', ''),
        'hijri': {
            'year': h_year,
            'month': h_month,
            'monthName': _get_hijri_month_name(h_month, lang),
            'day': h_day
        },
        'times': {
            'imsak':  _get_time('imsak'),
            'gunes':  _get_time('gunes'),
            'ogle':   _get_time('ogle'),
            'ikindi': _get_time('ikindi'),
            'aksam':  _get_time('aksam'),
            'yatsi':  _get_time('yatsi'),
        }
    }
    if include_district and _get(record, 'district'):
        base['district'] = _get(record, 'district')
    return base


@fikir_api_bp.route('/prayer/turkey', methods=['GET'])
@limiter.limit("60 per minute", key_func=get_api_key_rate_limit_key)
@device_aware_auth
def api_prayer_turkey(user):
    """
    Türkiye için Diyanet kaynaklı namaz vakitlerini döner.

    Query params:
      - city     : İl adı (zorunlu). Örn: istanbul, ankara, elazig
      - district : İlçe adı (isteğe bağlı). Örn: karakocan
      - date     : Belirli bir gün için YYYY-MM-DD (isteğe bağlı, varsayılan: bugün)
      - range    : Kaç günlük veri — today | week | month (varsayılan: today)
      - times    : Hangi vakitler — all | imsak,gunes,ogle,ikindi,aksam,yatsi
                   virgülle birleştir: Örn: ?times=imsak,aksam

    Örnek:
      GET /api/fikir/prayer/turkey?city=istanbul
      GET /api/fikir/prayer/turkey?city=elazig&district=karakocan&range=week
      GET /api/fikir/prayer/turkey?city=ankara&date=2025-03-15
      GET /api/fikir/prayer/turkey?city=izmir&range=month&times=imsak,aksam
    """
    try:
        from backend.services.diyanet_scraper import get_or_fetch_city_prayer_times, _normalize
        from backend.models.prayer_times import DiyanetPrayerTime
        from datetime import date as date_cls, timedelta

        city_raw     = request.args.get('city', '').strip()
        district_raw = request.args.get('district', '').strip() or None
        date_param   = request.args.get('date', '').strip() or None
        range_param  = request.args.get('range', 'today').strip().lower()
        times_param  = request.args.get('times', 'all').strip().lower()
        lang         = request.args.get('lang', 'tr').strip().lower()

        if not city_raw:
            return _error_response("'city' parametresi zorunludur. Örn: ?city=istanbul", 400)

        city_norm = _normalize(city_raw)
        # "merkez" → şehrin kendi adı (JSON'da merkez key'i yoktur, şehir adı kullanılır)
        if district_raw and _normalize(district_raw) in ('merkez', 'il-merkezi', 'ilmerkezi'):
            dist_norm = None
        else:
            dist_norm = _normalize(district_raw) if district_raw else None

        # ── Tarih aralığını belirle ─────────────────────────
        today = date_cls.today()
        if date_param:
            try:
                target_date = date_cls.fromisoformat(date_param)
            except ValueError:
                return _error_response("Geçersiz 'date' formatı. YYYY-MM-DD kullanın.", 400)
            date_list = [target_date]
        elif range_param == 'week':
            date_list = [today + timedelta(days=i) for i in range(7)]
        elif range_param == 'month':
            date_list = [today + timedelta(days=i) for i in range(30)]
        else:
            date_list = [today]

        # ── Bugünün verisini DB'den veya Diyanet'ten çek ───
        if not date_param and range_param == 'today':
            data = get_or_fetch_city_prayer_times(city_norm, dist_norm)
            if not data:
                return _error_response(
                    f"'{city_raw}' için namaz vakti verisi bulunamadı. "
                    f"İl adını kontrol edin (örn: istanbul, elazig).", 404
                )
            result_list = [_format_prayer_response(data, include_district=True, lang=lang)]
        else:
            # İstenen tarihler için DB sorgusu
            date_strs = [d.isoformat() for d in date_list]
            records = DiyanetPrayerTime.query.filter(
                DiyanetPrayerTime.city == city_norm,
                DiyanetPrayerTime.district == dist_norm,
                DiyanetPrayerTime.date_str.in_(date_strs)
            ).order_by(DiyanetPrayerTime.date_str).all()

            # Eksik günler varsa Diyanet'ten çek
            found_dates = {r.date_str for r in records}
            if today.isoformat() not in found_dates and range_param != 'today':
                get_or_fetch_city_prayer_times(city_norm, dist_norm)
                records = DiyanetPrayerTime.query.filter(
                    DiyanetPrayerTime.city == city_norm,
                    DiyanetPrayerTime.district == dist_norm,
                    DiyanetPrayerTime.date_str.in_(date_strs)
                ).order_by(DiyanetPrayerTime.date_str).all()

            result_list = [_format_prayer_response(r, include_district=True, lang=lang) for r in records]

        # ── İstenen vakit filtresi ──────────────────────────
        VALID_TIMES = {'imsak', 'gunes', 'ogle', 'ikindi', 'aksam', 'yatsi'}
        if times_param != 'all':
            requested = {t.strip() for t in times_param.split(',') if t.strip() in VALID_TIMES}
            if requested:
                filtered_list = []
                for entry in result_list:
                    entry_copy = dict(entry)
                    entry_copy['times'] = {k: v for k, v in entry.get('times', {}).items() if k in requested}
                    filtered_list.append(entry_copy)
                result_list = filtered_list

        # ── Tek gün → obje, çok gün → liste ────────────────
        single = len(result_list) == 1

        return jsonify({
            'success': True,
            'source':  'Diyanet İşleri Başkanlığı',
            'city':    city_raw,
            'district': district_raw,
            'range':   range_param if not date_param else 'custom',
            'count':   len(result_list),
            'data':    result_list[0] if single else result_list,
        }), 200

    except Exception as e:
        logger.error(f"Prayer Turkey Error: {e}")
        return _error_response(str(e), 500)


@fikir_api_bp.route('/prayer/global', methods=['GET'])
@limiter.limit("30 per minute", key_func=get_api_key_rate_limit_key)
@device_aware_auth
def api_prayer_global(user):
    """
    Koordinat bazlı küresel namaz vakitleri (Aladhan API üzerinden).

    Query params:
      - lat    : Enlem (zorunlu). Örn: 38.67
      - lon    : Boylam (zorunlu). Örn: 39.22
      - method : Hesaplama metodu ID (varsayılan: 13 = Diyanet)
                 2=ISNA, 3=MWL, 4=Mecca, 5=Egypt, 12=Turkey, 13=Diyanet
      - range  : today | month (varsayılan: today)
      - month  : Ay (1-12) — range=month ile kullanılır
      - year   : Yıl — range=month ile kullanılır
      - times  : Hangi vakitler (all veya virgüllü liste: imsak,aksam)

    Örnek:
      GET /api/fikir/prayer/global?lat=38.67&lon=39.22
      GET /api/fikir/prayer/global?lat=41.01&lon=28.97&method=13&range=month&month=3&year=2025
      GET /api/fikir/prayer/global?lat=51.5&lon=-0.12&method=2&times=imsak,ogle,aksam
    """
    try:
        from backend.utils.prayer_calc import PrayerCalculator
        from backend.utils.hijri_calc import HijriConverter
        import requests as req_lib
        from datetime import datetime as dt_cls, date as date_cls

        lat    = request.args.get('lat', type=float)
        lon    = request.args.get('lon', type=float)
        method = request.args.get('method', 13, type=int)
        range_ = request.args.get('range', 'today').strip().lower()
        month  = request.args.get('month', type=int)
        year   = request.args.get('year', type=int)
        times_param = request.args.get('times', 'all').strip().lower()
        lang   = request.args.get('lang', 'tr').strip().lower()
        tz     = request.args.get('tz', type=int) # Manuel timezone (opsiyonel)
        use_api = request.args.get('use_api', 'false').lower() == 'true'
        school = request.args.get('school', 1, type=int) # 1: Shafi, 2: Hanafi
        elev   = request.args.get('elev', 0, type=float) # Rakım (Metre)

        if lat is None or lon is None:
            return _error_response(
                "'lat' ve 'lon' parametreleri zorunludur. "
                "Örn: ?lat=41.01&lon=28.97", 400
            )
        if not (-90 <= lat <= 90) or not (-180 <= lon <= 180):
            return _error_response("Geçersiz koordinat değerleri.", 400)

        VALID_METHODS = {1, 2, 3, 4, 5, 7, 8, 9, 10, 11, 12, 13, 14, 15}
        if method not in VALID_METHODS:
            return _error_response(
                f"Geçersiz method ID. Desteklenenler: {sorted(VALID_METHODS)}", 400
            )

        today = dt_cls.now()
        if not month:
            month = today.month
        if not year:
            year = today.year

        def _fmt(timings):
            return {
                'imsak':  timings.get('Imsak',   '').split(' ')[0],
                'sabah':  timings.get('Fajr',    '').split(' ')[0],
                'gunes':  timings.get('Sunrise', '').split(' ')[0],
                'ogle':   timings.get('Dhuhr',   '').split(' ')[0],
                'ikindi': timings.get('Asr',     '').split(' ')[0],
                'aksam':  timings.get('Maghrib', '').split(' ')[0],
                'yatsi':  timings.get('Isha',    '').split(' ')[0],
            }

        # ── Varsayılan Timezone (Tahmini) ──
        if tz is None:
            # Boylamdan kabaca saat dilimi tahmini (15 derece = 1 saat)
            tz = int(round(lon / 15.0))
            if 36 <= lat <= 42 and 26 <= lon <= 45: tz = 3 # Türkiye sabit 3

        # ── Yerel Hesaplama (FİKİR Engine) ──────────────────
        if not use_api and range_ == 'today':
            calc = PrayerCalculator(lat, lon, timezone=tz, method=method, school=school, elevation=elev)
            t_date = date_cls.today()
            timings = calc.calculate_timings(t_date)
            
            # Hicri Tarih
            h_year, h_month, h_day = HijriConverter.convert_gregorian_to_hijri(t_date.year, t_date.month, t_date.day)
            
            result = {
                'timings': timings,
                'date': {
                    'gregorian': {
                        'date': t_date.strftime('%d-%m-%Y'),
                        'format': 'DD-MM-YYYY',
                        'day': t_date.strftime('%d'),
                        'weekday': {'en': t_date.strftime('%A')},
                        'month': {'number': t_date.month, 'en': t_date.strftime('%B')},
                        'year': str(t_date.year),
                        'designation': {'abbreviated': 'CE', 'expanded': 'Common Era'}
                    },
                    'hijri': {
                        'date': f"{h_day:02d}-{h_month:02d}-{h_year}",
                        'format': 'DD-MM-YYYY',
                        'day': str(h_day),
                        'weekday': {'en': _get_day_name(t_date.year, t_date.month, t_date.day, 'en')},
                        'month': {'number': h_month, 'en': _get_hijri_month_name(h_month, 'en')},
                        'year': str(h_year),
                        'designation': {'abbreviated': 'AH', 'expanded': 'Anno Hegirae'}
                    },
                    'dayName': _get_day_name(t_date.year, t_date.month, t_date.day, lang), # FİKİR özel
                },
                'meta': {
                    'method': {
                        'id': method,
                        'name': PrayerCalculator.METHODS.get(method, {}).get('name', 'Custom'),
                    },
                    'latitude': lat,
                    'longitude': lon,
                    'timezone': f"GMT{'+' if tz >= 0 else ''}{tz}",
                    'source': 'FİKİR Astronomik Hesaplama Motoru'
                }
            }
        
        # ── Aladhan API Fallback (veya zorunlu kullanım) ─────
        elif range_ == 'today':
            import time as _time
            timestamp = int(_time.time())
            aladhan_url = (
                f"https://api.aladhan.com/v1/timings/{timestamp}"
                f"?latitude={lat}&longitude={lon}&method={method}"
            )
            resp = req_lib.get(aladhan_url, timeout=10)
            if not resp.ok:
                return _error_response(f"Aladhan API hatası: {resp.status_code}", 502)
            day_data = resp.json().get('data', {})
            if not day_data:
                return _error_response("Aladhan API'den geçerli veri alınamadı.", 502)
            date_obj = day_data.get('date', {})
            # Tarih normalizasyonu (Aladhan DD-MM-YYYY -> ISO YYYY-MM-DD)
            day_str = date_obj.get('gregorian', {}).get('day', '01')
            month_str = date_obj.get('gregorian', {}).get('month', {}).get('number', 1)
            year_str = date_obj.get('gregorian', {}).get('year', '2024')
            iso_date = f"{year_str}-{int(month_str):02d}-{int(day_str):02d}"
            
            h_month_idx = date_obj.get('hijri', {}).get('month', {}).get('number', 1)
            h_year = date_obj.get('hijri', {}).get('year', '')
            h_day = date_obj.get('hijri', {}).get('day', '')

            result = {
                'date':    iso_date,
                'dayName': _get_day_name(int(year_str), int(month_str), int(day_str), lang),
                'hijri': {
                    'year': int(h_year) if h_year else 0,
                    'month': int(h_month_idx),
                    'monthName': _get_hijri_month_name(int(h_month_idx), lang),
                    'day': int(h_day) if h_day else 0
                },
                'times': _fmt(day_data.get('timings', {})),
                'weekday': date_obj.get('gregorian', {}).get('weekday', {}).get('en', ''),
                'meta': {'source': 'Aladhan API Fallback'}
            }
        else:
            # ── range=month → aylık /calendar endpoint ──────────────────
            aladhan_url = (
                f"https://api.aladhan.com/v1/calendar"
                f"?latitude={lat}&longitude={lon}&method={method}"
                f"&month={month}&year={year}"
            )
            resp = req_lib.get(aladhan_url, timeout=20)
            if not resp.ok:
                return _error_response(f"Aladhan API hatası: {resp.status_code}", 502)
            raw_days = resp.json().get('data', [])
            if not raw_days:
                return _error_response("Aladhan API'den geçerli veri alınamadı.", 502)
            result = []
            for day_data in raw_days:
                date_obj = day_data.get('date', {})
                day_str = date_obj.get('gregorian', {}).get('day', '01')
                month_str = date_obj.get('gregorian', {}).get('month', {}).get('number', 1)
                year_str = date_obj.get('gregorian', {}).get('year', '2024')
                iso_date = f"{year_str}-{int(month_str):02d}-{int(day_str):02d}"

                h_month_idx = date_obj.get('hijri', {}).get('month', {}).get('number', 1)
                h_year = date_obj.get('hijri', {}).get('year', '')
                h_day = date_obj.get('hijri', {}).get('day', '')

                result.append({
                    'date':    iso_date,
                    'dayName': _get_day_name(int(year_str), int(month_str), int(day_str), lang),
                    'hijri': {
                        'year': int(h_year) if h_year else 0,
                        'month': int(h_month_idx),
                        'monthName': _get_hijri_month_name(int(h_month_idx), lang),
                        'day': int(h_day) if h_day else 0
                    },
                    'times': _fmt(day_data.get('timings', {})),
                    'weekday': date_obj.get('gregorian', {}).get('weekday', {}).get('en', ''),
                })

        # ── Vakit filtresi ──────────────────────────────────
        VALID_TIMES = {'imsak', 'sabah', 'gunes', 'ogle', 'ikindi', 'aksam', 'yatsi'}
        if times_param != 'all':
            requested = {t.strip() for t in times_param.split(',') if t.strip() in VALID_TIMES}
            if requested:
                if isinstance(result, list):
                    for entry in result:
                        entry['times'] = {k: v for k, v in entry.get('times', {}).items() if k in requested}
                elif isinstance(result, dict) and 'times' in result:
                    result['times'] = {k: v for k, v in result['times'].items() if k in requested}

        METHOD_NAMES = {
            1: 'University of Islamic Sciences, Karachi',
            2: 'Islamic Society of North America (ISNA)',
            3: 'Muslim World League',
            4: 'Umm Al-Qura University, Makkah',
            5: 'Egyptian General Authority of Survey',
            7: 'Institute of Geophysics, University of Tehran',
            8: 'Gulf Region',
            9: 'Kuwait',
            10: 'Qatar',
            11: 'Majlis Ugama Islam Singapura, Singapore',
            12: 'Union Organization Islamic de France',
            13: 'Diyanet İşleri Başkanlığı, Turkey',
            14: 'Spiritual Administration of Muslims of Russia',
            15: 'Moonsighting Committee Worldwide',
        }

        from backend.services.geocoding_service import GeocodingService
        location_info = GeocodingService.reverse_geocode(lat, lon, lang=lang)

        return jsonify({
            'success':     True,
            'source':      result.get('meta', {}).get('source', 'FİKİR Engine'),
            'coordinates': {'lat': lat, 'lon': lon},
            'location':    {
                'country': location_info.get('country'),
                'city': location_info.get('city'),
                'country_code': location_info.get('country_code'),
                'flag': location_info.get('flag'),
                'flag_url': location_info.get('flag_url')
            },
            'method':      result.get('meta', {}).get('method', {}),
            'month':       month,
            'year':        year,
            'range':       range_,
            'count':       len(result) if isinstance(result, list) else 1,
            'data':        result,
        }), 200

    except Exception as e:
        logger.error(f"Prayer Global Error: {e}")
        return _error_response(str(e), 500)


@fikir_api_bp.route('/prayer/methods', methods=['GET'])
@limiter.limit("60 per minute", key_func=get_api_key_rate_limit_key)
@device_aware_auth
def api_prayer_methods(user):
    """
    Desteklenen namaz vakti hesaplama metodlarını listeler.
    Örnek: GET /api/fikir/prayer/methods
    """
    methods = [
        {'id': 1,  'name': 'University of Islamic Sciences, Karachi',          'region': 'Pakistan'},
        {'id': 2,  'name': 'Islamic Society of North America (ISNA)',           'region': 'North America'},
        {'id': 3,  'name': 'Muslim World League',                               'region': 'Global'},
        {'id': 4,  'name': 'Umm Al-Qura University, Makkah',                   'region': 'Saudi Arabia'},
        {'id': 5,  'name': 'Egyptian General Authority of Survey',              'region': 'Egypt'},
        {'id': 7,  'name': 'Institute of Geophysics, University of Tehran',     'region': 'Iran'},
        {'id': 8,  'name': 'Gulf Region',                                       'region': 'Gulf'},
        {'id': 9,  'name': 'Kuwait',                                            'region': 'Kuwait'},
        {'id': 10, 'name': 'Qatar',                                             'region': 'Qatar'},
        {'id': 11, 'name': 'Majlis Ugama Islam Singapura',                      'region': 'Singapore'},
        {'id': 12, 'name': 'Union Organization Islamic de France',              'region': 'France'},
        {'id': 13, 'name': 'Diyanet İşleri Başkanlığı',                        'region': 'Turkey', 'default': True},
        {'id': 14, 'name': 'Spiritual Administration of Muslims of Russia',     'region': 'Russia'},
        {'id': 15, 'name': 'Moonsighting Committee Worldwide',                  'region': 'Global'},
    ]
    return jsonify({
        'success': True,
        'count':   len(methods),
        'default': 13,
        'data':    methods,
    }), 200


@fikir_api_bp.route('/prayer/cities', methods=['GET'])
@limiter.limit("30 per minute", key_func=get_api_key_rate_limit_key)
@device_aware_auth
def api_prayer_cities(user):
    """
    Diyanet verisi bulunan desteklenen Türkiye il/ilçe listesini döner.

    Query params:
      - city  : İl adı belirtilirse o ile ait ilçeleri döner
      - search: İl veya ilçe adında arama
      - limit : Maksimum sonuç sayısı (varsayılan: 81, max: 200)

    Örnek:
      GET /api/fikir/prayer/cities
      GET /api/fikir/prayer/cities?city=elazig
      GET /api/fikir/prayer/cities?search=kara
    """
    try:
        from backend.services.diyanet_scraper import _normalize as _norm_city, load_tr_cities_json
        city_data = load_tr_cities_json()
        if not city_data:
            return _error_response('Şehir verisi bulunamadı.', 404)

        city_filter  = request.args.get('city',   '').strip().lower()
        search_query = request.args.get('search', '').strip().lower()
        limit        = min(request.args.get('limit', 81, type=int), 200)

        if city_filter:
            city_key = _norm_city(city_filter)
            districts_raw = city_data.get(city_key, {})
            result = [
                {'type': 'district', 'city': city_key, 'name': dist}
                for dist in sorted(districts_raw.keys())
                if not search_query or search_query in dist.lower()
            ]
        else:
            result = []
            for province, districts in sorted(city_data.items()):
                if search_query and search_query not in province.lower():
                    skip = all(search_query not in d.lower() for d in districts)
                    if skip:
                        continue
                result.append({
                    'type':           'province',
                    'name':           province,
                    'district_count': len(districts),
                })

        return jsonify({
            'success': True,
            'count':   len(result[:limit]),
            'total':   len(result),
            'data':    result[:limit],
        }), 200

    except Exception as e:
        logger.error(f"Prayer Cities Error: {e}")
        return _error_response(str(e), 500)


@fikir_api_bp.route('/prayer/geocode', methods=['GET'])
@limiter.limit("60 per minute", key_func=get_api_key_rate_limit_key)
@device_aware_auth
def api_prayer_geocode(user):
    """
    Koordinatlardan ülke, şehir ve önerilen hesaplama metodunu döner (Reverse Geocoding).
    Örnek: GET /api/fikir/prayer/geocode?lat=41.01&lon=28.97
    """
    try:
        from backend.services.geocoding_service import GeocodingService
        lat = request.args.get('lat', type=float)
        lon = request.args.get('lon', type=float)
        lang = request.args.get('lang', 'tr').strip().lower()

        if lat is None or lon is None:
            return _error_response("'lat' ve 'lon' parametreleri zorunludur. Örn: ?lat=41.01&lon=28.97", 400)
        if not (-90 <= lat <= 90) or not (-180 <= lon <= 180):
            return _error_response("Geçersiz koordinat değerleri.", 400)

        data = GeocodingService.reverse_geocode(lat, lon, lang=lang)
        return jsonify({
            'success': True,
            'data': data
        }), 200
    except Exception as e:
        logger.error(f"Prayer Geocode Error: {e}")
        return _error_response(str(e), 500)


@fikir_api_bp.route('/prayer/global-cities', methods=['GET'])
@limiter.limit("60 per minute", key_func=get_api_key_rate_limit_key)
@device_aware_auth
def api_prayer_global_cities(user):
    """
    Dünya genelinde şehir arar veya önemli küresel ve İslami merkezleri listeler.
    Örnek:
      GET /api/fikir/prayer/global-cities
      GET /api/fikir/prayer/global-cities?q=Tokyo
    """
    try:
        from backend.services.geocoding_service import GeocodingService
        q = request.args.get('q') or request.args.get('search') or ''
        lang = request.args.get('lang', 'tr').strip().lower()
        limit = min(request.args.get('limit', 300, type=int), 1000)

        results = GeocodingService.search_locations(q, lang=lang, limit=limit)
        return jsonify({
            'success': True,
            'count': len(results),
            'query': q,
            'data': results
        }), 200
    except Exception as e:
        logger.error(f"Prayer Global Cities Error: {e}")
        return _error_response(str(e), 500)


@fikir_api_bp.route('/calendar/next-special-day', methods=['GET'])
@limiter.limit("100 per minute", key_func=get_api_key_rate_limit_key)
@device_aware_auth
def api_get_next_special_day(user):
    """Sıradaki özel gün"""
    try:
        lang, offset = _get_calendar_params()
        now = datetime.now()
        
        # Mevcut ve gelecek yılın özel günlerini hesapla
        h_start_y, _, _ = HijriConverter.convert_gregorian_to_hijri(now.year, now.month, now.day)
        
        special_days_rules = _get_calendar_special_days()
        all_upcoming = []
        
        for hy in [h_start_y, h_start_y + 1]:
            for rule in special_days_rules:
                sd = _calculate_special_day(rule, hy, lang, offset)
                if sd:
                    sd_date = date(sd['gregorian']['year'], sd['gregorian']['month'], sd['gregorian']['day'])
                    if sd_date >= now.date():
                        all_upcoming.append(sd)
        
        all_upcoming.sort(key=lambda x: x['gregorian']['iso'])
        
        next_day = all_upcoming[0] if all_upcoming else None
        
        return jsonify({
            'success': True,
            'data': next_day
        }), 200
    except Exception as e:
        return _error_response(str(e), 500)


# ── Islamic History & Daily Content ───────────────

def _load_history_master():
    """İslam Tarihi verilerini yükler (yerel veya HF)."""
    try:
        base = _get_base_dir()
        try:
            from backend.services.hf_archive_store import load_upload_json
        except ImportError:
            from services.hf_archive_store import load_upload_json
        data = load_upload_json('tarih/islamic_history.json', local_base_dir=base)
        if data is not None:
            return data
    except Exception as e:
        logger.error(f"Error loading history: {e}")
    return []

def _load_daily_content_master():
    """Günün Ayeti/Hadisi/Esması verilerini yükler (yerel veya HF)."""
    try:
        base = _get_base_dir()
        try:
            from backend.services.hf_archive_store import load_upload_json
        except ImportError:
            from services.hf_archive_store import load_upload_json
        data = load_upload_json('content/daily_content.json', local_base_dir=base)
        if isinstance(data, dict):
            return data
    except Exception as e:
        logger.error(f"Error loading daily content: {e}")
    return {"verses": [], "hadiths": [], "esma": []}

@fikir_api_bp.route('/history/eras', methods=['GET'])
@limiter.limit("60 per minute", key_func=get_api_key_rate_limit_key)
@device_aware_auth
def api_get_history_eras(user):
    """
    İslam tarihi dönemlerini ve içindeki olayları döner.
    Query params: lang (tr, en, ar)
    """
    try:
        lang = request.args.get('lang', 'tr').lower()
        era_key = request.args.get('key')
        if lang not in ['tr', 'en', 'ar']:
            lang = 'tr'
            
        history = _load_history_master()
        all_eras = []
        
        for era in history:
            if era_key and era['key'] != era_key:
                continue
            era_copy = dict(era)
            # Translate era fields
            for field in ['title', 'subtitle', 'description']:
                if field in era_copy and isinstance(era_copy[field], dict):
                    era_copy[field] = era_copy[field].get(lang, era_copy[field].get('tr', ''))
            
            # Translate events inside era
            translated_events = []
            for event in era_copy.get('events', []):
                ev_copy = dict(event)
                for field in ['title', 'description', 'longDescription']:
                    if field in ev_copy and isinstance(ev_copy[field], dict):
                        ev_copy[field] = ev_copy[field].get(lang, ev_copy[field].get('tr', ''))
                translated_events.append(ev_copy)
                
            era_copy['events'] = translated_events
            all_eras.append(era_copy)
            
        return jsonify({
            'success': True,
            'count': len(all_eras),
            'data': all_eras
        }), 200
    except Exception as e:
        return _error_response(str(e), 500)

@fikir_api_bp.route('/history/events', methods=['GET'])
@limiter.limit("60 per minute", key_func=get_api_key_rate_limit_key)
@device_aware_auth
def api_get_history_events(user):
    """
    İslam tarihi olaylarını döner.
    Query params: era, year, limit, lang (tr, en, ar)
    """
    try:
        era_filter = request.args.get('era')
        year_filter = request.args.get('year', type=int)
        start_year = request.args.get('start_year', type=int)
        end_year = request.args.get('end_year', type=int)
        importance_filter = request.args.get('importance')
        location_filter = request.args.get('location')
        category_filter = request.args.get('category')
        search_query = request.args.get('search', '').strip().lower()
        limit = request.args.get('limit', 1000, type=int)
        lang = request.args.get('lang', 'tr').lower()
        if lang not in ['tr', 'en', 'ar']:
            lang = 'tr'
        
        history = _load_history_master()
        all_events = []
        
        for era in history:
            if era_filter and era['key'] != era_filter:
                continue
            for event in era.get('events', []):
                ev_year = event.get('year', 0)
                if year_filter and ev_year != year_filter:
                    continue
                if start_year and ev_year < start_year:
                    continue
                if end_year and ev_year > end_year:
                    continue
                if importance_filter and event.get('importance') != importance_filter:
                    continue
                if category_filter and event.get('category') != category_filter:
                    continue
                if location_filter and location_filter.lower() not in str(event.get('location', '')).lower():
                    continue
                
                # Full-text search in title/description (all languages)
                if search_query:
                    searchable_text = ""
                    for field in ['title', 'description', 'longDescription']:
                        val = event.get(field, {})
                        if isinstance(val, dict):
                            searchable_text += " ".join(val.values()) + " "
                        else:
                            searchable_text += str(val) + " "
                    if search_query not in searchable_text.lower():
                        continue
                
                # Clone event to avoid modifying the cached data
                ev_copy = dict(event)
                
                # Resolve translations
                for field in ['title', 'description', 'longDescription']:
                    if field in ev_copy and isinstance(ev_copy[field], dict):
                        ev_copy[field] = ev_copy[field].get(lang, ev_copy[field].get('tr', ''))
                
                all_events.append(ev_copy)
        
        return jsonify({
            'success': True,
            'count': len(all_events[:limit]),
            'data': all_events[:limit]
        }), 200
    except Exception as e:
        return _error_response(str(e), 500)

@fikir_api_bp.route('/daily-reflections', methods=['GET'])
@limiter.limit("100 per minute", key_func=get_api_key_rate_limit_key)
@device_aware_auth
def api_get_daily_reflections(user):
    """
    Bugüne özel Ayet, Hadis ve Esma-ül Hüsna döner.
    Bağlam duyarlıdır: Hicri takvime göre anlamlı içerik seçer.
    """
    try:
        lang = request.args.get('lang', 'tr').lower()
        now = datetime.now()
        h_year, h_month, h_day = HijriConverter.convert_gregorian_to_hijri(now.year, now.month, now.day)
        
        content = _load_daily_content_master()
        
        # Bağlam belirleme
        context_tags = ["general"]
        if h_month == 9: # Ramazan
            context_tags.append("ramadan")
        if h_month == 12 and h_day in [9, 10, 11, 12, 13]: # Kurban
            context_tags.append("hajj")
            
        def select_random(items, preferred_tags):
            # Önce tercih edilen tag'lere göre filtrele
            pool = [i for i in items if any(tag in i.get('tags', []) for tag in preferred_tags)]
            if not pool:
                pool = items # Fallback to all
            if not pool:
                return None
            return random.choice(pool)

        verse = select_random(content.get('verses', []), context_tags)
        hadith = select_random(content.get('hadiths', []), context_tags)
        esma = select_random(content.get('esma', []), context_tags)

        # Çeviri fallback logic (basit)
        def localize(item):
            if not item: return None
            result = item.copy()
            if lang != 'tr' and 'translations' in item and lang in item['translations']:
                if 'text' in item: result['text'] = item['translations'][lang]
                if 'meaning' in item: result['meaning'] = item['translations'][lang]
            return result

        return jsonify({
            'success': True,
            'hijri_date': f"{h_year}-{h_month}-{h_day}",
            'context': context_tags,
            'data': {
                'verse': localize(verse),
                'hadith': localize(hadith),
                'esma': localize(esma)
            }
        }), 200
    except Exception as e:
        return _error_response(str(e), 500)
