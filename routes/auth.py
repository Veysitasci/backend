# -*- coding: utf-8 -*-
"""
Authentication Routes - Fixed and Enhanced
Düzeltmeler:
- join_date hatası kaldırıldı (user.created_at zaten var)
- Email verification opsiyonel yapıldı
- Daha iyi error handling
- Token validation güçlendirildi
"""
from flask import Blueprint, request, jsonify, current_app, redirect

# Import'ları backend klasöründen çalıştırıldığında relative yap
# Absolute import - tüm dosyalar backend.extensions kullanmalı
from backend.extensions import db, generate_token, limiter, auth_limit, verify_limit, sensitive_limit
from backend.models.user import User, UserStats
from backend.utils.helpers import is_strong_password
from backend.services.email_service import send_verification_email, send_password_reset_email, send_verification_link_email, send_new_device_login_email
from backend.services.two_factor_service import initiate_2fa, verify_2fa_code
from backend.services.captcha_service import verify_captcha
from backend.services.cloudflare_service import verify_turnstile_token
from backend.utils.decorators import token_required
from backend.utils.gamification import award_quran_points, award_badge
import jwt
from google.oauth2 import id_token
from google.auth.transport import requests as google_requests
from datetime import datetime, timezone, timedelta
import logging
import re
import os
import secrets
import random
import hmac
import ipaddress
from urllib.parse import urlparse
from typing import Dict

logger = logging.getLogger(__name__)

# Email verification code cache (in-memory, production'da Redis kullanılmalı)


def resolve_client_ip(req) -> str:
    """
    Resolve the best-effort client IP.
    - By default, use remote_addr.
    - If TRUST_X_FORWARDED_FOR=True, use the first valid X-Forwarded-For IP.
    """
    trust_xff = bool(current_app.config.get('TRUST_X_FORWARDED_FOR', False))
    xff_value = req.headers.get('X-Forwarded-For', '')

    if trust_xff and xff_value:
        for raw_ip in xff_value.split(','):
            candidate = raw_ip.strip()
            if not candidate:
                continue
            try:
                ipaddress.ip_address(candidate)
                return candidate
            except ValueError:
                continue

    return req.remote_addr


def create_user_session(user_id: int, device_info: dict, incoming_ip: str, user_agent: str) -> tuple:
    """
    Cihaz ve konum bilgilerini toplayıp yeni bir UserSession kaydı oluşturur ve kaydeder.
    Returns: (new_session, detected_device, geolocation, is_new_device, user_sessions)
    """
    from backend.models.user import UserSession
    from backend.services.device_detection_service import DeviceDetector, get_device_name, is_trusted_device
    from backend.services.geolocation_service import GeolocationService, format_location_display
    
    client_type = device_info.get('client_type', 'web')
    
    # User-Agent'tan client_type doğrulaması
    is_mobile_ua = any(k in user_agent for k in ['Expo', 'okhttp', 'Darwin', 'CFNetwork', 'React-Native'])
    if is_mobile_ua:
        client_type = 'mobile'
    elif client_type == 'mobile' and ('Mozilla/' in user_agent or 'Chrome/' in user_agent or 'Safari/' in user_agent):
        client_type = 'web'
        
    if client_type == 'web' and not device_info.get('device_name'):
        device_info['device_name'] = user_agent[:200] if user_agent else 'Web Tarayıcı'
        
    detected_device = DeviceDetector.get_device_info(user_agent, device_info)
    geolocation = GeolocationService.get_location_from_ip(incoming_ip)
    detailed_device_name = get_device_name(detected_device)
    
    user_sessions = UserSession.query.filter_by(user_id=user_id, is_active=True).all()
    is_known_device, trust_reason = is_trusted_device(user_sessions, incoming_ip, detected_device)
    is_new_device = not is_known_device
    
    new_session = UserSession(
        user_id=user_id,
        device_id=device_info.get('device_id'),
        device_name=detailed_device_name,
        device_type=detected_device.get('device_type', 'unknown'),
        client_type=client_type,
        browser=detected_device.get('browser'),
        browser_version=detected_device.get('browser_version'),
        os=detected_device.get('os'),
        os_version=detected_device.get('os_version'),
        ip_address=incoming_ip,
        user_agent=detected_device.get('raw_user_agent'),
        location=format_location_display(geolocation),
        country=geolocation.get('country') if geolocation else None,
        country_code=geolocation.get('country_code') if geolocation else None,
        city=geolocation.get('city') if geolocation else None,
        district=geolocation.get('district') if geolocation else None,
        isp=geolocation.get('isp') if geolocation else None,
        latitude=geolocation.get('latitude') if geolocation else None,
        longitude=geolocation.get('longitude') if geolocation else None,
        location_source=geolocation.get('location_source', 'ip') if geolocation else None,
        is_new_device=is_new_device,
        is_suspicious=False,
        is_vpn=geolocation.get('is_vpn', False) if geolocation else False,
        is_proxy=geolocation.get('is_proxy', False) if geolocation else False,
    )
    db.session.add(new_session)
    db.session.flush()
    
    return new_session, detected_device, geolocation, is_new_device, user_sessions, trust_reason


def trigger_new_device_login_email_async(app, user, new_session, detected_device, geolocation, is_new_device, user_sessions, incoming_ip):
    """
    Sends the new device login email in a thread-safe background task.
    """
    import threading
    from backend.services.email_service import send_new_device_login_email
    from backend.services.geolocation_service import format_location_display
    from backend.models.user import UserSession
    from backend.extensions import db

    app_ctx = app._get_current_object()
    
    # Extract primitive values from models to avoid detached instance issues in background thread
    user_email = user.email
    user_name = user.full_name or user.username
    user_id_val = user.id
    session_id_val = new_session.id
    detailed_device_name = new_session.device_name
    client_type = new_session.client_type
    user_sessions_count = len(user_sessions)
    
    logger.info(f"📧 [EMAIL BACKGROUND] Preparing background email task for User ID: {user_id_val}, Email: {user_email}, Device: {detailed_device_name}")

    def send_device_notification():
        with app_ctx.app_context():
            try:
                logger.info(f"📧 [EMAIL BACKGROUND] Background thread started for User ID: {user_id_val}")
                
                from backend.models.user import User
                fresh_user = db.session.get(User, user_id_val)
                if not fresh_user:
                    logger.error(f"❌ [EMAIL BACKGROUND] User not found during email notification: {user_id_val}")
                    return
                
                logger.info(f"📧 [EMAIL BACKGROUND] User email_notifications_enabled: {fresh_user.email_notifications_enabled}")
                
                success = send_new_device_login_email(
                    user_email=user_email,
                    user_name=user_name,
                    user_id=user_id_val,
                    device_name=detailed_device_name,
                    client_type=client_type,
                    ip_address=incoming_ip,
                    location=format_location_display(geolocation),
                    device_info=detected_device,
                    geolocation=geolocation,
                    is_new_device=is_new_device,
                    previous_sessions_count=user_sessions_count
                )
                
                if success:
                    db.session.query(UserSession).filter_by(id=session_id_val).update({
                        "email_notification_sent": True
                    })
                    db.session.commit()
                    logger.info(f"✅ [EMAIL BACKGROUND] Successfully updated UserSession {session_id_val} email_notification_sent to True")
                else:
                    logger.warning(f"⚠️ [EMAIL BACKGROUND] Email sending returned False for User ID: {user_id_val}")
            except Exception as e:
                logger.error(f"❌ [EMAIL BACKGROUND] Device notification email hatası: {e}")
                import traceback
                logger.error(traceback.format_exc())

    thread = threading.Thread(target=send_device_notification, daemon=True)
    thread.start()
    logger.info(f"📧 [EMAIL BACKGROUND] Background thread spawned successfully")


auth_bp = Blueprint('auth_bp', __name__, url_prefix='/api')


def require_turnstile_verification(data, action_name):
    turnstile_token = data.get('turnstile_token') if data else None
    if not turnstile_token:
        return jsonify({"message": "Güvenlik doğrulaması gerekli"}), 400

    turnstile_result = verify_turnstile_token(turnstile_token, request.remote_addr)
    if not turnstile_result.get('success'):
        logger.warning(f"❌ Turnstile verification failed for {action_name} - IP: {request.remote_addr}")
        return jsonify({"message": "Güvenlik doğrulaması başarısız"}), 400

    return None


@auth_bp.route("/debug-token-check", methods=["GET"])
def debug_token_check():
    """Debug endpoint to check token generation and verification consistency"""
    from backend.extensions import generate_token, decode_token
    import jwt
    
    # 1. Generate Token
    user_id = 999
    try:
        token = generate_token(user_id, token_type='verification', expires_in=600)
    except Exception as e:
        return jsonify({"error": f"Token generation failed: {str(e)}"}), 500
    
    # 2. Get Config Key
    config_key = current_app.config.get('SECRET_KEY')
    key_info = {
        "len": len(config_key) if config_key else 0,
        "prefix": config_key[:5] if config_key else "None",
        "suffix": config_key[-5:] if config_key else "None"
    }
    
    # 3. Try to Decode
    result = {
        "success": False, 
        "error": None, 
        "generated_token": token, 
        "key_info": key_info,
        "decoded": None
    }
    
    try:
        decoded = decode_token(token)
        result["success"] = True
        result["decoded"] = decoded
    except Exception as e:
        result["error"] = str(e)
        result["error_type"] = type(e).__name__
        
    return jsonify(result), 200


def generate_verification_code() -> str:
    """6 haneli doğrulama kodu oluştur"""
    return str(secrets.randbelow(900000) + 100000)


# Gönderilen e-posta "24 saat geçerlidir" der; tahmin denemeleri ayrıca sınırlıdır
VERIFICATION_CODE_MINUTES = 24 * 60
# Art arda isteklerde aynı kod gider; kullanıcı hangi e-postayı açarsa açsın kod çalışır
VERIFICATION_REUSE_MINUTES = 60
VERIFICATION_MAX_ATTEMPTS = 5


def _is_local_origin(origin: str) -> bool:
    """Yalnızca geliştirme sunucusu; 'localhost.baska-site.com' gibi adresler sayılmaz"""
    try:
        return urlparse(origin or '').hostname in ('localhost', '127.0.0.1')
    except ValueError:
        return False


def _user_by_email(email: str):
    """Hesabı e-postasıyla bulur; büyük/küçük harf farkı önemsizdir"""
    clean = str(email).strip()
    return (User.query.filter_by(email=clean).first()
            or User.query.filter(db.func.lower(User.email) == clean.lower()).first())


def _verification_rows(email: str, kind: str = 'email_verify'):
    from backend.models.user import TemporaryCode
    return TemporaryCode.query.filter_by(identifier=email.strip().lower(), type=kind)


def store_verification_code(email: str, code: str) -> None:
    """Doğrulama kodunu veritabanına kaydet; sunucu yeniden başlasa da geçerli kalır"""
    from backend.models.user import TemporaryCode
    _clear_verification_code(email)
    db.session.add(TemporaryCode(
        identifier=email.strip().lower(),
        code=code,
        type='email_verify',
        expires_at=datetime.utcnow() + timedelta(minutes=VERIFICATION_CODE_MINUTES),
    ))
    db.session.commit()
    logger.info(f'[VERIFY] Doğrulama kodu oluşturuldu - Email: {email}, Süre: {VERIFICATION_CODE_MINUTES} dakika')


def issue_verification_code(email: str) -> str:
    """Yakında gönderilmiş geçerli kodu, yoksa yeni üretilen kodu döndürür"""
    from backend.models.user import TemporaryCode
    fresh_until = datetime.utcnow() + timedelta(minutes=VERIFICATION_CODE_MINUTES - VERIFICATION_REUSE_MINUTES)
    current = _verification_rows(email).order_by(TemporaryCode.id.desc()).first()
    if current and current.expires_at > fresh_until:
        return current.code
    code = generate_verification_code()
    store_verification_code(email, code)
    return code


def _clear_verification_code(email: str) -> None:
    _verification_rows(email).delete()
    _verification_rows(email, 'email_verify_fail').delete()


def verify_email_code(email: str, code: str) -> tuple:
    """
    Email doğrulama kodunu kontrol et
    Returns: (is_valid: bool, user_id: int or None, message: str)
    """
    from backend.models.user import TemporaryCode
    cached = _verification_rows(email).order_by(TemporaryCode.id.desc()).first()

    if not cached:
        logger.warning(f'[VERIFY] Kod bulunamadı - Email: {email}')
        return False, None, "Doğrulama kodu bulunamadı. Lütfen yeniden kod isteyin."

    if cached.is_expired():
        _clear_verification_code(email)
        db.session.commit()
        logger.warning(f'[VERIFY] Kod süresi dolmuş - Email: {email}')
        return False, None, "Doğrulama kodunun süresi dolmuş. Lütfen yeni kod isteyin."

    if not hmac.compare_digest(cached.code.encode(), str(code).strip().encode()):
        logger.warning(f'[VERIFY] Kod yanlış - Email: {email}')
        if _verification_rows(email, 'email_verify_fail').count() + 1 >= VERIFICATION_MAX_ATTEMPTS:
            _clear_verification_code(email)
            db.session.commit()
            return False, None, "Çok fazla hatalı deneme. Lütfen yeni kod isteyin."
        db.session.add(TemporaryCode(
            identifier=cached.identifier, code='-', type='email_verify_fail', expires_at=cached.expires_at
        ))
        db.session.commit()
        return False, None, "Doğrulama kodu hatalı."

    # Başarılı - kodu sil
    _clear_verification_code(email)
    db.session.commit()
    logger.info(f'[VERIFY] Kod doğrulandı - Email: {email}')
    return True, None, "Doğrulama başarılı!"



@auth_bp.route("/auth/university-suggestions", methods=["GET"])
def get_university_suggestions():
    """Üniversite, fakülte ve bölüm önerileri sunar"""
    query = request.args.get('q', '').lower()
    type = request.args.get('type', 'university') # university, faculty, department
    
    # Statik temel veriler (Geliştirilebilir veya DB'den çekilebilir)
    UNIVERSITIES = [
        "Ankara Üniversitesi", "İstanbul Üniversitesi", "Marmara Üniversitesi",
        "Hacettepe Üniversitesi", "Gazi Üniversitesi", "Boğaziçi Üniversitesi",
        "Ortadoğu Teknik Üniversitesi", "İhsan Doğramacı Bilkent Üniversitesi",
        "Ege Üniversitesi", "Dokuz Eylül Üniversitesi", "Selçuk Üniversitesi",
        "Erciyes Üniversitesi", "Atatürk Üniversitesi", "Uludağ Üniversitesi",
        "Sakarya Üniversitesi", "Kocaeli Üniversitesi", "Akdeniz Üniversitesi",
        "Çukurova Üniversitesi", "Karadeniz Teknik Üniversitesi", "Yıldız Teknik Üniversitesi"
    ]
    
    FACULTIES = [
        "İlahiyat Fakültesi", "İslami İlimler Fakültesi", "Mühendislik Fakültesi",
        "Tıp Fakültesi", "Hukuk Fakültesi", "Fen Edebiyat Fakültesi",
        "İktisadi ve İdari Bilimler Fakültesi", "Eğitim Fakültesi",
        "Güzel Sanatlar Fakültesi", "İletişim Fakültesi"
    ]
    
    DEPARTMENTS = [
        "Din Kültürü ve Ahlak Bilgisi Eğitimi", "İlahiyat", "İslami İlimler",
        "Bilgisayar Mühendisliği", "Yazılım Mühendisliği", "Hukuk",
        "Psikoloji", "Sosyoloji", "Tarih", "Türk Dili ve Edebiyatı"
    ]
    
    source = UNIVERSITIES if type == 'university' else FACULTIES if type == 'faculty' else DEPARTMENTS
    
    if not query:
        return jsonify(source[:10])
        
    suggestions = [item for item in source if query in item.lower()]
    return jsonify(suggestions[:10])


