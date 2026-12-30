# -*- coding: utf-8 -*-
"""
Dolunay Digital mobil uygulamasının girişi.

Uygulama şifre görmez ve içinde gizli anahtar taşımaz (OAuth'taki PKCE yöntemi):
    1. Uygulama rastgele bir "verifier" üretir, SHA-256 özetini (challenge) sitedeki
       /app-login sayfasına gönderir. Kullanıcı orada her zamanki gibi giriş yapıp onaylar.
    2. Site /api/auth/app/approve ile tek kullanımlık, 2 dakikalık bir kod alır ve
       dolunaydigital://auth adresiyle uygulamaya döner.
    3. Uygulama kodu ve verifier'ı /api/auth/app/token adresine verir; oturumunu ve
       kullanıcının API anahtarını alır. Kodu ele geçiren başka biri verifier'ı bilemez.
"""

import base64
import hashlib
import hmac
import logging
import re
import secrets
from datetime import datetime, timedelta

import jwt
from flask import Blueprint, current_app, jsonify, request

from backend.extensions import db, generate_token, limiter
from backend.models.user import User, UserSession
from backend.routes.auth import create_user_session, resolve_client_ip
from backend.services.email_service import _get_public_base_url
from backend.utils.decorators import token_required

logger = logging.getLogger(__name__)

app_login_bp = Blueprint("app_login", __name__, url_prefix="/api/auth/app")

CLIENT_TYPE = "api_app"
CODE_TYPE = "app_code"
CODE_SECONDS = 120
SESSION_SECONDS = 30 * 24 * 3600
PENDING = "app_login_pending"

_CHALLENGE = re.compile(r"[A-Za-z0-9_-]{43}")
_VERIFIER = re.compile(r"[A-Za-z0-9._~-]{43,128}")


def _challenge_of(verifier: str) -> str:
    digest = hashlib.sha256(verifier.encode("ascii")).digest()
    return base64.urlsafe_b64encode(digest).rstrip(b"=").decode("ascii")


def _new_key(user) -> None:
    user.api_key = "fikir-" + secrets.token_hex(32)


def _config(user) -> dict:
    """Uygulamanın kendini ayarlaması için gereken her şey."""
    return {
        "user": {
            "id": user.id,
            "username": user.username,
            "fullName": user.full_name,
            "email": user.email,
        },
        "api": {
            "baseUrl": _get_public_base_url() + "/api",
            "keyHeader": "X-Fikir-Token",
            "apiKey": user.api_key,
        },
    }


def _reply(payload, status=200):
    response = jsonify(payload)
    response.headers["Cache-Control"] = "no-store"
    return response, status


def _app_session(user_id):
    """İstek bu uygulamanın oturumuyla mı geldi? Site oturumları bu adresleri kullanamaz."""
    session = db.session.get(UserSession, getattr(request, "session_id", None) or 0)
    return session if session and session.user_id == user_id and session.client_type == CLIENT_TYPE else None


@app_login_bp.route("/approve", methods=["POST"])
@limiter.limit("10 per minute")
@token_required
def approve(current_user):
    """Sitede giriş yapmış kullanıcı uygulamayı onaylar. Body: { challenge }"""
    challenge = (request.get_json(silent=True) or {}).get("challenge")
    if not isinstance(challenge, str) or not _CHALLENGE.fullmatch(challenge):
        return _reply({"message": "Uygulama bağlantısı geçersiz. Uygulamadan yeniden deneyin."}, 400)
    if not current_user.is_active:
        return _reply({"message": "Hesap aktif değil"}, 403)

    session = create_user_session(
        current_user.id, {"client_type": "web"}, resolve_client_ip(request), request.headers.get("User-Agent", "")
    )[0]
    session.client_type = CLIENT_TYPE
    session.device_name = "Dolunay Digital uygulaması"
    session.is_active = False
    session.logout_reason = PENDING
    db.session.commit()

    code = jwt.encode({
        "sub": str(current_user.id),
        "type": CODE_TYPE,
        "sid": session.id,
        "challenge": challenge,
        "exp": datetime.utcnow() + timedelta(seconds=CODE_SECONDS),
    }, current_app.config["SECRET_KEY"], algorithm="HS256")
    return _reply({"code": code, "expiresIn": CODE_SECONDS})


@app_login_bp.route("/token", methods=["POST"])
@limiter.limit("10 per minute")
def token():
    """Kodu oturuma ve API ayarlarına çevirir. Body: { code, verifier }"""
    data = request.get_json(silent=True) or {}
    code, verifier = data.get("code"), data.get("verifier")
    invalid = {"message": "Giriş kodu geçersiz veya süresi dolmuş. Yeniden giriş yapın."}

    if not isinstance(code, str) or not isinstance(verifier, str) or not _VERIFIER.fullmatch(verifier):
        return _reply(invalid, 400)
    try:
        payload = jwt.decode(code, current_app.config["SECRET_KEY"], algorithms=["HS256"])
    except jwt.InvalidTokenError:
        return _reply(invalid, 400)
    if payload.get("type") != CODE_TYPE or not hmac.compare_digest(payload["challenge"], _challenge_of(verifier)):
        return _reply(invalid, 400)

    user = db.session.get(User, int(payload["sub"]))
    if not user or not user.is_active:
        return _reply(invalid, 400)

    # Tek sorguda kullanıldı işaretlenir: aynı kod iki kez kabul edilmez
    used = UserSession.query.filter_by(
        id=payload["sid"], user_id=user.id, client_type=CLIENT_TYPE, is_active=False, logout_reason=PENDING
    ).update({"is_active": True, "logout_reason": None}, synchronize_session=False)
    if not used:
        db.session.rollback()
        return _reply(invalid, 400)

    if not user.api_key:
        _new_key(user)
    db.session.commit()

    logger.info(f"[APP LOGIN] Uygulama bağlandı - User: {user.id}")
    return _reply({
        "token": generate_token(user.id, expires_in=SESSION_SECONDS, session_id=payload["sid"]),
        "expiresIn": SESSION_SECONDS,
        **_config(user),
    })


@app_login_bp.route("/config", methods=["GET"])
@limiter.limit("60 per minute")
@token_required
def config(current_user):
    """Güncel ayarlar. Anahtar sitede yenilendiyse uygulama yenisini buradan alır."""
    if not _app_session(current_user.id) or not current_user.is_active:
        return _reply({"message": "Yeniden giriş yapın"}, 401)
    return _reply(_config(current_user))


@app_login_bp.route("/key", methods=["POST"])
@limiter.limit("5 per minute")
@token_required
def renew_key(current_user):
    """API anahtarını yeniler; eski anahtar o anda çalışmaz olur."""
    if not _app_session(current_user.id) or not current_user.is_active:
        return _reply({"message": "Yeniden giriş yapın"}, 401)
    _new_key(current_user)
    db.session.commit()
    return _reply(_config(current_user), 201)


@app_login_bp.route("/logout", methods=["POST"])
@token_required
def logout(current_user):
    session = _app_session(current_user.id)
    if session:
        session.is_active = False
        session.logout_reason = "app_logout"
        db.session.commit()
    return _reply({"message": "Çıkış yapıldı"})
