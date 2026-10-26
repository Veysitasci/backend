# -*- coding: utf-8 -*-
"""
CAPTCHA Routes - Backend CAPTCHA endpoint'leri
"""
from flask import Blueprint, request, jsonify
from backend.services.captcha_service import create_captcha, verify_captcha, get_captcha_info
import logging

logger = logging.getLogger(__name__)

captcha_bp = Blueprint('captcha_bp', __name__, url_prefix='/api')


@captcha_bp.route("/captcha/create", methods=["POST"])
def create_captcha_endpoint():
    """CAPTCHA oluştur"""
    try:
        data = request.get_json(silent=True) or {}
        session_id = data.get("sessionId")
        
        result = create_captcha(session_id)
        
        return jsonify({
            "success": True,
            "sessionId": result["sessionId"],
            "image": result["image"],
            "expiresIn": result["expiresIn"]
        }), 200
        
    except Exception as e:
        logger.error(f"Create captcha error: {str(e)}")
        return jsonify({"message": "Hata oluştu", "error": str(e)}), 500


@captcha_bp.route("/captcha/verify", methods=["POST"])
def verify_captcha_endpoint():
    """CAPTCHA doğrula"""
    try:
        data = request.get_json()
        session_id = data.get("sessionId")
        code = data.get("code")
        
        if not session_id or not code:
            return jsonify({
                "success": False,
                "message": "Session ID ve kod gerekli"
            }), 400
        
        is_valid = verify_captcha(session_id, code)
        
        return jsonify({
            "success": is_valid,
            "message": "CAPTCHA doğrulandı" if is_valid else "CAPTCHA kodu hatalı"
        }), 200 if is_valid else 400
        
    except Exception as e:
        logger.error(f"Verify captcha error: {str(e)}")
        return jsonify({"message": "Hata oluştu", "error": str(e)}), 500