@auth_bp.route("/register", methods=["POST"])
@auth_bp.route("/auth/register", methods=["POST"])
@limiter.limit("60 per day; 20 per hour")  # IP başına: kampüs ağını paylaşan öğrenciler birbirini engellemesin
def register():
    """
    Yeni kullanıcı kaydı
    Required: username, email, password
    Optional: firstName, lastName, university, faculty, department, studentNo, classYear
    """
    try:
        data = request.get_json()
        
        # 0. Cloudflare Turnstile Verification
        turnstile_error = require_turnstile_verification(data, "registration")
        if turnstile_error:
            return turnstile_error

        # 1. IP Bazlı Limit (Günlük 5 kayıt)
        from backend.extensions import limiter
        # Flask-Limiter decorator'ı dinamik olarak çağıramayız, 
        # ama limiter.limit() ile manuel kontrol edilebilir veya decorator olarak eklenir.
        # Burada @limiter.limit("5 per day") decorator'ını fonksiyonun üzerine ekleyeceğiz.
        
        # 2. Honeypot Kontrolü (Bot Tespiti)
        # 'phone' veya 'address' gibi görünmez bir alan doldurulmuşsa bot olarak işaretle
        if data.get('address') or data.get('website'):
            logger.warning(f"🤖 Bot detected via Honeypot - IP: {request.remote_addr}")
            return jsonify({"message": "Güvenlik gerekçesiyle işleminiz reddedildi."}), 400

        # Zorunlu alanları kontrol et
        if not data or not all(k in data for k in ["username", "email", "password"]):
            return jsonify({"message": "Eksik bilgi: username, email ve password gerekli"}), 400

        # 3. Yasaklı E-posta ve Domain Kontrolü
        from backend.models.user import BannedEmail
        email = data["email"].strip().lower()
        domain = email.split('@')[-1] if '@' in email else ""
        
        is_banned_email = BannedEmail.query.filter(
            (BannedEmail.email_or_domain == email) | 
            ((BannedEmail.email_or_domain == domain) & (BannedEmail.is_domain == True))
        ).first()
        
        if is_banned_email:
            logger.warning(f"🚫 Yasaklı e-posta/domain kayıt denemesi: {email}")
            return jsonify({"message": "Bu e-posta adresi veya alan adı yasaklanmıştır."}), 403

        # 4. Disposable (Geçici) E-posta Kontrolü
        DISPOSABLE_DOMAINS = [
            'mailinator.com', 'yopmail.com', 'tempmail.com', 'guerrillamail.com',
            '10minutemail.com', 'temp-mail.org', 'sharklasers.com', 'dispostable.com'
        ]
        if domain in DISPOSABLE_DOMAINS:
            logger.warning(f"🛑 Geçici e-posta ile kayıt engellendi: {email}")
            return jsonify({"message": "Geçici e-posta servisleri ile kayıt yapılamaz. Lütfen kurumsal veya kişisel e-posta kullanın."}), 400

        # Email formatı kontrolü
        if '@' not in data["email"]:
            logger.warning("❌ [REGISTER] Geçersiz email formatı")
            return jsonify({"message": "Geçersiz email formatı"}), 400

        # Kullanıcı adı kontrolü (minimum 5 karakter ve unicode kontrolü)
        username = data["username"].strip()
        if len(username) < 5:
            logger.warning("❌ [REGISTER] Kullanıcı adı çok kısa")
            return jsonify({"message": "Kullanıcı adı en az 5 karakter olmalı"}), 400
        
        # Unicode kontrolü - sadece ASCII karakterlere izin ver (a-z, A-Z, 0-9, _)
        if not re.match(r'^[a-zA-Z0-9_]+$', username):
            logger.warning("❌ [REGISTER] Kullanıcı adı geçersiz karakter içeriyor")
            return jsonify({"message": "Kullanıcı adı sadece harf, rakam ve alt çizgi (_) içerebilir"}), 400

        # Şifre güvenlik kontrolü
        password = data.get("password", "")
        if len(password) < 8:
            logger.warning("❌ [REGISTER] Şifre çok kısa")
            return jsonify({"message": "Şifre en az 8 karakter olmalıdır"}), 400
        if len(password) > 40:
            logger.warning("❌ [REGISTER] Şifre çok uzun")
            return jsonify({"message": "Şifre en fazla 40 karakter olabilir"}), 400
        if not is_strong_password(password):
            logger.warning("❌ [REGISTER] Şifre gereksinimleri karşılamıyor")
            return jsonify({"message": "Şifre en az 8 karakter olmalı, büyük harf, küçük harf ve rakam içermelidir"}), 400

        logger.info(f"🔍 [REGISTER] Kullanıcı kontrolü yapılıyor...")
        # Kullanıcı adı, email veya öğrenci numarası kontrolü
        student_no = data.get("studentNo")
        filter_cond = (User.username == data["username"]) | (User.email == data["email"])
        if student_no:
            filter_cond |= (User.student_no == student_no)
            
        existing_user = User.query.filter(filter_cond).first()
        
        if existing_user:
            if existing_user.username == data["username"]:
                logger.warning(f"❌ [REGISTER] Kullanıcı adı zaten alınmış: {data['username']}")
                return jsonify({"message": "Bu kullanıcı adı zaten alınmış"}), 409
            elif existing_user.email == data["email"]:
                logger.warning(f"❌ [REGISTER] Email zaten kayıtlı: {data['email']}")
                return jsonify({"message": "Bu e-posta adresi zaten kayıtlı"}), 409
            elif student_no and existing_user.student_no == student_no:
                logger.warning(f"❌ [REGISTER] Öğrenci numarası zaten kayıtlı: {student_no}")
                return jsonify({"message": "Bu öğrenci numarası zaten kayıtlı"}), 409

        logger.info(f"✅ [REGISTER] Kullanıcı adı, email ve öğrenci numarası müsait")

        # İsim bilgilerini parse et (name varsa first_name ve last_name'e böl)
        full_name = data.get("name") or ""
        name_parts = full_name.strip().split() if full_name else []
        first_name = data.get("firstName") or (name_parts[0] if name_parts else None)
        last_name = data.get("lastName") or (" ".join(name_parts[1:]) if len(name_parts) > 1 else None)
        
        # Yeni kullanıcı oluştur
        custom_color = data.get("profileImageColor") or data.get("profile_image_color")
        # Varsayılan renklerden biri değilse ve hex kodu ise kabul et
        
        new_user = User(
            username=data["username"],
            email=data["email"],
            first_name=first_name,
            last_name=last_name,
            university=data.get("university"),
            faculty=data.get("faculty"),
            department=data.get("department"),
            student_no=data.get("studentNo") or data.get("student_no"),
            class_year=data.get("classYear") or data.get("class_year"),
            birth_date=data.get("birth_date") or data.get("birthDate"),
            graduation_status=data.get("graduation_status") or data.get("graduationStatus"),
            gender=data.get("gender"),
            profile_image_color=custom_color,
            registration_source=request.headers.get('X-App-Client', 'Unknown'),
            registration_ua=request.headers.get('User-Agent', '')[:255],
            registration_ip=resolve_client_ip(request)
        )
        new_user.set_password(data["password"])
        
        # Google ile yönlendirilmişse Google ID ve profil resmini ata
        google_id = data.get("googleId") or data.get("google_id")
        if google_id:
            new_user.google_id = google_id
        profile_img = data.get("profileImage") or data.get("profile_image") or data.get("picture")
        if profile_img:
            new_user.profile_image = profile_img
        
        # ✅ FIX: join_date kaldırıldı, created_at otomatik atanıyor
        # created_at zaten datetime.utcnow default değerine sahip
        
        db.session.add(new_user)
        db.session.flush()  # ID'yi al

        # UserStats oluştur
        new_stats = UserStats(user_id=new_user.id)
        db.session.add(new_stats)
        
        # Quran API Puanları: İlk kayıt için 100 puan ve rozet
        award_quran_points(new_user, 100, db)
        award_badge(new_user, 'welcome', db)
        
        # İlk 100 kullanıcı kontrolü (Early Bird)
        user_count = User.query.count()
        if user_count <= 100:
            award_badge(new_user, 'early_bird', db)
            
        db.session.commit()

        # Verification code oluştur ve email gönder
        try:
            verification_code = issue_verification_code(new_user.email)
            
            logger.info(f"📧 [REGISTER] Verification code oluşturuldu (email: {new_user.email})")
            
            # Email'de kodu gönder
            email_result = send_verification_email(new_user.email, verification_code)
            if email_result:
                logger.info(f"✅ [REGISTER] Verification code email başarıyla gönderildi: {new_user.email}")
            else:
                logger.error(f"❌ [REGISTER] Verification code email GÖNDERİLEMEDİ: {new_user.email}")
        except Exception as e:
            logger.error(f"❌ [REGISTER] Verification email hatası: {new_user.email}")
            logger.error(f"   --> Error: {str(e)}")

        logger.info(f"✅ [REGISTER] Yeni kullanıcı kaydedildi: {new_user.username} (ID: {new_user.id})")
        return jsonify({
            "message": "Kayıt başarılı! E-postanıza gönderilen doğrulama kodunu girin.",
            "userId": new_user.id,
            "username": new_user.username,
            "email": new_user.email,
            "requiresVerification": True
        }), 201
        
    except Exception as e:
        db.session.rollback()
        import traceback
        try:
            from backend.utils.logger import format_error_box
        except ImportError:
            from utils.logger import format_error_box
        err_box = format_error_box("Kayıt Hatası (Register Error)", e, request_obj=request, tb_str=traceback.format_exc())
        logger.error(f"\n{err_box}")
        return jsonify({"message": "Kayıt sırasında hata oluştu", "error": str(e)}), 500


