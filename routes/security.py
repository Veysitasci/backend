# -*- coding: utf-8 -*-
"""
Security Routes - Handles bot protection and other security checks
"""
from flask import Blueprint, request, jsonify
from backend.services.cloudflare_service import verify_turnstile_token
import logging

logger = logging.getLogger(__name__)

security_bp = Blueprint('security_bp', __name__, url_prefix='/api/security')

@security_bp.route("/verify-turnstile", methods=["POST"])
def verify_turnstile():
    """Verify Cloudflare Turnstile token"""
    try:
        data = request.get_json()
        token = data.get("token")
        
        if not token:
            return jsonify({
                "success": False, 
                "message": "Token eksik"
            }), 400
            
        # Get client IP
        client_ip = request.remote_addr
        if request.headers.get('CF-Connecting-IP'):
            client_ip = request.headers.get('CF-Connecting-IP')
        elif request.headers.get('X-Forwarded-For'):
            client_ip = request.headers.get('X-Forwarded-For').split(',')[0].strip()
            
        result = verify_turnstile_token(token, client_ip)
        
        if result.get("success"):
            return jsonify({
                "success": True,
                "message": "Doğrulama başarılı"
            }), 200
        else:
            return jsonify({
                "success": False,
                "message": "Doğrulama başarısız",
                "errors": result.get("error-codes", [])
            }), 400
            
    except Exception as e:
        logger.error(f"Turnstile verification route error: {str(e)}")
        return jsonify({
            "success": False, 
            "message": "Sunucu hatası",
            "error": str(e)
        }), 500