@auth_bp.route("/login", methods=["POST"])
@auth_bp.route("/auth/login", methods=["POST"])
@auth_limit
def login():
    """
    Kullanıcı girişi
    Body: { email, password }
    Returns: { token, user }
    """
    try:
        data = request.get_json()
        logger.info("="*80)
        logger.info("🔐 [LOGIN] İstek alındı")
        
        # 0. Cloudflare Turnstile Verification
        turnstile_error = require_turnstile_verification(data, "login")
        if turnstile_error:
            return turnstile_error

        logger.info(f"📧 Email/Username: {data.get('email') if data else 'YOK'}")
        logger.info(f"🔑 Password: {'***' if data and data.get('password') else 'YOK'}")
        
        if not data or not data.get("email") or not data.get("password"):
            logger.warning("❌ [LOGIN] Eksik bilgi - Email veya şifre yok")
            return jsonify({"message": "Email ve şifre gerekli"}), 400
        
        email_or_username = data.get("email").strip().lower()
        password = data.get("password")
        
        logger.info(f"🔍 [LOGIN] Kullanıcı aranıyor: {email_or_username}")
        
        # Kullanıcıyı bul (email veya username ile)
        user = User.query.filter(
            (User.email == email_or_username) | (User.username == email_or_username)
        ).first()

        if not user:
            logger.warning(f"❌ [LOGIN] Kullanıcı bulunamadı: {email_or_username}")
            return jsonify({"message": "Hatalı e-posta veya şifre"}), 401
        
        logger.info(f"✅ [LOGIN] Kullanıcı bulundu: {user.username} (ID: {user.id})")
        logger.info(f"🔐 [LOGIN] Şifre kontrol ediliyor...")
        
        if not user.check_password(password):
            logger.warning(f"❌ [LOGIN] Şifre hatalı - User: {user.username}")
            return jsonify({"message": "Hatalı e-posta veya şifre"}), 401
        
        logger.info(f"✅ [LOGIN] Şifre doğru")
        
        # Hesap aktif mi kontrolü
        if not user.is_active:
            logger.warning(f"❌ [LOGIN] Hesap devre dışı - User: {user.username}")
            return jsonify({"message": "Hesabınız devre dışı bırakılmış. Lütfen yönetici ile iletişime geçin."}), 403
        
        logger.info(f"✅ [LOGIN] Hesap aktif")
        
        # Email doğrulama kontrolü
        if not user.is_verified:
            logger.warning(f"⚠️ [LOGIN] Email doğrulanmamış - User: {user.username}. Yeni kod gönderiliyor...")
            
            # Yeni doğrulama kodu üret ve gönder
            try:
                verification_code = issue_verification_code(user.email)
                send_verification_email(user.email, verification_code)
                logger.info(f"✅ [LOGIN] Yeni doğrulama kodu gönderildi: {user.email}")
            except Exception as e:
                logger.error(f"❌ [LOGIN] Doğrulama kodu gönderilemedi: {str(e)}")

            return jsonify({
                "message": "Lütfen önce e-postanızı doğrulayın. Yeni bir doğrulama kodu gönderildi.",
                "requiresVerification": True,
                "emailNotVerified": True,
                # Kullanıcı adıyla giriş yapıldıysa istemci kodu hangi adrese soracağını buradan bilir
                "email": user.email
            }), 403
        
        logger.info(f"✅ [LOGIN] Email doğrulanmış")

        incoming_ip = request.headers.get('X-Forwarded-For', request.remote_addr or '127.0.0.1').split(',')[0].strip()

        # 2FA kontrolü
        user_agent = request.headers.get('User-Agent', '')
        is_mobile_app = any(k in user_agent for k in ['Expo', 'okhttp', 'Darwin', 'CFNetwork', 'React-Native'])

        if user.is_2fa_enabled:
            logger.info(f"🔐 [LOGIN] 2FA aktif - User: {user.username}")

            # Push 2FA öncelikli mi? (Mobilde atla ve geçerli push token + son 24 saatte aktif mobil oturum varsa)
            from backend.models.user import UserSession
            
            cutoff_time = datetime.utcnow() - timedelta(hours=24)
            active_mobile_sessions = UserSession.query.filter(
                UserSession.user_id == user.id,
                UserSession.client_type == 'mobile',
                UserSession.is_active == True,
                UserSession.last_active_at >= cutoff_time
            ).first()

            if user.two_fa_method == 'push' and not is_mobile_app and user.push_token and user.push_token.startswith('ExponentPushToken') and active_mobile_sessions:
                logger.info(f"📱 [LOGIN] Push 2FA aktif - Bildirim gönderiliyor...")

                from backend.models.user import PushApprovalRequest
                import secrets
                import json

                request_id = secrets.token_urlsafe(32)
                request_device_info = data.get('device_info', {}) if isinstance(data.get('device_info', {}), dict) else {}
                device_name = (
                    data.get('device_name')
                    or request_device_info.get('device_name')
                    or request_device_info.get('browser')
                    or 'Bilinmeyen Cihaz'
                )
                location_value = data.get('location') or request_device_info.get('location') or ''
                if not location_value and data.get('latitude') is not None and data.get('longitude') is not None:
                    location_value = f"{data.get('latitude')},{data.get('longitude')}"

                device_info_json = json.dumps({
                    'browser': device_name,
                    'ip': incoming_ip,
                    'location': location_value,
                    'device_name': device_name,
                    'time': datetime.utcnow().isoformat()
                })

                push_req = PushApprovalRequest(
                    request_id=request_id,
                    user_id=user.id,
                    status='pending',
                    device_info=device_info_json,
                    web_ip=incoming_ip,
                    expires_at=datetime.utcnow() + timedelta(minutes=3)
                )
                db.session.add(push_req)
                db.session.commit()

                # Mobilde aktif giriş kontrolü
                if not user.push_token or not user.push_token.startswith('ExponentPushToken'):
                    logger.warning(f"⚠️ [PUSH 2FA] Kullanıcının mobilde aktif girişi yok (push_token yok)")
                    # Geçici session token oluştur (push onay beklemesi için)
                    pending_token = generate_token(user.id, token_type='push_2fa_pending', expires_in=180)
                    return jsonify({
                        "message": "Mobil uygulamanıza giriş yapın, ardından tekrar deneyin",
                        "requireMobileLogin": True,
                        "requirePush2FA": True,
                        "require2FA": True,
                        "pendingToken": pending_token,
                        "requestId": request_id,
                        "redirectUrl": "/verify-2fa"
                    }), 200

                # Tüm kayıtlı kullanıcının cihazlarına Push bildirimi gönder
                try:
                    from backend.services.notification_service import send_push_notification
                    _location_str = location_value or incoming_ip
                    _body_str = f"Cihaz: {device_name or 'Tarayıcı'}\nIP: {incoming_ip or 'Bilinmiyor'}"
                    if _location_str:
                        _body_str += f"\nKonum: {_location_str}"
                    _push_result = send_push_notification(
                        user_id=user.id,
                        title="🔐 Giriş Onayı — Onaylamak için dokunun",
                        body=_body_str,
                        data={
                            "type": "push_2fa",
                            "request_id": request_id,
                            "browser": device_name or "Tarayıcı",
                            "device_name": device_name or "Tarayıcı",
                            "ip": incoming_ip,
                            "location": _location_str,
                            "title": "🔐 Giriş Onayı — Onaylamak için dokunun",
                            "body": _body_str
                        },
                        options={
                            "priority": "high",
                            "channelId": "security"
                        }
                    )
                    if not _push_result.get('success'):
                        logger.warning(f"⚠️ [PUSH 2FA] Push gönderim sonucu hata: {_push_result}")
                except Exception as _fallback_err:
                    logger.warning(f"⚠️ [PUSH 2FA] Fallback push gönderilemedi: {_fallback_err}")

                # Geçici session token oluştur (push onay beklemesi için)
                pending_token = generate_token(user.id, token_type='push_2fa_pending', expires_in=180)

                logger.info(f"✅ [LOGIN] Push 2FA isteği oluşturuldu - RequestID: {request_id}")
                return jsonify({
                    "message": "Mobil uygulamanıza bildirim gönderildi",
                    "requirePush2FA": True,
                    "require2FA": True,
                    "pendingToken": pending_token,
                    "requestId": request_id,
                    "redirectUrl": "/verify-2fa"
                }), 200

            # Normal e-posta 2FA kodu
            logger.info(f"🔐 [LOGIN] E-posta 2FA kodu gönderiliyor...")
            result = initiate_2fa(
                user.id,
                user.email,
                user.full_name or user.username
            )

            if result['success']:
                pending_token = generate_token(user.id, token_type='2fa_pending', expires_in=300)
                logger.info(f"✅ [LOGIN] 2FA kodu gönderildi - Pending token oluşturuldu")
                return jsonify({
                    "message": result.get('message', "Doğrulama kodu gönderildi"),
                    "require2FA": True,
                    "pendingToken": pending_token,
                    "twoFaMethod": result.get('twoFaMethod') or user.two_fa_method or 'email',
                    "redirectUrl": "/verify-2fa"
                }), 200
            else:
                logger.error(f"❌ [LOGIN] 2FA kodu gönderilemedi")
                return jsonify({
                    "message": "Kod gönderilemedi. Lütfen tekrar deneyin."
                }), 500
        
        # 2FA kapalı ise direkt giriş
        logger.info(f"✅ [LOGIN] 2FA kapalı - Direkt giriş yapılıyor")
        
        # --- OTURUM YÖNETİMİ (SESSION MANAGEMENT) ---
        from backend.models.user import UserSession
        
        # İstekten cihaz bilgilerini al
        device_info = data.get('device_info', {})
        client_type = device_info.get('client_type', 'web')
        force_login = data.get('force', False)
        incoming_ip = resolve_client_ip(request)
        
        # User-Agent'tan client_type doğrulaması (güvenlik ağı)
        ua = request.headers.get('User-Agent', '')
        is_mobile_ua = any(k in ua for k in ['Expo', 'okhttp', 'Darwin', 'CFNetwork', 'React-Native'])
        if is_mobile_ua:
            client_type = 'mobile'
        elif client_type == 'mobile' and ('Mozilla/' in ua or 'Chrome/' in ua or 'Safari/' in ua):
            # Frontend mobile demiş ama User-Agent tarayıcı — web olarak düzelt
            client_type = 'web'
        
        # Web oturumları için device_name'i UA'dan oluştur (frontend göndermemişse)
        if client_type == 'web' and not device_info.get('device_name'):
            device_info['device_name'] = ua[:200] if ua else 'Web Tarayıcı'
        
        # Sadece 'mobile' (uygulama) girişleri için cihaz limiti kontrolü
        if client_type == 'mobile':
            # Cihaz ID'sini al
            incoming_device_id = device_info.get('device_id')
            incoming_device_name = (device_info.get('device_name') or '').strip().lower()
            
            # Kullanıcının aktif mobil oturumlarını bul
            active_mobile_sessions = UserSession.query.filter_by(
                user_id=user.id, 
                client_type='mobile',
                is_active=True
            ).all()
            
            # Cihaz limiti kontrolü (0 = sınırsız)
            device_limit = user.device_limit or 5
            current_device_count = len(active_mobile_sessions)
            
            # AYNI CİHAZ MI KONTROL ET (device_id veya name+ip eşleşmesi)
            same_by_device_id = bool(incoming_device_id) and any(
                s.device_id == incoming_device_id for s in active_mobile_sessions if s.device_id
            )
            same_by_name_and_ip = bool(incoming_device_name and incoming_ip) and any(
                ((s.device_name or '').strip().lower() == incoming_device_name) and
                (s.ip_address == incoming_ip)
                for s in active_mobile_sessions
            )
            is_same_device = same_by_device_id or same_by_name_and_ip
            
            # Aynı cihazdan giriş - oturumu yeniden kullan
            if is_same_device and not force_login:
                reusable_session = None
                if incoming_device_id:
                    reusable_session = next(
                        (s for s in active_mobile_sessions if s.device_id == incoming_device_id), None
                    )
                if not reusable_session and incoming_device_name and incoming_ip:
                    reusable_session = next(
                        (s for s in active_mobile_sessions
                         if ((s.device_name or '').strip().lower() == incoming_device_name)
                         and (s.ip_address == incoming_ip)), None
                    )
                
                if reusable_session:
                    # Oturum bilgilerini güncelle
                    reusable_session.ip_address = incoming_ip
                    reusable_session.last_active_at = datetime.utcnow()
                    
                    # Cihaz ve konum bilgilerini tespit et
                    from backend.services.device_detection_service import DeviceDetector, get_device_name
                    from backend.services.geolocation_service import GeolocationService, format_location_display
                    
                    user_agent = request.headers.get('User-Agent', '')
                    detected_device = DeviceDetector.get_device_info(user_agent, device_info)
                    geolocation = GeolocationService.get_location_from_ip(incoming_ip)
                    detailed_device_name = get_device_name(detected_device)
                    
                    reusable_session.device_name = detailed_device_name
                    reusable_session.location = format_location_display(geolocation)
                    
                    # Bu oturum dışındaki eski mobil oturumları temizle (aynı cihazda çoklu oturum önlenir)
                    for session in active_mobile_sessions:
                        if session.id != reusable_session.id:
                            session.is_active = False
                    
                    user.last_login_date = datetime.utcnow()
                    db.session.commit()
                    
                    token = generate_token(user.id, token_type='auth', expires_in=86400, session_id=reusable_session.id)
                    
                    logger.info(f"🔄 [LOGIN] Aynı cihaz — oturum yeniden kullanıldı (Session ID: {reusable_session.id}) - User: {user.username}")
                    
                    # ===== CİHAZ GİRİŞ EMAIL GÖNDER (ARKA PLANDA) =====
                    trigger_new_device_login_email_async(
                        current_app, user, reusable_session, detected_device, geolocation, False, active_mobile_sessions, incoming_ip
                    )
                    
                    return jsonify({
                        "message": "Giriş başarılı",
                        "token": token,
                        "session_id": reusable_session.id,
                        "user": user.to_dict(include_private=True)
                    }), 200
            
            # Farklı cihazdan giriş - limit kontrolü
            if not force_login and device_limit > 0 and current_device_count >= device_limit:
                # Limit aşıldı, kullanıcıya mevcut cihazları göster
                logger.info(f"⚠️ [LOGIN] Cihaz limiti aşıldı - User: {user.username}, Limit: {device_limit}, Mevcut: {current_device_count}")
                return jsonify({
                    "message": f"Maksimum {device_limit} cihazda aynı anda oturum açabilirsiniz. Yeni cihazdan giriş yapmak için eski cihazlardan birini çıkarmanız gerekiyor.",
                    "error_code": "DEVICE_LIMIT_EXCEEDED",
                    "device_limit": device_limit,
                    "active_devices_count": current_device_count,
                    "active_sessions": [s.to_dict() for s in active_mobile_sessions],
                    "requires_device_management": True
                }), 409
            
            # force_login ile gelindi veya limit yok/uygun - eski oturumları kapat (FIFO: en eski kapanır)
            if force_login and active_mobile_sessions:
                # Eğer limit varsa ve aşılacaksa, en eski oturumları kapat
                if device_limit > 0 and current_device_count >= device_limit:
                    # Sırala: en eski last_active_at olanları kapat
                    sorted_sessions = sorted(active_mobile_sessions, key=lambda s: s.last_active_at or s.created_at)
                    # Kaç tane kapatılacak?
                    to_close_count = current_device_count - device_limit + 1  # Yeni giriş için yer aç
                    sessions_to_close = sorted_sessions[:to_close_count]
                    
                    logger.info(f"🔄 [LOGIN] Force login - {len(sessions_to_close)} eski cihaz kapatılıyor - User: {user.username}")
                    for session in sessions_to_close:
                        session.is_active = False
                    db.session.commit()
                
        # ===== CİHAZ VE KONUM BİLGİSİ TOPLAMA VE OTURUM OLUŞTURMA =====
        user_agent = request.headers.get('User-Agent', '')
        new_session, detected_device, geolocation, is_new_device, user_sessions, trust_reason = create_user_session(
            user.id, device_info, incoming_ip, user_agent
        )
        detailed_device_name = new_session.device_name
        
        logger.info(f"🔍 [DEVICE] Detected: {detailed_device_name}")
        from backend.services.geolocation_service import format_location_display
        logger.info(f"📍 [GEOLOC] {format_location_display(geolocation)}")
        logger.info(f"🏷️  [TRUST] New device: {is_new_device} - {trust_reason}")
        
        # Son giriş bilgilerini güncelle
        last_login = user.last_login_date
        now = datetime.utcnow()
        user.last_login_date = now
        user.last_login_ua = user_agent[:255]
        user.last_login_ip = incoming_ip
        
        # Günlük giriş puanı (Eğer bugün ilk girişi ise 10 puan)
        if not last_login or last_login.date() < now.date():
            award_quran_points(user, 10, db)
            
        db.session.commit() # new_session.id'yi almak için commit gerekli
        logger.info(f"📅 [LOGIN] Son giriş tarihi güncellendi ve yeni oturum oluşturuldu (Session ID: {new_session.id})")
        
        # Auth token oluştur (24 saat geçerli) ve yeni session_id'yi ekle
        token = generate_token(user.id, token_type='auth', expires_in=86400, session_id=new_session.id)
        logger.info(f"🎫 [LOGIN] Token oluşturuldu ({len(token)} karakter)")
        
        # ===== YENİ CİHAZ TARAMASI EMAIL GÖNDER (ARKA PLANDA) =====
        trigger_new_device_login_email_async(
            current_app, user, new_session, detected_device, geolocation, is_new_device, user_sessions, incoming_ip
        )
        
        logger.info(f"✅ [LOGIN] Başarılı - User: {user.username}")
        logger.info("="*80)
        
        return jsonify({
            "message": "Giriş başarılı",
            "token": token,
            "session_id": new_session.id,
            "user": user.to_dict(include_private=True)
        }), 200
        
    except Exception as e:
        logger.error("="*80)
        logger.error(f"❌ [LOGIN ERROR]")
        logger.error(f"💬 Error: {str(e)}")
        import traceback
        logger.error(f"📚 Traceback:\n{traceback.format_exc()}")
        logger.error("="*80)
        return jsonify({"message": "Giriş sırasında hata oluştu", "error": str(e)}), 500
@auth_bp.route("/verify", methods=["POST", "GET"])
@auth_bp.route("/auth/verify", methods=["POST", "GET"])
@verify_limit
def verify():
    """
    Email doğrulama (Hem OTP hem Link için)
    POST: { "email": "user@example.com", "code": "123456" }
    GET: Link yönlendirmesi için
    """
    try:
        # POST isteği - OTP kod doğrulama
        if request.method == "POST":
            data = request.get_json() or {}
            email = data.get("email")
            code = data.get("code")
            
            if not email or not code:
                return jsonify({"message": "Email ve doğrulama kodu gerekli"}), 400
            
            # Kodu doğrula
            is_valid, user_id, message = verify_email_code(email, code)
            
            if not is_valid:
                # Kullanıcı zaten doğrulanmış mı kontrol et
                existing = _user_by_email(email)
                if existing and existing.is_verified:
                    return jsonify({"message": "Email zaten doğrulanmış", "success": False, "already_verified": True}), 400
                return jsonify({"message": message, "success": False}), 400
            
            # Kullanıcıyı bul
            if user_id:
                user = db.session.get(User, user_id)
            else:
                user = _user_by_email(email)
            
            if not user:
                return jsonify({"message": "Kullanıcı bulunamadı"}), 404
            
            if not user.is_active:
                return jsonify({"message": "Hesabınız devre dışı bırakılmış."}), 403
            
            # Doğrula
            user.is_verified = True
            
            # Oturum aç ve token üret
            device_info = data.get('device_info', {}) if isinstance(data.get('device_info', {}), dict) else {}
            incoming_ip = resolve_client_ip(request)
            user_agent = request.headers.get('User-Agent', '')
            
            new_session, detected_device, geolocation, is_new_device, user_sessions, trust_reason = create_user_session(
                user.id, device_info, incoming_ip, user_agent
            )
            
            last_login = user.last_login_date
            now = datetime.utcnow()
            user.last_login_date = now
            user.last_login_ua = user_agent[:255]
            user.last_login_ip = incoming_ip
            
            if not last_login or last_login.date() < now.date():
                award_quran_points(user, 10, db)
                
            db.session.commit()
            
            token = generate_token(user.id, token_type='auth', expires_in=86400, session_id=new_session.id)
            
            logger.info(f"✅ [VERIFY] Email doğrulandı ve oturum açıldı: {user.email}")
            return jsonify({
                "message": "Doğrulama başarılı! Giriş yapıldı.",
                "success": True,
                "token": token,
                "session_id": new_session.id,
                "user": user.to_dict(include_private=True)
            }), 200
        
        # GET isteği - E-posta linki ile doğrulama (Redirection)
        token = request.args.get("token")
        frontend_url = current_app.config.get('FRONTEND_URL', 'https://fikirogrencitoplulugu.org.tr')
        
        if not token:
            return redirect(f"{frontend_url}/login?verified=false&error=token_missing")
        
        try:
            # Token'ı decode et
            payload = jwt.decode(token, current_app.config['SECRET_KEY'], algorithms=["HS256"])
            
            # Token tipini kontrol et
            if payload.get("type") != "verification":
                logger.warning(f"❌ [VERIFY] Geçersiz token tipi: {payload.get('type')}")
                return redirect(f"{frontend_url}/login?verified=false&error=invalid_token_type")

            # Kullanıcıyı bul
            user_id_str = payload.get("sub")
            if not user_id_str:
                return redirect(f"{frontend_url}/login?verified=false&error=no_user_id")
                
            user = db.session.get(User, int(user_id_str))
            if not user:
                return redirect(f"{frontend_url}/login?verified=false&error=user_not_found")

            # Zaten doğrulanmış mı?
            already = user.is_verified
            if not already:
                user.is_verified = True
            
            # Oturum aç ve anasayfaya yönlendir
            device_info = {'client_type': 'web'}
            incoming_ip = resolve_client_ip(request)
            user_agent = request.headers.get('User-Agent', '')
            new_session, detected_device, geolocation, is_new_device, user_sessions, trust_reason = create_user_session(
                user.id, device_info, incoming_ip, user_agent
            )
            user.last_login_date = datetime.utcnow()
            db.session.commit()
            
            auth_token = generate_token(user.id, token_type='auth', expires_in=86400, session_id=new_session.id)
            logger.info(f"✅ [VERIFY] Email başarıyla doğrulandı (Link): {user.email}")
            already_param = "&already=true" if already else ""
            return redirect(f"{frontend_url}/?verified=true{already_param}&token={auth_token}")
            
        except jwt.ExpiredSignatureError:
            logger.warning("❌ [VERIFY] Doğrulama linki süresi dolmuş")
            return redirect(f"{frontend_url}/login?verified=false&error=expired")
        except jwt.InvalidTokenError as e:
            logger.warning(f"❌ [VERIFY] Geçersiz doğrulama tokenı: {str(e)}")
            return redirect(f"{frontend_url}/login?verified=false&error=invalid_token")
            
    except Exception as e:
        db.session.rollback()
        logger.error(f"❌ [VERIFY ERROR] {str(e)}")
        frontend_url = current_app.config.get('FRONTEND_URL', 'https://fikirogrencitoplulugu.org.tr')
        return redirect(f"{frontend_url}/login?verified=false&error=system_error")


@auth_bp.route("/verify-token", methods=["POST"])
@auth_bp.route("/auth/verify-token", methods=["POST"])
def verify_token_api():
    """
    JSON tabanlı token doğrulama (Frontend üzerinden)
    POST: { "token": "xxx" }
    """
    try:
        data = request.get_json() or {}
        token = data.get("token")
        
        if not token:
            return jsonify({"message": "Token gerekli", "success": False}), 400
            
        try:
            # Token'ı decode et (extensions içindeki fonksiyonu kullan)
            # Bu fonksiyon expiration ve invalid token durumlarını handle eder
            from backend.extensions import decode_token
            payload = decode_token(token)
            
            # Token tipini kontrol et
            if payload.get("type") != "verification":
                return jsonify({"message": "Geçersiz token tipi", "success": False}), 400

            # Kullanıcıyı bul
            user_id_str = payload.get("sub")
            if not user_id_str:
                return jsonify({"message": "Geçersiz token verisi", "success": False}), 400
                
            user = db.session.get(User, int(user_id_str))
            if not user:
                return jsonify({"message": "Kullanıcı bulunamadı", "success": False}), 404

            # Doğrula
            user.is_verified = True
            
            # Oturum aç ve token üret
            device_info = data.get('device_info', {}) if isinstance(data.get('device_info', {}), dict) else {}
            incoming_ip = resolve_client_ip(request)
            user_agent = request.headers.get('User-Agent', '')
            new_session, detected_device, geolocation, is_new_device, user_sessions, trust_reason = create_user_session(
                user.id, device_info, incoming_ip, user_agent
            )
            last_login = user.last_login_date
            now = datetime.utcnow()
            user.last_login_date = now
            user.last_login_ua = user_agent[:255]
            user.last_login_ip = incoming_ip
            if not last_login or last_login.date() < now.date():
                award_quran_points(user, 10, db)
            db.session.commit()
            
            auth_token = generate_token(user.id, token_type='auth', expires_in=86400, session_id=new_session.id)
            
            logger.info(f"✅ [VERIFY-TOKEN] Email başarıyla doğrulandı ve oturum açıldı: {user.email}")
            return jsonify({
                "message": "Email başarıyla doğrulandı",
                "success": True,
                "token": auth_token,
                "session_id": new_session.id,
                "user": user.to_dict(include_private=True)
            }), 200
            
        except jwt.ExpiredSignatureError:
            return jsonify({"message": "Doğrulama linkinin süresi dolmuş", "success": False}), 400
        except jwt.InvalidTokenError:
            return jsonify({"message": "Geçersiz doğrulama tokenı", "success": False}), 400
            
    except Exception as e:
        db.session.rollback()
        logger.error(f"❌ [VERIFY-TOKEN ERROR] {str(e)}")
        return jsonify({"message": "Sistem hatası oluştu", "success": False}), 500


@auth_bp.route("/resend-verification", methods=["POST"])
@auth_bp.route("/auth/resend-verification", methods=["POST"])
@verify_limit
def resend_verification():
    """
    Yeniden doğrulama maili gönder
    Body: { "email": "user@example.com" }
    """
    try:
        data = request.get_json()
        email = data.get("email")
        
        if not email:
            return jsonify({"message": "Email gerekli"}), 400
        
        user = _user_by_email(email)
        
        if not user:
            # Güvenlik için kullanıcı bulunamasa bile başarılı mesaj dön
            return jsonify({"message": "Eğer email sistemde kayıtlıysa, doğrulama maili gönderildi."}), 200
        
        if user.is_verified:
            return jsonify({"message": "Email zaten doğrulanmış"}), 200
        
        # Yeni Verification code oluştur ve email gönder
        try:
            verification_code = issue_verification_code(user.email)
            
            if send_verification_email(user.email, verification_code):
                logger.info(f"✅ [RESEND] Verification code resent to: {user.email}")
                return jsonify({"message": "Doğrulama kodu tekrar gönderildi. Lütfen e-postanızı kontrol edin."}), 200
            else:
                logger.error(f"❌ [RESEND] Failed to resend verification email to: {user.email}")
                return jsonify({"message": "E-posta gönderilemedi"}), 500
        except Exception as e:
            logger.error(f"❌ [RESEND ERROR] {str(e)}")
            return jsonify({"message": "İşlem sırasında bir hata oluştu"}), 500
            
    except Exception as e:
        logger.error(f"Resend verification error: {str(e)}")
        return jsonify({"message": "Hata oluştu", "error": str(e)}), 500


@auth_bp.route("/forgot-password", methods=["POST"])
@auth_bp.route("/auth/forgot-password", methods=["POST"])
@auth_limit
def forgot_password():
    """
    Şifre sıfırlama talebi
    Body: { "email": "user@example.com" }
    """
    try:
        data = request.get_json()
        
        if not data or not data.get("email"):
            return jsonify({"message": "Email gerekli"}), 400
            
        # 0. Cloudflare Turnstile Verification
        turnstile_error = require_turnstile_verification(data, "forgot-password")
        if turnstile_error:
            return turnstile_error
        
        user = User.query.filter_by(email=data.get("email")).first()
        
        if not user:
            # Güvenlik için kullanıcı bulunamasa bile başarılı mesaj dön
            return jsonify({"message": "Eğer email sistemde kayıtlıysa, sıfırlama maili gönderildi."}), 200

        # Password reset token oluştur (1 saat geçerli)
        reset_token = generate_token(user.id, token_type='password_reset', expires_in=3600)
        
        # Client tipine göre şifre sıfırlama URL'si belirle
        app_client = request.headers.get('X-App-Client', '')
        origin = request.headers.get('Origin', '')
        if app_client == 'FIKIR-Quran-API':
            base_url = current_app.config.get('BASE_URL', 'https://backend-ayqe.onrender.com').rstrip('/')
            reset_frontend_url = f"{base_url}/reset-password"
        elif _is_local_origin(origin):
            reset_frontend_url = f"{origin}/auth/reset-password"
        elif os.environ.get("STUDENT_SITE_URL"):
            reset_frontend_url = f"{os.environ['STUDENT_SITE_URL'].strip().rstrip('/')}/auth/reset-password"
        else:
            # Öğrenci sitesi yayında değilken bağlantı portalın çalışan sıfırlama sayfasına gider
            reset_frontend_url = None
        
        if send_password_reset_email(user.email, reset_token, frontend_url=reset_frontend_url):
            logger.info(f"Password reset email sent to: {user.email} (client: {app_client or 'web'})")
            return jsonify({"message": "Şifre sıfırlama maili gönderildi."}), 200
        else:
            logger.error(f"Failed to send password reset email to: {user.email}")
            return jsonify({"message": "Mail gönderilemedi. Lütfen daha sonra tekrar deneyin."}), 500
            
    except Exception as e:
        logger.error(f"Forgot password error: {str(e)}")
        return jsonify({"message": "Hata oluştu", "error": str(e)}), 500


@auth_bp.route("/reset-password", methods=["POST"])
@auth_bp.route("/auth/reset-password", methods=["POST"])
@auth_limit
def reset_password():
    """
    Şifre sıfırlama
    Body: { "token": "xxx", "password": "newpass123" }
    """
    try:
        data = request.get_json()
        token = data.get("token")
        new_password = data.get("password")

        if not token or not new_password:
            return jsonify({"message": "Token ve şifre gerekli"}), 400

        # 0. Cloudflare Turnstile Verification
        turnstile_error = require_turnstile_verification(data, "reset-password")
        if turnstile_error:
            return turnstile_error

        import hashlib
        from backend.models.user import BlacklistedToken

        # Tek Kullanımlık Link Kontrolü (Token Hash'i kullanılarak veritabanı sınırı aşılmaz)
        token_hash = hashlib.sha256(token.encode('utf-8')).hexdigest()
        is_blacklisted = db.session.query(BlacklistedToken).filter_by(token=token_hash).first()
        
        if is_blacklisted:
            logger.warning(f"⚠️ [RESET PASSWORD] Kullanılmış link ile istek yapıldı: {token_hash}")
            return jsonify({"message": "Bu sıfırlama linki daha önce kullanılmış. Lütfen yeni bir link talep edin."}), 400

        # Token'ı doğrula
        from backend.extensions import decode_token
        try:
            logger.debug(f"🔍 [RESET PASSWORD] Token doğrulama başlatıldı")
            payload = decode_token(token)
            logger.debug(f"✅ [RESET PASSWORD] Token başarıyla çözüldü")
        except jwt.ExpiredSignatureError:
            logger.warning("⚠️ [RESET PASSWORD] Token süresi dolmuş")
            return jsonify({"message": "Token süresi dolmuş. Lütfen yeni bir sıfırlama linki isteyin."}), 400
        except jwt.InvalidTokenError as e:
            logger.warning(f"⚠️ [RESET PASSWORD] Geçersiz token: {str(e)}")
            # Token ve Secret Key hakkında debug bilgisi (güvenli şekilde)
            secret_key = current_app.config.get('SECRET_KEY', '')
            logger.debug(f"📝 [DEBUG] Token prefix: {token[:10]}... (Total: {len(token)})")
            logger.debug(f"📝 [DEBUG] Secret Key length: {len(secret_key)}")
            return jsonify({"message": "Geçersiz veya bozuk token"}), 400
        
        if payload.get("type") != "password_reset":
            logger.warning(f"⚠️ [RESET PASSWORD] Yanlış token tipi: {payload.get('type')}")
            return jsonify({"message": "Geçersiz token tipi"}), 400

        user = db.session.get(User, int(payload["sub"]))
        if not user:
            logger.warning(f"⚠️ [RESET PASSWORD] Kullanıcı bulunamadı (ID: {payload.get('sub')})")
            return jsonify({"message": "Kullanıcı bulunamadı"}), 404

        # Şifre gücünü kontrol et
        if len(new_password) < 8:
            return jsonify({"message": "Şifre en az 8 karakter olmalıdır"}), 400
        if len(new_password) > 40:
            return jsonify({"message": "Şifre en fazla 40 karakter olabilir"}), 400
        if not is_strong_password(new_password):
            return jsonify({"message": "Şifre en az 8 karakter olmalı, büyük harf, küçük harf ve rakam içermelidir"}), 400

        # Yeni şifreyi kaydet
        user.set_password(new_password)
        
        # Token'ı iptal edilenler listesine ekle (Tek kullanımlık yapar)
        used_token = BlacklistedToken(token=token_hash, reason="Kullanılmış şifre sıfırlama linki")
        db.session.add(used_token)
        
        db.session.commit()
        
        logger.info(f"✅ [RESET PASSWORD] Şifre başarıyla sıfırlandı - User: {user.email}")
        logger.info("="*80)
        return jsonify({"message": "Şifre başarıyla sıfırlandı.", "email": user.email}), 200
        
    except Exception as e:
        db.session.rollback()
        logger.error("="*80)
        logger.error(f"❌ [RESET PASSWORD ERROR]")
        logger.error(f"💬 Error: {str(e)}")
        import traceback
        logger.error(f"📚 Traceback:\n{traceback.format_exc()}")
        logger.error("="*80)
        return jsonify({"message": "Şifre sıfırlama sırasında hata oluştu", "error": str(e)}), 500


@auth_bp.route("/check-username", methods=["POST"])
def check_username():
    """Kullanıcı adı müsaitlik kontrolü ve öneriler"""
    try:
        data = request.get_json()
        username = data.get("username", "").strip()
        
        if not username:
            return jsonify({"message": "Kullanıcı adı gerekli", "available": False}), 400
            
        # Kullanıcı adı kontrolü
        if len(username) < 3:
             return jsonify({
                "available": False, 
                "message": "Kullanıcı adı en az 3 karakter olmalı",
                "suggestions": []
            }), 200

        user = User.query.filter_by(username=username).first()
        
        if user:
            # Kullanıcı adı alınmış, öneriler oluştur
            suggestions = []
            base_username = username
            
            # Rastgele sayılar ekleyerek 3 öneri oluştur
            while len(suggestions) < 3:
                suffix = str(random.randint(1, 999))
                new_username = f"{base_username}{suffix}"
                if not User.query.filter_by(username=new_username).first() and new_username not in suggestions:
                    suggestions.append(new_username)
                    
            return jsonify({
                "message": "Kullanıcı adı zaten alınmış", 
                "available": False,
                "suggestions": suggestions
            }), 200
            
        return jsonify({"message": "Kullanıcı adı müsait", "available": True}), 200
    except Exception as e:
        logger.error(f"Check username error: {str(e)}")
        return jsonify({"message": "Sunucu hatası", "available": False}), 500



@auth_bp.route("/check-email", methods=["POST"])
def check_email():
    """
    Email müsaitlik kontrolü
    Body: { "email": "user@example.com" }
    Returns: { "available": true/false }
    """
    try:
        data = request.get_json()
        email = data.get("email")

        if not email:
            return jsonify({"message": "Email gerekli"}), 400

        if '@' not in email:
            return jsonify({
                "available": False,
                "message": "Geçersiz email formatı"
            }), 200

        user = User.query.filter_by(email=email).first()

        if user:
            return jsonify({
                "available": False,
                "message": "Bu email adresi zaten kayıtlı"
            }), 200
        else:
            return jsonify({
                "available": True,
                "message": "Email müsait"
            }), 200

    except Exception as e:
        logger.error(f"Check email error: {str(e)}")
        return jsonify({"message": "Hata oluştu", "error": str(e)}), 500


@auth_bp.route("/verify-login-2fa", methods=["POST"])
@auth_bp.route("/auth/verify-login-2fa", methods=["POST"])
@auth_limit
def verify_login_2fa():
    """
    2FA kod doğrulama (Login sırasında)
    Body: { "pendingToken": "xxx", "code": "123456" }
    """
    try:
        data = request.get_json()
        pending_token = data.get("pendingToken")
        code = data.get("code")

        incoming_ip = request.headers.get('X-Forwarded-For', request.remote_addr or '127.0.0.1').split(',')[0].strip()
        
        if not pending_token or not code:
            return jsonify({"message": "Token ve kod gerekli"}), 400
        
        # Pending token'ı decode et
        try:
            payload = jwt.decode(pending_token, current_app.config['SECRET_KEY'], algorithms=["HS256"])
            
            if payload.get("type") not in ["2fa_pending", "push_2fa_pending"]:
                return jsonify({"message": "Geçersiz token tipi"}), 400
            
            user_id = int(payload["sub"])
        except jwt.ExpiredSignatureError:
            return jsonify({"message": "Oturum süresi dolmuş. Lütfen tekrar giriş yapın."}), 401
        except jwt.InvalidTokenError:
            return jsonify({"message": "Geçersiz token"}), 401
        
        # Kodu doğrula
        is_valid = verify_2fa_code(user_id, code)
        
        if not is_valid:
            return jsonify({"message": "Kod hatalı veya süresi dolmuş"}), 400
        
        # Kullanıcıyı getir
        user = db.session.get(User, user_id)
        if not user:
            return jsonify({"message": "Kullanıcı bulunamadı"}), 404
        
        # --- OTURUM OLUŞTUR (2FA sonrası) ---
        device_info = data.get('device_info', {})
        user_agent = request.headers.get('User-Agent', '')
        new_session, detected_device, geolocation, is_new_device, user_sessions, trust_reason = create_user_session(
            user.id, device_info, incoming_ip, user_agent
        )
        detailed_device_name = new_session.device_name
        
        logger.info(f"🔍 [DEVICE] 2FA - Detected: {detailed_device_name}")
        from backend.services.geolocation_service import format_location_display
        logger.info(f"📍 [GEOLOC] 2FA - {format_location_display(geolocation)}")
        logger.info(f"🏷️  [TRUST] 2FA - New device: {is_new_device} - {trust_reason}")
        
        # Son giriş tarihini güncelle
        user.last_login_date = datetime.utcnow()
        user.last_login_ua = user_agent[:255]
        user.last_login_ip = incoming_ip
        
        db.session.commit()
        
        # Final auth token oluştur (session_id dahil)
        token = generate_token(user.id, token_type='auth', expires_in=86400, session_id=new_session.id)
        
        # ===== YENİ CİHAZ TARAMASI EMAIL GÖNDER (2FA sonrası, ARKA PLANDA) =====
        trigger_new_device_login_email_async(
            current_app, user, new_session, detected_device, geolocation, is_new_device, user_sessions, incoming_ip
        )
        
        logger.info(f"2FA doğrulandı - User: {user.username} (Session ID: {new_session.id})")
        return jsonify({
            "message": "Doğrulama başarılı!",
            "token": token,
            "session_id": new_session.id,
            "user": user.to_dict()
        }), 200
        
    except Exception as e:
        db.session.rollback()
        logger.error(f"2FA verify error: {str(e)}")
        return jsonify({"message": "Doğrulama sırasında hata oluştu", "error": str(e)}), 500


@auth_bp.route("/enable-2fa", methods=["POST"])
@auth_bp.route("/auth/enable-2fa", methods=["POST"])
@token_required
def enable_2fa(current_user):
    """2FA'yı aktif et (şifre gerekli)"""
    try:
        data = request.get_json() or {}
        password = data.get("password")
        
        if not password:
            return jsonify({"success": False, "message": "Şifrenizi girmeniz gerekiyor"}), 400
        
        user = current_user
        if not user:
            return jsonify({"success": False, "message": "Kullanıcı bulunamadı"}), 404
        
        # Şifre kontrolü
        if not user.check_password(password):
            return jsonify({"success": False, "message": "Şifre hatalı"}), 400
        
        if user.is_2fa_enabled:
            return jsonify({"success": True, "message": "İki faktörlü doğrulama zaten aktif"}), 200
        
        user.is_2fa_enabled = True
        db.session.commit()
        
        logger.info(f"2FA açıldı - User: {user.username}")
        return jsonify({"success": True, "message": "İki faktörlü doğrulama başarıyla aktif edildi. Giriş yaparken e-posta adresinize doğrulama kodu gönderilecek."}), 200
        
    except Exception as e:
        db.session.rollback()
        logger.error(f"Enable 2FA error: {str(e)}")
        return jsonify({"success": False, "message": "Hata oluştu", "error": str(e)}), 500


@auth_bp.route("/disable-2fa", methods=["POST"])
@auth_bp.route("/auth/disable-2fa", methods=["POST"])
@token_required
def disable_2fa(current_user):
    """2FA'yı kapat (şifre gerekli)"""
    try:
        data = request.get_json()
        password = data.get("password")
        
        if not password:
            return jsonify({"success": False, "message": "Şifrenizi girmeniz gerekiyor"}), 400
        
        user = current_user
        if not user:
            return jsonify({"success": False, "message": "Kullanıcı bulunamadı"}), 404
        
        # Şifre kontrolü
        if not user.check_password(password):
            return jsonify({"success": False, "message": "Şifre yanlış"}), 401
        
        if not user.is_2fa_enabled:
            return jsonify({"success": True, "message": "İki faktörlü doğrulama zaten kapalı"}), 200
        
        user.is_2fa_enabled = False
        db.session.commit()
        
        logger.info(f"2FA kapatıldı - User: {user.username}")
        return jsonify({"success": True, "message": "İki faktörlü doğrulama başarıyla kapatıldı"}), 200
        
    except Exception as e:
        db.session.rollback()
        logger.error(f"Disable 2FA error: {str(e)}")
        return jsonify({"success": False, "message": "Hata oluştu", "error": str(e)}), 500


@auth_bp.route("/resend-2fa-code", methods=["POST"])
@auth_bp.route("/auth/resend-2fa-code", methods=["POST"])
def resend_2fa_code():
    """2FA kodunu tekrar gönder"""
    try:
        data = request.get_json() or {}
        pending_token = data.get("pendingToken")
        
        if not pending_token:
            return jsonify({"message": "Pending token gerekli"}), 400
            
        try:
            payload = jwt.decode(pending_token, current_app.config['SECRET_KEY'], algorithms=["HS256"])
            if payload.get("type") not in ["2fa_pending", "push_2fa_pending"]:
                return jsonify({"message": "Geçersiz token tipi"}), 400
            user_id = int(payload["sub"])
        except jwt.ExpiredSignatureError:
            return jsonify({"message": "Oturum süresi dolmuş. Lütfen tekrar giriş yapın."}), 401
        except jwt.InvalidTokenError:
            return jsonify({"message": "Geçersiz token"}), 401
            
        user = db.session.get(User, user_id)
        if not user:
            return jsonify({"message": "Kullanıcı bulunamadı"}), 404
        
        if not user.is_2fa_enabled:
            return jsonify({"message": "2FA aktif değil"}), 400
        
        result = initiate_2fa(
            user.id,
            user.email,
            user.full_name or user.username
        )
        
        return jsonify(result), 200 if result['success'] else 500
        
    except Exception as e:
        logger.error(f"Resend 2FA code error: {str(e)}")
        return jsonify({"message": "Hata oluştu", "error": str(e)}), 500


@auth_bp.route("/change-password", methods=["POST"])
@token_required
def change_password(current_user):
    """Şifre değiştir"""
    try:
        data = request.get_json()
        current_password = data.get("currentPassword")
        new_password = data.get("newPassword")
        verification_code = data.get("verificationCode")
        
        user = current_user
        if not user:
            return jsonify({"message": "Kullanıcı bulunamadı"}), 404

        # Şifresi olan kullanıcılar için mevcut şifre zorunlu
        if user.has_password:
            if not current_password:
                return jsonify({"message": "Mevcut şifrenizi girmeniz gerekiyor"}), 400
            if not user.check_password(current_password):
                return jsonify({"message": "Mevcut şifre hatalı"}), 401
        
        if not new_password:
            return jsonify({"message": "Yeni şifre gerekli"}), 400
        
        # Şifre gücünü kontrol et
        if len(new_password) < 8:
            return jsonify({"message": "Şifre en az 8 karakter olmalıdır"}), 400
        if len(new_password) > 40:
            return jsonify({"message": "Şifre en fazla 40 karakter olabilir"}), 400
        if not is_strong_password(new_password):
            return jsonify({"message": "Şifre en az 8 karakter olmalı, büyük harf, küçük harf ve rakam içermelidir"}), 400
        
        # Yeni şifreyi kaydet
        user.set_password(new_password)
        db.session.commit()
        
        logger.info(f"Password changed - User: {user.username}")
        return jsonify({"message": "Şifre başarıyla değiştirildi"}), 200
        
    except Exception as e:
        db.session.rollback()
        logger.error(f"Change password error: {str(e)}")
        return jsonify({"message": "Hata oluştu", "error": str(e)}), 500


# ==================== PASSWORD CHANGE WITH EMAIL VERIFICATION ====================

# Password change verification code cache (separate from email verification)
password_change_code_cache: Dict[str, Dict] = {}


def store_password_change_code(email: str, code: str, user_id: int) -> None:
    """Şifre değiştirme doğrulama kodunu kaydet (5 dakika geçerli)"""
    expiry = datetime.now(timezone.utc) + timedelta(minutes=5)
    password_change_code_cache[email.lower()] = {
        'code': code,
        'expiry': expiry,
        'user_id': user_id
    }
    logger.info(f'[PWD-CHANGE] Doğrulama kodu oluşturuldu - Email: {email}, Süre: 5 dakika')


def verify_password_change_code(email: str, code: str) -> tuple:
    """
    Şifre değiştirme doğrulama kodunu kontrol et
    Returns: (is_valid: bool, user_id: int or None, message: str)
    """
    cached = password_change_code_cache.get(email.lower())
    
    if not cached:
        logger.warning(f'[PWD-CHANGE] Kod bulunamadı - Email: {email}')
        return False, None, "Doğrulama kodu bulunamadı. Lütfen yeniden kod isteyin."
    
    if datetime.now(timezone.utc) > cached['expiry']:
        password_change_code_cache.pop(email.lower(), None)
        logger.warning(f'[PWD-CHANGE] Kod süresi dolmuş - Email: {email}')
        return False, None, "Doğrulama kodunun süresi dolmuş. Lütfen yeni kod isteyin."
    
    if cached['code'] != code.strip():
        logger.warning(f'[PWD-CHANGE] Kod yanlış - Email: {email}')
        return False, cached.get('user_id'), "Doğrulama kodu hatalı."
    
    # Başarılı - kodu sil
    user_id = cached.get('user_id')
    password_change_code_cache.pop(email.lower(), None)
    logger.info(f'[PWD-CHANGE] Kod doğrulandı - Email: {email}')
    return True, user_id, "Doğrulama başarılı!"


@auth_bp.route("/send-password-change-code", methods=["POST"])
@auth_bp.route("/auth/send-password-change-code", methods=["POST"])
@token_required
def send_password_change_code(current_user):
    """
    Şifre değiştirme için doğrulama kodu gönder
    Headers: Authorization: Bearer <token>
    Body: { "email": "user@example.com" }
    """
    try:
        data = request.get_json()
        email = data.get("email", "").strip().lower()
        
        if not email:
            return jsonify({"message": "Email gerekli"}), 400
        
        user = current_user
        if not user:
            return jsonify({"message": "Kullanıcı bulunamadı"}), 404
        
        # Email kullanıcıya ait mi kontrol et
        if user.email.lower() != email:
            logger.warning(f"[PWD-CHANGE] Email kullanıcı eşleşmiyor - User: {user.id}, Email: {email}")
            return jsonify({"message": "Email adresi kullanıcıya ait değil"}), 403
        
        # Mevcut kod varsa ve süresi dolmamışsa, tekrar göndermeyi engelle (rate limiting)
        existing = password_change_code_cache.get(email)
        if existing and datetime.now(timezone.utc) < existing['expiry']:
            time_left = (existing['expiry'] - datetime.now(timezone.utc)).total_seconds()
            if time_left > 60:  # 1 dakikadan fazla süre kaldıysa
                logger.info(f"[PWD-CHANGE] Mevcut kod geçerli, yeniden gönderim engellendi - User: {user.id}")
                return jsonify({
                    "message": "Doğrulama kodu zaten gönderildi. Lütfen e-posta adresinizi kontrol edin.",
                    "cooldown": int(time_left)
                }), 429
        
        # 6 haneli kod üret
        verification_code = str(secrets.randbelow(1000000)).zfill(6)
        
        # Kodu cache'e kaydet
        store_password_change_code(email, verification_code, user.id)
        
        # Email gönder
        from backend.services.email_service import send_password_change_verification_email
        email_sent = send_password_change_verification_email(user.email, user.full_name or user.username, verification_code)
        
        if email_sent:
            logger.info(f"[PWD-CHANGE] Kod gönderildi - User: {user.username}, Email: {email}")
            return jsonify({
                "message": "Doğrulama kodu e-posta adresinize gönderildi. Lütfen 5 dakika içinde kodu girin.",
                "expires_in": 300  # 5 dakika (saniye)
            }), 200
        else:
            logger.error(f"[PWD-CHANGE] Email gönderilemedi - User: {user.username}, Email: {email}")
            return jsonify({"message": "Email gönderilemedi. Lütfen daha sonra tekrar deneyin."}), 500
            
    except Exception as e:
        logger.error(f"[PWD-CHANGE] Kod gönderme hatası: {str(e)}")
        return jsonify({"message": "Hata oluştu", "error": str(e)}), 500


@auth_bp.route("/change-password", methods=["POST"])
@auth_bp.route("/auth/change-password", methods=["POST"])
@token_required
def change_password_with_verification(current_user):
    """
    Doğrulama kodu ile şifre değiştir (2 aşamalı)
    Headers: Authorization: Bearer <token>
    Body: { "currentPassword": "old123", "newPassword": "new456", "verificationCode": "123456" }
    """
    try:
        data = request.get_json()
        current_password = data.get("currentPassword")
        new_password = data.get("newPassword")
        verification_code = data.get("verificationCode")
        
        if not all([current_password, new_password, verification_code]):
            return jsonify({"message": "Mevcut şifre, yeni şifre ve doğrulama kodu gerekli"}), 400
        
        user = current_user
        if not user:
            return jsonify({"message": "Kullanıcı bulunamadı"}), 404
        
        # Mevcut şifre kontrolü
        if not user.check_password(current_password):
            logger.warning(f"[PWD-CHANGE] Mevcut şifre hatalı - User: {user.username}")
            return jsonify({"message": "Mevcut şifre hatalı"}), 401
        
        # Doğrulama kodunu kontrol et
        is_valid, verified_user_id, message = verify_password_change_code(user.email, verification_code)
        
        if not is_valid:
            return jsonify({"message": message}), 400
        
        # Kullanıcı ID eşleşmesini kontrol et
        if verified_user_id != user.id:
            logger.warning(f"[PWD-CHANGE] Kullanıcı ID eşleşmiyor - Token: {user.id}, Kod: {verified_user_id}")
            return jsonify({"message": "Güvenlik hatası: Kullanıcı eşleşmedi"}), 403
        
        # Şifre gücünü kontrol et
        if len(new_password) < 8:
            return jsonify({"message": "Şifre en az 8 karakter olmalıdır"}), 400
        if len(new_password) > 40:
            return jsonify({"message": "Şifre en fazla 40 karakter olabilir"}), 400
        if not is_strong_password(new_password):
            return jsonify({"message": "Şifre en az 8 karakter olmalı, büyük harf, küçük harf ve rakam içermelidir"}), 400
        
        # Yeni şifre eski ile aynı olamaz
        if user.check_password(new_password):
            return jsonify({"message": "Yeni şifre mevcut şifre ile aynı olamaz"}), 400
        
        # Şifreyi güncelle
        user.set_password(new_password)
        db.session.commit()
        
        logger.info(f"[PWD-CHANGE] Şifre başarıyla değiştirildi - User: {user.username}")
        return jsonify({"message": "Şifre başarıyla değiştirildi. Artık yeni şifrenizle giriş yapabilirsiniz."}), 200
        
    except Exception as e:
        db.session.rollback()
        logger.error(f"[PWD-CHANGE] Şifre değiştirme hatası: {str(e)}")
        return jsonify({"message": "Hata oluştu", "error": str(e)}), 500


@auth_bp.route("/google", methods=["POST"])
def google_auth():
    """
    Google OAuth ile giriş/kayıt
    Body: { "idToken": "google_id_token", "email": "...", "name": "...", "picture": "..." }
    """
    try:
        data = request.get_json()
        token = data.get("idToken") or data.get("id_token")
        
        # 0. Cloudflare Turnstile Verification (OAuth için opsiyonel)
        if data and data.get("turnstile_token"):
            turnstile_error = require_turnstile_verification(data, "google-auth")
            if turnstile_error:
                return turnstile_error

        if not token:
            return jsonify({"message": "Google token gerekli"}), 400

        logger.info("="*80)
        logger.info("🔐 [GOOGLE AUTH] İstek alındı")
        
        # 1. Google Token Doğrulama
        try:
            client_id = current_app.config.get('GOOGLE_CLIENT_ID') or os.getenv('GOOGLE_CLIENT_ID')
            if not client_id:
                logger.error("❌ [GOOGLE AUTH] GOOGLE_CLIENT_ID yapılandırılmamış!")
                return jsonify({"message": "Sunucu yapılandırma hatası"}), 500

            # Token doğrula
            idinfo = id_token.verify_oauth2_token(token, google_requests.Request(), client_id)
            
            # Token bilgilerini al
            email = idinfo.get('email')
            google_id = idinfo.get('sub')
            name = idinfo.get('name')
            picture = idinfo.get('picture')
            
            if not email or not google_id:
                return jsonify({"message": "Google token geçersiz veri içeriyor"}), 400
                
            logger.info(f"✅ [GOOGLE AUTH] Token doğrulandı - Email: {email}, Google ID: {google_id}")
            
        except ValueError as e:
            logger.error(f"❌ [GOOGLE AUTH] Geçersiz token: {str(e)}")
            return jsonify({"message": "Geçersiz Google tokenı", "error": str(e)}), 401
        
        # 2. Kullanıcı Eşleştirme (Sync Logic)
        allow_register = data.get('allow_register', False) or data.get('allowRegister', False)
        
        # Önce google_id ile ara (En güvenli yöntem)
        user = User.query.filter_by(google_id=google_id).first()
        
        is_already_registered = False
        if not user:
            # google_id bulunamadıysa email ile ara (Mevcut hesabı bağlamak için)
            user = User.query.filter_by(email=email).first()
            if user:
                # E-posta ile eşleşti, google_id'yi bu kullanıcıya bağla
                user.google_id = google_id
                db.session.commit()
                logger.info(f"🔗 [GOOGLE AUTH] Mevcut hesap Google ID ile bağlandı: {user.username}")
                if allow_register:
                    is_already_registered = True
        elif allow_register:
            is_already_registered = True

        if user:
            # Mevcut kullanıcı - giriş yap
            logger.info(f"✅ [GOOGLE AUTH] Giriş yapılıyor: {user.username}")
            
            # Profil bilgilerini güncelle
            if picture:
                user.profile_image = picture
            
            last_login = user.last_login_date
            user.last_login_date = datetime.utcnow()
            
            # Günlük giriş puanı (Eğer bugün ilk girişi ise 10 puan)
            try:
                from backend.utils.gamification import award_quran_points
                now = datetime.utcnow()
                if not last_login or last_login.date() < now.date():
                    award_quran_points(user, 10, db)
            except Exception as e:
                logger.error(f"Daily login points error in Google Auth: {e}")

            db.session.commit()
            
            # 2FA kontrolü
            if user.is_2fa_enabled:
                logger.info(f"🔐 [GOOGLE AUTH] 2FA aktif - User: {user.username}, Kod gönderiliyor...")
                result = initiate_2fa(
                    user.id,
                    user.email,
                    user.full_name or user.username
                )
                if result['success']:
                    pending_token = generate_token(user.id, token_type='2fa_pending', expires_in=300)
                    logger.info(f"✅ [GOOGLE AUTH] 2FA kodu gönderildi - Pending token oluşturuldu")
                    return jsonify({
                        "message": result.get('message', "Doğrulama kodu gönderildi"),
                        "require2FA": True,
                        "pendingToken": pending_token,
                        "twoFaMethod": result.get('twoFaMethod') or user.two_fa_method or 'email',
                        "redirectUrl": "/verify-2fa"
                    }), 200
                else:
                    logger.error(f"❌ [GOOGLE AUTH] 2FA kodu gönderilemedi")
                    return jsonify({"message": "Kod gönderilemedi. Lütfen tekrar deneyin."}), 500

            # Session oluştur (UserSession modelini kullan)
            device_info = data.get('device_info', {})
            incoming_ip = resolve_client_ip(request)
            user_agent = request.headers.get('User-Agent', '')
            new_session, detected_device, geolocation, is_new_device, user_sessions, trust_reason = create_user_session(
                user.id, device_info, incoming_ip, user_agent
            )
            db.session.commit()
            
            # ===== YENİ CİHAZ TARAMASI EMAIL GÖNDER (ARKA PLANDA) =====
            trigger_new_device_login_email_async(
                current_app, user, new_session, detected_device, geolocation, is_new_device, user_sessions, incoming_ip
            )
            
            # Token oluştur (session_id dahil)
            auth_token = generate_token(user.id, session_id=new_session.id)
            
            # Profil tamamlama kontrolü
            is_profile_incomplete = not user.university or not user.department or not user.first_name
            
            return jsonify({
                "message": "Giriş başarılı" if not is_already_registered else "Zaten bir hesabınız var, giriş yapıldı.",
                "token": auth_token,
                "user": user.to_dict(include_private=True),
                "isProfileIncomplete": is_profile_incomplete,
                "isAlreadyRegistered": is_already_registered
            }), 200
        elif allow_register:
            # 3. Yeni kullanıcı - Kayıt isteği varsa otomatik oluştur
            logger.info(f"📝 [GOOGLE AUTH] Yeni kullanıcı kaydı başlatılıyor (allow_register=True)")
            
            # Kullanıcı adı oluştur (email'den)
            email_base = email.split("@")[0].lower().replace(".", "").replace("_", "")
            base_username = email_base[:20]
            
            username = base_username
            counter = 1
            while User.query.filter_by(username=username).first():
                username = f"{base_username}{counter}"
                counter += 1
            
            # İsim bilgilerini ayır
            name_parts = name.split() if name else []
            first_name = name_parts[0] if name_parts else None
            last_name = " ".join(name_parts[1:]) if len(name_parts) > 1 else None
            
            new_user = User(
                username=username,
                email=email,
                google_id=google_id,
                first_name=first_name,
                last_name=last_name,
                profile_image=picture,
                is_verified=True,
                password_hash="google_oauth_" + secrets.token_hex(8)
            )
            
            db.session.add(new_user)
            db.session.flush()
            
            # UserStats
            new_stats = UserStats(user_id=new_user.id)
            db.session.add(new_stats)
            
            # Quran API Puanları: İlk kayıt için 100 puan ve rozet
            try:
                from backend.utils.gamification import award_quran_points, award_badge
                award_quran_points(new_user, 100, db)
                award_badge(new_user, 'welcome', db)
                
                # İlk 100 kullanıcı kontrolü (Early Bird)
                user_count = User.query.count()
                if user_count <= 100:
                    award_badge(new_user, 'early_bird', db)
            except Exception as e:
                logger.error(f"Gamification award error in Google Auth: {e}")

            db.session.commit()
            
            # Token oluştur
            token = generate_token(new_user.id)
            
            logger.info(f"✅ [GOOGLE AUTH] Yeni kullanıcı kaydedildi: {new_user.username} (ID: {new_user.id})")
            return jsonify({
                "message": "Google ile kayıt başarılı",
                "token": token,
                "user": new_user.to_dict(),
                "isProfileIncomplete": True
            }), 201
        else:
            # 4. Yeni kullanıcı ama kayıt izni yok (Giriş sayfasından gelmiş olabilir)
            logger.info(f"📝 [GOOGLE AUTH] Kullanıcı bulunamadı, kayıt sayfasına yönlendirilecek - Email: {email}")
            
            return jsonify({
                "message": "Hesabınız bulunamadı. Lütfen kayıt olun.",
                "isNewUser": True,
                "requiresRegistration": True,
                "googleData": {
                    "email": email,
                    "name": name,
                    "picture": picture,
                    "googleId": google_id
                }
            }), 404
            
    except Exception as e:
        db.session.rollback()
        logger.error("="*80)
        logger.error(f"❌ [GOOGLE AUTH ERROR]")
        logger.error(f"💬 Error: {str(e)}")
        import traceback
        logger.error(f"📚 Traceback:\n{traceback.format_exc()}")
        logger.error("="*80)
        return jsonify({"message": "Google ile giriş/kayıt sırasında hata oluştu", "error": str(e)}), 500


@auth_bp.route("/auth/google-token", methods=["POST"])
@auth_bp.route("/google-token", methods=["POST"])
def google_token_auth():
    """
    Google OAuth2 access_token ile giriş/kayıt (FedCM-free fallback)
    Body: { "access_token": "ya29...", "device_info": {...} }
    """
    try:
        data = request.get_json()
        
        # Cloudflare Turnstile Verification (OAuth için opsiyonel)
        if data and data.get("turnstile_token"):
            turnstile_error = require_turnstile_verification(data, "google-token")
            if turnstile_error:
                return turnstile_error

        access_token = data.get("access_token")

        if not access_token:
            return jsonify({"message": "Google access token gerekli"}), 400

        logger.info("="*80)
        logger.info("🔐 [GOOGLE TOKEN AUTH] İstek alındı")

        # Google userinfo endpoint'inden kullanıcı bilgilerini al
        import requests as http_requests
        userinfo_resp = http_requests.get(
            "https://www.googleapis.com/oauth2/v3/userinfo",
            headers={"Authorization": f"Bearer {access_token}"},
            timeout=10
        )

        if userinfo_resp.status_code != 200:
            logger.error(f"❌ [GOOGLE TOKEN AUTH] Userinfo hatası: {userinfo_resp.status_code}")
            return jsonify({"message": "Geçersiz Google access token"}), 401

        userinfo = userinfo_resp.json()
        email = userinfo.get("email")
        google_id = userinfo.get("sub")
        name = userinfo.get("name")
        picture = userinfo.get("picture")

        if not email or not google_id:
            return jsonify({"message": "Google token geçersiz veri içeriyor"}), 400

        logger.info(f"✅ [GOOGLE TOKEN AUTH] Userinfo alındı - Email: {email}, Google ID: {google_id}")

        # Kullanıcı eşleştirme (google_auth ile aynı mantık)
        allow_register = data.get('allow_register', False) or data.get('allowRegister', False)
        
        user = User.query.filter_by(google_id=google_id).first()

        is_already_registered = False
        if not user:
            user = User.query.filter_by(email=email).first()
            if user:
                user.google_id = google_id
                db.session.commit()
                logger.info(f"🔗 [GOOGLE TOKEN AUTH] Mevcut hesap Google ID ile bağlandı: {user.username}")
                if allow_register:
                    is_already_registered = True
        elif allow_register:
            is_already_registered = True

        if user:
            logger.info(f"✅ [GOOGLE TOKEN AUTH] Giriş yapılıyor: {user.username}")

            if picture:
                user.profile_image = picture

            last_login = user.last_login_date
            user.last_login_date = datetime.utcnow()
            
            # Günlük giriş puanı (Eğer bugün ilk girişi ise 10 puan)
            try:
                from backend.utils.gamification import award_quran_points
                now = datetime.utcnow()
                if not last_login or last_login.date() < now.date():
                    award_quran_points(user, 10, db)
            except Exception as e:
                logger.error(f"Daily login points error in Google Token Auth: {e}")

            db.session.commit()

            # 2FA kontrolü
            if user.is_2fa_enabled:
                logger.info(f"🔐 [GOOGLE TOKEN AUTH] 2FA aktif - User: {user.username}, Kod gönderiliyor...")
                result = initiate_2fa(
                    user.id,
                    user.email,
                    user.full_name or user.username
                )
                if result['success']:
                    pending_token = generate_token(user.id, token_type='2fa_pending', expires_in=300)
                    logger.info(f"✅ [GOOGLE TOKEN AUTH] 2FA kodu gönderildi - Pending token oluşturuldu")
                    return jsonify({
                        "message": result.get('message', "Doğrulama kodu gönderildi"),
                        "require2FA": True,
                        "pendingToken": pending_token,
                        "twoFaMethod": result.get('twoFaMethod') or user.two_fa_method or 'email',
                        "redirectUrl": "/verify-2fa"
                    }), 200
                else:
                    logger.error(f"❌ [GOOGLE TOKEN AUTH] 2FA kodu gönderilemedi")
                    return jsonify({"message": "Kod gönderilemedi. Lütfen tekrar deneyin."}), 500

            device_info = data.get('device_info', {})
            incoming_ip = resolve_client_ip(request)
            user_agent = request.headers.get('User-Agent', '')
            new_session, detected_device, geolocation, is_new_device, user_sessions, trust_reason = create_user_session(
                user.id, device_info, incoming_ip, user_agent
            )
            db.session.commit()

            # ===== YENİ CİHAZ TARAMASI EMAIL GÖNDER (ARKA PLANDA) =====
            trigger_new_device_login_email_async(
                current_app, user, new_session, detected_device, geolocation, is_new_device, user_sessions, incoming_ip
            )

            token = generate_token(user.id, session_id=new_session.id)

            is_profile_incomplete = not user.first_name or not user.last_name or not user.university

            return jsonify({
                "message": "Giriş başarılı" if not is_already_registered else "Zaten bir hesabınız var, giriş yapıldı.",
                "token": token,
                "user": user.to_dict(include_private=True),
                "isProfileIncomplete": is_profile_incomplete,
                "isAlreadyRegistered": is_already_registered
            }), 200
        elif allow_register:
            # 3. Yeni kullanıcı - Kayıt isteği varsa otomatik oluştur
            logger.info(f"📝 [GOOGLE TOKEN AUTH] Yeni kullanıcı kaydı başlatılıyor (allow_register=True)")

            email_base = email.split("@")[0].lower().replace(".", "").replace("_", "")
            base_username = email_base[:20]
            username = base_username
            counter = 1
            while User.query.filter_by(username=username).first():
                username = f"{base_username}{counter}"
                counter += 1

            name_parts = (name or "").strip().split(" ", 1)
            first_name = name_parts[0] if name_parts else ""
            last_name = name_parts[1] if len(name_parts) > 1 else ""

            new_user = User(
                username=username,
                email=email,
                google_id=google_id,
                first_name=first_name,
                last_name=last_name,
                profile_image=picture,
                is_verified=True,
                password_hash="google_oauth_" + secrets.token_hex(8)
            )

            db.session.add(new_user)
            db.session.flush()
            
            # UserStats
            new_stats = UserStats(user_id=new_user.id)
            db.session.add(new_stats)
            
            # Quran API Puanları: İlk kayıt için 100 puan ve rozet
            try:
                from backend.utils.gamification import award_quran_points, award_badge
                award_quran_points(new_user, 100, db)
                award_badge(new_user, 'welcome', db)
                
                # İlk 100 kullanıcı kontrolü (Early Bird)
                user_count = User.query.count()
                if user_count <= 100:
                    award_badge(new_user, 'early_bird', db)
            except Exception as e:
                logger.error(f"Gamification award error in Google Register: {e}")

            db.session.commit()

            device_info = data.get('device_info', {})
            incoming_ip = resolve_client_ip(request)
            user_agent = request.headers.get('User-Agent', '')
            new_session, detected_device, geolocation, is_new_device, user_sessions, trust_reason = create_user_session(
                new_user.id, device_info, incoming_ip, user_agent
            )
            db.session.commit()

            # ===== YENİ CİHAZ TARAMASI EMAIL GÖNDER (ARKA PLANDA) =====
            trigger_new_device_login_email_async(
                current_app, new_user, new_session, detected_device, geolocation, is_new_device, user_sessions, incoming_ip
            )

            token = generate_token(new_user.id, session_id=new_session.id)

            logger.info(f"✅ [GOOGLE TOKEN AUTH] Yeni kullanıcı kaydedildi: {new_user.username}")
            return jsonify({
                "message": "Google ile kayıt başarılı",
                "token": token,
                "user": new_user.to_dict(include_private=True),
                "isProfileIncomplete": True,
                "isAlreadyRegistered": False
            }), 200
        else:
            # 4. Yeni kullanıcı ama kayıt izni yok
            logger.info(f"📝 [GOOGLE TOKEN AUTH] Kullanıcı bulunamadı, kayıt sayfasına yönlendirilecek - Email: {email}")
            
            return jsonify({
                "message": "Hesabınız bulunamadı. Lütfen kayıt olun.",
                "isNewUser": True,
                "requiresRegistration": True,
                "googleData": {
                    "email": email,
                    "name": name,
                    "picture": picture,
                    "googleId": google_id
                }
            }), 404

    except Exception as e:
        db.session.rollback()
        logger.error("="*80)
        logger.error(f"❌ [GOOGLE TOKEN AUTH ERROR]")
        logger.error(f"💬 Error: {str(e)}")
        import traceback
        logger.error(f"📚 Traceback:\n{traceback.format_exc()}")
        logger.error("="*80)
        return jsonify({"message": "Google ile giriş/kayıt sırasında hata oluştu", "error": str(e)}), 500


@auth_bp.route("/github", methods=["POST"])
@auth_bp.route("/auth/github", methods=["POST"])
def github_auth():
    """
    GitHub OAuth ile giriş/kayıt
    Body: { "code": "...", "allow_register": true/false, "device_info": {...}, "turnstile_token": "..." }
    """
    try:
        data = request.get_json()
        code = data.get("code")
        
        # 0. Cloudflare Turnstile Verification (OAuth için opsiyonel)
        if data and data.get("turnstile_token"):
            turnstile_error = require_turnstile_verification(data, "github-auth")
            if turnstile_error:
                return turnstile_error

        if not code:
            return jsonify({"message": "GitHub OAuth kodu gerekli"}), 400

        logger.info("="*80)
        logger.info("🔐 [GITHUB AUTH] İstek alındı")

        client_id = current_app.config.get('GITHUB_CLIENT_ID') or os.getenv('GITHUB_CLIENT_ID')
        client_secret = current_app.config.get('GITHUB_CLIENT_SECRET') or os.getenv('GITHUB_CLIENT_SECRET')
        
        if not client_id or not client_secret:
            logger.error("❌ [GITHUB AUTH] GITHUB_CLIENT_ID veya GITHUB_CLIENT_SECRET yapılandırılmamış!")
            return jsonify({"message": "Sunucu yapılandırma hatası"}), 500

        # Exchange code for token
        import requests as http_requests
        token_resp = http_requests.post(
            "https://github.com/login/oauth/access_token",
            data={
                "client_id": client_id,
                "client_secret": client_secret,
                "code": code
            },
            headers={"Accept": "application/json"},
            timeout=10
        )
        
        if token_resp.status_code != 200:
            logger.error(f"❌ [GITHUB AUTH] Token exchange error: {token_resp.text}")
            return jsonify({"message": "GitHub access token alınamadı"}), 400

        token_data = token_resp.json()
        access_token = token_data.get("access_token")
        if not access_token:
            logger.error(f"❌ [GITHUB AUTH] Access token not in response: {token_data}")
            return jsonify({"message": "GitHub access token geçersiz"}), 400

        # Fetch user info
        user_resp = http_requests.get(
            "https://api.github.com/user",
            headers={"Authorization": f"token {access_token}"},
            timeout=10
        )
        if user_resp.status_code != 200:
            logger.error(f"❌ [GITHUB AUTH] User info fetch error: {user_resp.text}")
            return jsonify({"message": "GitHub kullanıcı bilgileri alınamadı"}), 400

        github_user = user_resp.json()
        github_id = str(github_user.get("id"))
        name = github_user.get("name") or github_user.get("login")
        picture = github_user.get("avatar_url")
        email = github_user.get("email")

        # If email is not public, fetch user emails
        if not email:
            emails_resp = http_requests.get(
                "https://api.github.com/user/emails",
                headers={"Authorization": f"token {access_token}"},
                timeout=10
            )
            if emails_resp.status_code == 200:
                emails = emails_resp.json()
                for email_info in emails:
                    if email_info.get("primary") and email_info.get("verified"):
                        email = email_info.get("email")
                        break
                if not email and emails:
                    email = emails[0].get("email")

        if not email or not github_id:
            return jsonify({"message": "GitHub profilinden e-posta adresi veya ID alınamadı"}), 400

        logger.info(f"✅ [GITHUB AUTH] Bilgiler alındı - Email: {email}, GitHub ID: {github_id}")

        # Eşleştirme ve Giriş/Kayıt mantığı
        allow_register = data.get('allow_register', False) or data.get('allowRegister', False)
        
        user = User.query.filter_by(github_id=github_id).first()
        is_already_registered = False
        if not user:
            user = User.query.filter_by(email=email).first()
            if user:
                user.github_id = github_id
                db.session.commit()
                logger.info(f"🔗 [GITHUB AUTH] Mevcut hesap GitHub ID ile bağlandı: {user.username}")
                if allow_register:
                    is_already_registered = True
        elif allow_register:
            is_already_registered = True

        if user:
            logger.info(f"✅ [GITHUB AUTH] Giriş yapılıyor: {user.username}")
            if picture and not user.profile_image:
                user.profile_image = picture
            last_login = user.last_login_date
            user.last_login_date = datetime.utcnow()
            
            try:
                from backend.utils.gamification import award_quran_points
                now = datetime.utcnow()
                if not last_login or last_login.date() < now.date():
                    award_quran_points(user, 10, db)
            except Exception as e:
                logger.error(f"Daily login points error in GitHub Auth: {e}")

            db.session.commit()

            if user.is_2fa_enabled:
                result = initiate_2fa(user.id, user.email, user.full_name or user.username)
                if result['success']:
                    pending_token = generate_token(user.id, token_type='2fa_pending', expires_in=300)
                    return jsonify({
                        "message": result.get('message', "Doğrulama kodu gönderildi"),
                        "require2FA": True,
                        "pendingToken": pending_token,
                        "twoFaMethod": result.get('twoFaMethod') or user.two_fa_method or 'email',
                        "redirectUrl": "/verify-2fa"
                    }), 200
                else:
                    return jsonify({"message": "Kod gönderilemedi. Lütfen tekrar deneyin."}), 500

            device_info = data.get('device_info', {})
            incoming_ip = resolve_client_ip(request)
            user_agent = request.headers.get('User-Agent', '')
            new_session, detected_device, geolocation, is_new_device, user_sessions, trust_reason = create_user_session(
                user.id, device_info, incoming_ip, user_agent
            )
            db.session.commit()
            
            trigger_new_device_login_email_async(
                current_app, user, new_session, detected_device, geolocation, is_new_device, user_sessions, incoming_ip
            )
            
            token = generate_token(user.id, session_id=new_session.id)
            is_profile_incomplete = not user.first_name or not user.last_name or not user.university
            
            return jsonify({
                "message": "Giriş başarılı" if not is_already_registered else "Zaten bir hesabınız var, giriş yapıldı.",
                "token": token,
                "user": user.to_dict(include_private=True),
                "isProfileIncomplete": is_profile_incomplete,
                "isAlreadyRegistered": is_already_registered
            }), 200
            
        elif allow_register:
            logger.info(f"📝 [GITHUB AUTH] Yeni kullanıcı kaydı başlatılıyor (allow_register=True)")
            email_base = email.split("@")[0].lower().replace(".", "").replace("_", "")
            base_username = email_base[:20]
            username = base_username
            counter = 1
            while User.query.filter_by(username=username).first():
                username = f"{base_username}{counter}"
                counter += 1

            name_parts = (name or "").strip().split(" ", 1)
            first_name = name_parts[0] if name_parts else ""
            last_name = name_parts[1] if len(name_parts) > 1 else ""

            new_user = User(
                username=username,
                email=email,
                github_id=github_id,
                first_name=first_name,
                last_name=last_name,
                profile_image=picture,
                is_verified=True,
                password_hash="github_oauth_" + secrets.token_hex(8)
            )
            db.session.add(new_user)
            db.session.flush()
            
            new_stats = UserStats(user_id=new_user.id)
            db.session.add(new_stats)
            
            try:
                from backend.utils.gamification import award_quran_points, award_badge
                award_quran_points(new_user, 100, db)
                award_badge(new_user, 'welcome', db)
                if User.query.count() <= 100:
                    award_badge(new_user, 'early_bird', db)
            except Exception as e:
                logger.error(f"Gamification award error in GitHub Register: {e}")

            db.session.commit()

            device_info = data.get('device_info', {})
            incoming_ip = resolve_client_ip(request)
            user_agent = request.headers.get('User-Agent', '')
            new_session, detected_device, geolocation, is_new_device, user_sessions, trust_reason = create_user_session(
                new_user.id, device_info, incoming_ip, user_agent
            )
            db.session.commit()
            
            trigger_new_device_login_email_async(
                current_app, new_user, new_session, detected_device, geolocation, is_new_device, user_sessions, incoming_ip
            )

            token = generate_token(new_user.id, session_id=new_session.id)
            return jsonify({
                "message": "GitHub ile kayıt başarılı",
                "token": token,
                "user": new_user.to_dict(include_private=True),
                "isProfileIncomplete": True,
                "isAlreadyRegistered": False
            }), 200
        else:
            return jsonify({
                "message": "Hesabınız bulunamadı. Lütfen kayıt olun.",
                "isNewUser": True,
                "requiresRegistration": True,
                "githubData": {
                    "email": email,
                    "name": name,
                    "picture": picture,
                    "githubId": github_id
                }
            }), 404

    except Exception as e:
        db.session.rollback()
        logger.error(f"❌ [GITHUB AUTH ERROR] {str(e)}")
        import traceback
        logger.error(traceback.format_exc())
        return jsonify({"message": "GitHub ile giriş/kayıt sırasında hata oluştu", "error": str(e)}), 500


@auth_bp.route("/discord", methods=["POST"])
@auth_bp.route("/auth/discord", methods=["POST"])
def discord_auth():
    """
    [DEPRECATED] Discord OAuth girişi kaldırıldı.
    """
    return jsonify({"message": "Discord ile giriş artık desteklenmiyor."}), 410

@auth_bp.route("/apple", methods=["POST"])
@auth_bp.route("/auth/apple", methods=["POST"])
def apple_auth():
    """[DEPRECATED] Apple Sign In kaldırıldı (Apple Developer Program ücreti gerektirir)."""
    return jsonify({"message": "Apple ile giriş artık desteklenmiyor."}), 410


@auth_bp.route("/auth/logout", methods=["POST"])
@auth_bp.route("/logout", methods=["POST"])  # Backwards compatibility
@token_required
def logout(current_user):
    """
    Logout - Mevcut oturumu sonlandırır.
    """
    from backend.models.user import UserSession
    from backend.models.device import DeviceToken
    import logging

    logger = logging.getLogger(__name__)

    # Device table update for push tokens
    # Mobilden gönderilen push_token bilgisini (varsa) kontrol et ve is_active = False yap
    data = request.get_json(silent=True) or {}
    push_token = data.get('pushToken')
    if push_token:
        device = DeviceToken.query.filter_by(token=push_token, user_id=current_user.id).first()
        if device:
            device.is_active = False
            device.user_id = None
            db.session.commit()
            logger.info(f"📱 [LOGOUT] Push token devre dışı bırakıldı: {push_token[:30]}")

    session_id = getattr(request, 'session_id', None)
    if session_id:
        session = UserSession.query.filter_by(id=session_id, user_id=current_user.id).first()
        if session:
            session.is_active = False
            db.session.commit()
            logger.info(f"🔒 [LOGOUT] Session {session_id} kapatıldı - User: {current_user.username}")

    return jsonify({"message": "Çıkış başarılı"}), 200


# ==================== SESSION / DEVICE MANAGEMENT ====================

@auth_bp.route("/auth/sessions", methods=["GET"])
@token_required
def get_sessions(current_user):
    """Kullanıcının tüm aktif oturumlarını ve giriş geçmişini listele."""
    from backend.models.user import UserSession

    current_session_id = getattr(request, 'session_id', None)

    # Aktif oturumlar
    active_sessions = UserSession.query.filter_by(
        user_id=current_user.id,
        is_active=True
    ).order_by(UserSession.last_active_at.desc()).all()

    result = []
    for s in active_sessions:
        d = s.to_dict()
        d['is_current'] = (s.id == current_session_id)
        result.append(d)

    # Giriş geçmişi (son 20 kapatılmış oturum)
    history = UserSession.query.filter_by(
        user_id=current_user.id,
        is_active=False
    ).order_by(UserSession.last_active_at.desc()).limit(20).all()

    history_list = [s.to_dict() for s in history]

    return jsonify({"sessions": result, "login_history": history_list}), 200


@auth_bp.route("/auth/sessions/<int:session_id>", methods=["DELETE"])
@token_required
def terminate_session(current_user, session_id):
    """Belirli bir oturumu sonlandır."""
    from backend.models.user import UserSession

    current_session_id = getattr(request, 'session_id', None)

    if session_id == current_session_id:
        return jsonify({"message": "Kendi oturumunuzu buradan sonlandıramazsınız. Çıkış yapın."}), 400

    session = UserSession.query.filter_by(
        id=session_id,
        user_id=current_user.id,
        is_active=True
    ).first()

    if not session:
        return jsonify({"message": "Oturum bulunamadı."}), 404

    session.is_active = False
    db.session.commit()
    logger.info(f"🔒 [SESSION] Oturum {session_id} sonlandırıldı - User: {current_user.username}")

    return jsonify({"message": "Oturum sonlandırıldı."}), 200


@auth_bp.route("/auth/sessions/terminate-others", methods=["POST"])
@token_required
def terminate_other_sessions(current_user):
    """Mevcut oturum hariç tüm diğer oturumları sonlandır."""
    from backend.models.user import UserSession

    current_session_id = getattr(request, 'session_id', None)

    other_sessions = UserSession.query.filter(
        UserSession.user_id == current_user.id,
        UserSession.is_active == True,
        UserSession.id != current_session_id
    ).all()

    count = len(other_sessions)
    for s in other_sessions:
        s.is_active = False

    db.session.commit()
    logger.info(f"🔒 [SESSION] {count} diğer oturum sonlandırıldı - User: {current_user.username}")

    return jsonify({
        "message": f"{count} oturum sonlandırıldı.",
        "terminated_count": count
    }), 200


# ==================== QR LOGIN FLOW ====================

@auth_bp.route("/auth/qr/generate", methods=["POST"])
@limiter.limit("20 per minute")
def qr_generate():
    """Web istemcisi için geçici bir QR oturumu başlatır"""
    from backend.models.user import QrLoginSession
    from backend.extensions import db
    import secrets
    
    data = request.get_json() or {}
    turnstile_token = data.get('turnstile_token')
    
    # Cloudflare Turnstile doğrulaması (varsa doğrula)
    cf_trust = False
    if turnstile_token:
        try:
            from backend.services.cloudflare_service import verify_turnstile_token
            res = verify_turnstile_token(turnstile_token, request.remote_addr)
            if res.get('success'):
                cf_trust = True
        except Exception as e:
            logger.error(f"Turnstile verification error: {e}")
            
    # QR Token üret
    qr_token = secrets.token_urlsafe(32)
    expires_at = datetime.utcnow() + timedelta(minutes=2) # 2 dakika geçerli
    
    web_ip = resolve_client_ip(request)
    web_ua = request.headers.get('User-Agent', '')
    
    qr_session = QrLoginSession(
        qr_token=qr_token,
        status='pending',
        web_ip=web_ip,
        web_user_agent=web_ua[:500],
        cloudflare_trust_token=turnstile_token if cf_trust else None,
        expires_at=expires_at
    )
    
    db.session.add(qr_session)
    db.session.commit()
    
    # QR kodunun içine gömülecek veri yapısı
    qr_payload = {
        "action": "qr_login",
        "qr_token": qr_token,
        "web_ip": web_ip,
        "web_ua": web_ua[:100],
        "cf_trust": cf_trust,
        "email": None, # Mobil tarafından doldurulacak
        "password": None, # Mobil tarafından doldurulacak
        "two_factor_code": None, # Mobil tarafından doldurulacak
        "expires_at": expires_at.isoformat()
    }
    
    return jsonify({
        "qr_token": qr_token,
        "qr_payload": qr_payload,
        "expires_in": 120
    }), 200


@auth_bp.route("/auth/qr/status/<qr_token>", methods=["GET"])
@limiter.limit("500 per hour")
def qr_status(qr_token):
    """Web istemcisinin QR durumunu sorgulaması (Polling)"""
    from backend.models.user import QrLoginSession, User
    
    qr_session = QrLoginSession.query.filter_by(qr_token=qr_token).first()
    if not qr_session:
        return jsonify({"status": "expired", "message": "Geçersiz veya süresi dolmuş QR."}), 404
        
    if qr_session.is_expired():
        if qr_session.status != 'expired':
            qr_session.status = 'expired'
            db.session.commit()
        return jsonify({"status": "expired", "message": "QR kodun süresi doldu."}), 200
        
    if qr_session.status == 'approved':
        user = db.session.get(User, qr_session.user_id)
        return jsonify({
            "status": "approved",
            "token": qr_session.auth_token,
            "user": user.to_dict(include_private=True) if user else None
        }), 200
        
    return jsonify({
        "status": qr_session.status,
        "expires_in": max(0, int((qr_session.expires_at - datetime.utcnow()).total_seconds()))
    }), 200


@auth_bp.route("/auth/qr/scan", methods=["POST"])
@token_required
def qr_scan(current_user):
    """Mobil istemci QR kodu tarattığında çağrılır, cihaz eşleşmesini kontrol eder."""
    from backend.models.user import QrLoginSession
    
    data = request.get_json() or {}
    qr_token = data.get('qr_token')
    
    if not qr_token:
        return jsonify({"message": "QR token gerekli"}), 400
        
    qr_session = QrLoginSession.query.filter_by(qr_token=qr_token).first()
    if not qr_session or qr_session.is_expired():
        return jsonify({"message": "QR kodun süresi dolmuş veya geçersiz."}), 400
        
    # Cihaz eşleşmesi ve IP lokasyon kontrolü
    mobile_ip = resolve_client_ip(request)
    web_ip = qr_session.web_ip
    
    # Eşleşme kontrolü (Cihazlar aynı şehirde mi veya IP'leri benziyor mu?)
    from backend.services.geolocation_service import GeolocationService
    web_geo = GeolocationService.get_location_from_ip(web_ip) or {}
    mobile_geo = GeolocationService.get_location_from_ip(mobile_ip) or {}
    
    web_city = web_geo.get('city', '').lower()
    mobile_city = mobile_geo.get('city', '').lower()
    web_country = web_geo.get('country_code', '').lower()
    mobile_country = mobile_geo.get('country_code', '').lower()
    
    # Aynı ülke ve aynı şehir kontrolü (Eğer lokasyon bulunabildiyse)
    city_match = True
    if web_city and mobile_city and web_city != mobile_city:
        city_match = False
    if web_country and mobile_country and web_country != mobile_country:
        city_match = False
        
    # IP subnet /24 kontrolü (Yerel ağ veya yakın IP)
    ip_subnet_match = False
    try:
        web_parts = web_ip.split('.')
        mobile_parts = mobile_ip.split('.')
        if len(web_parts) == 4 and len(mobile_parts) == 4:
            if web_parts[:3] == mobile_parts[:3]:
                ip_subnet_match = True
    except:
        pass
        
    # Koordinatlar arası mesafe kontrolü (Proximity buffer)
    # Mobil uygulama tarafından gönderilen GPS koordinatları veya IP tabanlı koordinatlar kullanılır
    mobile_lat = data.get('latitude') or mobile_geo.get('latitude')
    mobile_lon = data.get('longitude') or mobile_geo.get('longitude')
    web_lat = web_geo.get('latitude')
    web_lon = web_geo.get('longitude')
    
    distance_match = False
    distance_km = None
    if mobile_lat is not None and mobile_lon is not None and web_lat is not None and web_lon is not None:
        try:
            import math
            R = 6371.0  # Dünya yarıçapı (km)
            lat1_rad = math.radians(float(mobile_lat))
            lon1_rad = math.radians(float(mobile_lon))
            lat2_rad = math.radians(float(web_lat))
            lon2_rad = math.radians(float(web_lon))
            
            dlon = lon2_rad - lon1_rad
            dlat = lat2_rad - lat1_rad
            
            a = math.sin(dlat / 2)**2 + math.cos(lat1_rad) * math.cos(lat2_rad) * math.sin(dlon / 2)**2
            c = 2 * math.atan2(math.sqrt(a), math.sqrt(1 - a))
            distance_km = R * c
            
            # 150 km'ye kadar olan mesafeleri kabul et (sapmalar için buffer)
            if distance_km <= 150.0:
                distance_match = True
                logger.info(f"📍 QR Scan: Konumlar koordinat mesafesi ile eşleşti. Mesafe: {distance_km:.2f} km")
        except Exception as ex:
            logger.error(f"Mesafe hesaplama hatası: {str(ex)}")
            
    # Cihazlar eşleşiyor mu?
    # Eğer farklı şehir/ülkedelerse, subnet eşleşmiyorsa ve koordinat mesafesi 150km'den büyükse, güvensiz kabul et
    # Ancak local/test ortamlarında IP 127.0.0.1 veya özel IP ise izin ver
    is_local = (web_ip in ['127.0.0.1', '::1'] or mobile_ip in ['127.0.0.1', '::1'])
    
    if not is_local and not city_match and not ip_subnet_match and not distance_match:
        # Cihazlar eşleşmedi - QR iptal olsun
        qr_session.status = 'rejected'
        db.session.commit()
        return jsonify({
            "message": "Cihaz konumları eşleşmedi! Güvenlik nedeniyle QR iptal edildi.",
            "code": "DEVICE_MISMATCH",
            "web_info": {"city": web_geo.get('city'), "country": web_geo.get('country')},
            "mobile_info": {"city": mobile_geo.get('city'), "country": mobile_geo.get('country')},
            "distance_km": round(distance_km, 2) if distance_km is not None else None
        }), 400
        
    # Web cihaz bilgilerini parse et
    from backend.services.device_detection_service import DeviceDetector, get_device_name
    
    mobile_ua = request.headers.get('User-Agent', '')
    mobile_detected = DeviceDetector.get_device_info(mobile_ua, {'client_type': 'mobile'})

    qr_session.status = 'scanned'
    qr_session.mobile_ip = mobile_ip
    qr_session.mobile_device_name = get_device_name(mobile_detected)[:255]
    db.session.commit()
    web_ua = qr_session.web_user_agent or ''
    web_detected = DeviceDetector.get_device_info(web_ua, {'client_type': 'web'})
    web_browser = web_detected.get('browser') or 'Web Tarayıcı'
    web_os = web_detected.get('os') or 'Bilinmeyen OS'
    web_device_label = f"{web_browser} • {web_os}"

    web_location_parts = []
    if web_geo.get('city'):
        web_location_parts.append(web_geo['city'])
    if web_geo.get('country'):
        web_location_parts.append(web_geo['country'])
    web_location = ' • '.join(web_location_parts) if web_location_parts else 'Bilinmeyen Konum'

    return jsonify({
        "message": "QR başarıyla tarandı. Girişi onaylayın.",
        "status": "scanned",
        # Root level alanlar (mobil uygulama uyumluluğu için)
        "ip_address": web_ip,
        "location": web_location,
        "browser": web_browser,
        "os": web_os,
        "device": web_device_label,
        "city": web_geo.get('city', ''),
        "country": web_geo.get('country', ''),
        "isp": web_geo.get('isp', ''),
        "latitude": web_geo.get('latitude'),
        "longitude": web_geo.get('longitude'),
        # web_info objesi de korunuyor
        "web_info": {
            "ip": web_ip,
            "location": web_location,
            "city": web_geo.get('city', ''),
            "country": web_geo.get('country', ''),
            "device": web_device_label,
            "browser": web_browser,
            "os": web_os,
            "isp": web_geo.get('isp', ''),
            "latitude": web_geo.get('latitude'),
            "longitude": web_geo.get('longitude'),
        }
    }), 200


@auth_bp.route("/auth/qr/approve", methods=["POST"])
@token_required
def qr_approve(current_user):
    """Mobil istemci QR girişini onaylar veya reddeder."""
    from backend.models.user import QrLoginSession
    from backend.extensions import db, generate_token
    import secrets
    
    data = request.get_json() or {}
    qr_token = data.get('qr_token')
    confirm = data.get('confirm', True)
    
    if not qr_token:
        return jsonify({"message": "QR token gerekli"}), 400
        
    qr_session = QrLoginSession.query.filter_by(qr_token=qr_token).first()
    if not qr_session or qr_session.is_expired():
        return jsonify({"message": "QR kodun süresi dolmuş veya geçersiz."}), 400
        
    if not confirm:
        qr_session.status = 'rejected'
        db.session.commit()
        return jsonify({"message": "Giriş isteği reddedildi.", "status": "rejected"}), 200
        
    # QR girişleri 2FA'yı atlar — fiziksel cihaz onayı yeterlidir.

    # Web istemci için session oluştur (Push 2FA ile aynı zengin cihaz bilgisi yaklaşımı)
    try:
        import json as _json
        from backend.services.device_detection_service import DeviceDetector
        from backend.services.geolocation_service import GeolocationService

        web_ua = qr_session.web_user_agent or ''
        web_ip = qr_session.web_ip or '127.0.0.1'

        # ── Push 2FA ile aynı: UA → tarayıcı + OS bilgisi ──
        web_detected = DeviceDetector.get_device_info(web_ua, {'client_type': 'web'})
        web_browser = web_detected.get('browser') or 'Web Tarayıcı'
        web_os      = web_detected.get('os') or ''
        device_label = f"{web_browser} · {web_os}".strip(' ·') if web_os else web_browser

        # ── Push 2FA ile aynı: IP → konum bilgisi ──
        web_geo = GeolocationService.get_location_from_ip(web_ip) or {}
        location_parts = [p for p in [web_geo.get('city'), web_geo.get('country')] if p]
        location_str   = ', '.join(location_parts) if location_parts else ''

        # ── Push 2FA ile birebir aynı device_info JSON yapısı ──
        device_info = {
            'device_id':   f"web_qr_{secrets.token_hex(8)}",
            'client_type': 'web',
            'device_name': device_label,
            'browser':     web_browser,
            'os':          web_os,
            'ip':          web_ip,
            'location':    location_str,
            'time':        datetime.utcnow().isoformat(),
        }

        # Session oluştur — Push 2FA ile aynı çağrı imzası
        web_session, detected_device, geolocation, is_new_device, user_sessions, trust_reason = create_user_session(
            user_id=current_user.id,
            device_info=device_info,
            incoming_ip=web_ip,
            user_agent=web_ua
        )

        # client_type'ı web olarak zorla (UA kontrolünü override et)
        web_session.client_type = 'web'

        # Auth token üret
        auth_token = generate_token(current_user.id, token_type='auth', expires_in=86400, session_id=web_session.id)

        # QR oturumunu onayla
        qr_session.status        = 'approved'
        qr_session.user_id       = current_user.id
        qr_session.auth_token    = auth_token
        qr_session.email         = current_user.email
        qr_session.password_hash = current_user.password_hash

        # Son giriş bilgilerini güncelle — Push 2FA ile aynı
        current_user.last_login_date = datetime.utcnow()
        current_user.last_login_ip   = web_ip
        current_user.last_login_ua   = web_ua[:255]

        db.session.commit()

        logger.info(
            f"✅ [QR APPROVE] Onaylandı - User: {current_user.username}, "
            f"Session: {web_session.id}, Browser: {device_label}, "
            f"IP: {web_ip}, Konum: {location_str}"
        )

        # Yeni cihaz mail bildirimi (arka planda) — Push 2FA ile aynı
        trigger_new_device_login_email_async(
            current_app, current_user, web_session, detected_device, geolocation, is_new_device, user_sessions, web_ip
        )

        return jsonify({
            "message": "Giriş onaylandı.",
            "status": "approved",
            "session": {
                "id":          web_session.id,
                "device_name": web_session.device_name,
            }
        }), 200

    except Exception as e:
        db.session.rollback()
        logger.error(f"QR onaylama sırasında hata oluştu: {str(e)}")
        return jsonify({"message": "Giriş onaylanırken sistemsel bir hata oluştu."}), 500


# ==================== PUSH NOTIFICATION 2FA ====================

@auth_bp.route("/auth/push-2fa/status/<request_id>", methods=["GET"])
def check_push_2fa_status(request_id):
    """
    Push 2FA isteğinin durumunu kontrol et (Frontend polling)
    Headers: Authorization: Bearer <pending_token> (opsiyonel, public polling)
    """
    try:
        from backend.models.user import PushApprovalRequest

        push_req = PushApprovalRequest.query.filter_by(request_id=request_id).first()
        if not push_req:
            return jsonify({"message": "İstek bulunamadı"}), 404

        if push_req.is_expired() and push_req.status == 'pending':
            push_req.status = 'expired'
            db.session.commit()

        # Onaylanmışsa auth token'ı döndür
        if push_req.status == 'approved' and push_req.auth_token:
            return jsonify({
                "status": "approved",
                "token": push_req.auth_token,
                "message": "Giriş onaylandı"
            }), 200

        if push_req.status == 'rejected':
            return jsonify({
                "status": "rejected",
                "message": "Giriş reddedildi"
            }), 403

        if push_req.status == 'expired':
            return jsonify({
                "status": "expired",
                "message": "İstek süresi doldu"
            }), 410

        return jsonify({
            "status": "pending",
            "expires_in": max(0, int((push_req.expires_at - datetime.utcnow()).total_seconds())),
            "message": "Onay bekleniyor"
        }), 200

    except Exception as e:
        logger.error(f"Push 2FA status check error: {str(e)}")
        return jsonify({"message": "Hata oluştu"}), 500


@auth_bp.route("/auth/push-2fa/approve", methods=["POST"])
@token_required
def approve_push_2fa(current_user):
    """
    Mobil uygulamadan Push 2FA isteğini onayla veya reddet
    Body: { "request_id": "xxx", "action": "approve" | "reject" }
    """
    try:
        from backend.models.user import PushApprovalRequest, UserSession
        from backend.services.geolocation_service import format_location_display

        data = request.get_json() or {}
        request_id = data.get("request_id")
        action = data.get("action", "approve")

        if not request_id:
            return jsonify({"message": "Request ID gerekli"}), 400

        push_req = PushApprovalRequest.query.filter_by(request_id=request_id).first()
        if not push_req:
            return jsonify({"message": "İstek bulunamadı"}), 404

        if push_req.user_id != current_user.id:
            return jsonify({"message": "Yetkisiz erişim"}), 403

        if push_req.status != 'pending' or push_req.is_expired():
            return jsonify({"message": "İstek süresi dolmuş veya geçersiz"}), 410

        if action == "reject":
            push_req.status = 'rejected'
            push_req.responded_at = datetime.utcnow()
            db.session.commit()

            # Web tarafı kod ekranına düştüğünde kullanıcıya e-posta 2FA kodu hazır olsun.
            try:
                if current_user.is_2fa_enabled:
                    initiate_2fa(
                        current_user.id,
                        current_user.email,
                        current_user.full_name or current_user.username
                    )
            except Exception as _code_err:
                logger.warning(f"⚠️ [PUSH 2FA] Reddet sonrası 2FA kodu gönderilemedi: {_code_err}")

            logger.info(f"❌ [PUSH 2FA] Reddedildi - User: {current_user.username}, Request: {request_id}")
            return jsonify({"status": "rejected", "message": "Giriş reddedildi"}), 200

        # Onayla - Session oluştur ve auth token üret
        user = current_user
        incoming_ip = request.headers.get('X-Forwarded-For', request.remote_addr) or request.remote_addr
        user_agent = request.headers.get('User-Agent', '')

        # Cihaz bilgisi
        device_info = {}
        if push_req.device_info:
            import json
            try:
                device_info = json.loads(push_req.device_info)
            except:
                pass

        # Session oluştur
        new_session, detected_device, geolocation, is_new_device, user_sessions, trust_reason = create_user_session(
            user_id=user.id,
            device_info=device_info,
            user_agent=user_agent,
            incoming_ip=incoming_ip
        )

        # Auth token üret
        auth_token = generate_token(user.id, token_type='auth', expires_in=86400, session_id=new_session.id)

        # Push isteğini güncelle
        push_req.status = 'approved'
        push_req.auth_token = auth_token
        push_req.session_id = new_session.id
        push_req.responded_at = datetime.utcnow()

        user.last_login_date = datetime.utcnow()
        db.session.commit()

        logger.info(f"✅ [PUSH 2FA] Onaylandı - User: {user.username}, Request: {request_id}, Session: {new_session.id}")

        return jsonify({
            "status": "approved",
            "message": "Giriş onaylandı",
            "session": {
                "id": new_session.id,
                "device_name": new_session.device_name
            }
        }), 200

    except Exception as e:
        db.session.rollback()
        logger.error(f"Push 2FA approve error: {str(e)}")
        return jsonify({"message": "Onaylama sırasında hata oluştu"}), 500


@auth_bp.route("/auth/push-2fa/pending", methods=["GET"])
@token_required
def get_pending_push_2fa(current_user):
    """
    Mobil uygulama için bekleyen push 2FA isteklerini getir
    """
    try:
        from backend.models.user import PushApprovalRequest
        import json

        pending = PushApprovalRequest.query.filter_by(
            user_id=current_user.id,
            status='pending'
        ).order_by(PushApprovalRequest.created_at.desc()).all()

        result = []
        for req in pending:
            if req.is_expired():
                req.status = 'expired'
                continue
            device_info = {}
            if req.device_info:
                try:
                    device_info = json.loads(req.device_info)
                except:
                    pass
            result.append({
                "request_id": req.request_id,
                "browser": device_info.get("browser", "Bilinmeyen Tarayıcı"),
                "ip": device_info.get("ip", req.web_ip or ""),
                "location": device_info.get("location", ""),
                "time": req.created_at.isoformat() if req.created_at else "",
                "expires_in": max(0, int((req.expires_at - datetime.utcnow()).total_seconds()))
            })

        db.session.commit()
        return jsonify({
            "success": True,
            "pending": result,
            "requests": result
        }), 200

    except Exception as e:
        logger.error(f"Get pending push 2FA error: {str(e)}")
        return jsonify({"message": "Hata oluştu"}), 500


@auth_bp.route("/auth/push-2fa/toggle", methods=["POST"])
@token_required
def toggle_push_2fa(current_user):
    """
    Push 2FA'yi aç/kapat (2FA açık olmalı)
    Body: { "password": "xxx", "enabled": true | false }
    """
    try:
        data = request.get_json() or {}
        password = data.get("password")
        enabled = data.get("enabled", True)

        user = current_user
        if not user.check_password(password):
            return jsonify({"success": False, "message": "Şifre hatalı"}), 401

        if not user.is_2fa_enabled:
            return jsonify({
                "success": False,
                "message": "Önce e-posta tabanlı 2FA'yı aktif etmelisiniz"
            }), 400

        user.push_2fa_enabled = enabled
        db.session.commit()

        status_msg = "açıldı" if enabled else "kapatıldı"
        logger.info(f"📱 [PUSH 2FA] {status_msg} - User: {user.username}")

        return jsonify({
            "success": True,
            "message": f"Mobil bildirim onayı {status_msg}",
            "push_2fa_enabled": user.push_2fa_enabled
        }), 200

    except Exception as e:
        db.session.rollback()
        logger.error(f"Toggle push 2FA error: {str(e)}")
        return jsonify({"success": False, "message": "Hata oluştu"}), 500


@auth_bp.route("/auth/request-otp", methods=["POST"])
@limiter.exempt
def request_login_otp():
    """
    Kullanıcının e-posta veya kullanıcı adı ile OTP isteğinde bulunmasını sağlar.
    Body: { "method": "email" | "telegram", "identifier": "...", "turnstile_token": "..." }
    """
    try:
        from backend.models.user import User
        from backend.extensions import db
        from backend.services.two_factor_service import send_2fa_telegram, send_2fa_email
        import random
        from datetime import datetime, timedelta

        data = request.get_json() or {}
        
        # 0. Cloudflare Turnstile Verification
        turnstile_error = require_turnstile_verification(data, "otp_request")
        if turnstile_error:
            return turnstile_error

        method = data.get("method")
        identifier = str(data.get("identifier", "")).strip()

        if not method or not identifier:
            return jsonify({"success": False, "message": "Yöntem ve kullanıcı bilgisi gereklidir."}), 400

        # Kullanıcıyı bul (Email veya Kullanıcı Adı ile)
        user = User.query.filter(
            (User.email == identifier.lower()) | (User.username == identifier)
        ).first()

        if not user:
            return jsonify({"success": False, "message": "Bu kullanıcı adına veya e-postaya ait bir hesap bulunamadı."}), 404

        # Eğer Telegram ile giriş isteniyorsa, kullanıcının Telegram hesabı bağlı olmalı
        if method == "telegram":
            if not user.telegram_id:
                return jsonify({
                    "success": False, 
                    "message": "Hesabınıza bağlı bir Telegram hesabı bulunamadı. Şifresiz giriş yapabilmek için önce Telegram hesabınızı bot ile bağlamış olmalısınız."
                }), 400

        # 6 haneli OTP kodu üret
        otp_code = str(random.randint(100000, 999999))
        user.telegram_otp = otp_code
        user.telegram_otp_expires_at = datetime.utcnow() + timedelta(minutes=5)
        db.session.commit()

        # Kodu gönder
        sent = False
        if method == "telegram":
            device_info = data.get('device_info', {})
            device_name = device_info.get('device_name') or 'Web Tarayıcı'
            ip_address = resolve_client_ip(request)
            sent = send_2fa_telegram(
                telegram_id=user.telegram_id,
                name=user.full_name or user.username,
                code=otp_code,
                username=user.username,
                ip_address=ip_address,
                device_name=device_name
            )
            success_message = "Doğrulama kodu Telegram botumuz üzerinden başarıyla gönderildi."
        else:
            sent = send_2fa_email(user.email, user.full_name or user.username, otp_code)
            success_message = "Doğrulama kodu e-posta adresinize başarıyla gönderildi."

        if sent:
            return jsonify({"success": True, "message": success_message}), 200
        else:
            return jsonify({"success": False, "message": "Kod gönderilirken bir hata oluştu. Lütfen tekrar deneyin."}), 500

    except Exception as e:
        logger.error(f"request_login_otp error: {e}")
        return jsonify({"success": False, "message": "Sistem hatası oluştu."}), 500


@auth_bp.route("/auth/verify-otp", methods=["POST"])
@limiter.exempt
def verify_login_otp():
    """
    Kullanıcının gönderilen OTP kodunu doğrulamasını ve giriş yapmasını sağlar.
    Body: { "identifier": "...", "otp": "...", "device_info": {...} }
    """
    try:
        from backend.models.user import User
        from backend.extensions import db, generate_token
        from backend.routes.auth import create_user_session, trigger_new_device_login_email_async, resolve_client_ip, award_quran_points
        from datetime import datetime

        data = request.get_json() or {}
        identifier = str(data.get("identifier", "")).strip()
        otp = str(data.get("otp", "")).strip()
        device_info = data.get("device_info", {})

        if not identifier or not otp:
            return jsonify({"success": False, "message": "Kullanıcı bilgisi ve doğrulama kodu gereklidir."}), 400

        # Kullanıcıyı bul
        user = User.query.filter(
            (User.email == identifier.lower()) | (User.username == identifier)
        ).first()

        if not user:
            return jsonify({"success": False, "message": "Kullanıcı bulunamadı."}), 404

        if not user.is_active:
            return jsonify({"success": False, "message": "Hesabınız devre dışı bırakılmış."}), 403

        now = datetime.utcnow()
        if not user.telegram_otp or not user.telegram_otp_expires_at or user.telegram_otp_expires_at < now:
            return jsonify({"success": False, "message": "Geçersiz veya süresi dolmuş kod."}), 400

        if user.telegram_otp != otp:
            return jsonify({"success": False, "message": "Girdiğiniz kod yanlıştır."}), 400

        # Kod doğru, sıfırla
        user.telegram_otp = None
        user.telegram_otp_expires_at = None
        
        # Giriş Başarılı - Oturum oluştur ve token üret
        incoming_ip = resolve_client_ip(request)
        user_agent = request.headers.get('User-Agent', '')
        
        # Web/Mobil tespiti ve oturum oluşturma
        new_session, detected_device, geolocation, is_new_device, user_sessions, trust_reason = create_user_session(
            user.id, device_info, incoming_ip, user_agent
        )
        
        # Son giriş bilgilerini güncelle
        last_login = user.last_login_date
        user.last_login_date = datetime.utcnow()
        user.last_login_ua = user_agent[:255]
        user.last_login_ip = incoming_ip
        
        # Günlük giriş puanı
        if not last_login or last_login.date() < datetime.utcnow().date():
            award_quran_points(user, 10, db)
            
        db.session.commit()
        
        # Auth token oluştur
        token = generate_token(user.id, token_type='auth', expires_in=86400, session_id=new_session.id)
        
        # Yeni cihaz bildirimi gönder
        trigger_new_device_login_email_async(
            current_app, user, new_session, detected_device, geolocation, is_new_device, user_sessions, incoming_ip
        )

        logger.info(f"✅ [OTP LOGIN] Giriş başarılı - User: {user.username}, Session ID: {new_session.id}")
        return jsonify({
            "success": True,
            "message": "Giriş başarılı",
            "token": token,
            "session_id": new_session.id,
            "user": user.to_dict(include_private=True)
        }), 200

    except Exception as e:
        db.session.rollback()
        logger.error(f"verify_login_otp error: {e}")
        return jsonify({"success": False, "message": "Giriş sırasında bir hata oluştu."}), 500