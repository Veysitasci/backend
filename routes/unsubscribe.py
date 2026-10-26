# -*- coding: utf-8 -*-
"""
Unsubscribe Routes - Email bildirimlerinden çıkış
"""
from flask import Blueprint, request, jsonify, render_template_string
from backend.services.email_service import generate_unsubscribe_token
from backend.models.user import User
from backend.extensions import db
import jwt
import os
import logging

logger = logging.getLogger(__name__)

unsubscribe_bp = Blueprint('unsubscribe_bp', __name__, url_prefix='/api')

SECRET_KEY = os.environ.get("SECRET_KEY", "dev-secret-key")


@unsubscribe_bp.route("/unsubscribe", methods=["GET"])
def unsubscribe():
    """
    Email bildirimlerinden çıkış
    Query: ?token=<jwt_token>
    """
    try:
        token = request.args.get("token")
        
        if not token:
            return render_template_string("""
            <!DOCTYPE html>
            <html>
            <head>
                <meta charset="UTF-8">
                <title>Geçersiz İstek</title>
                <style>
                    body { font-family: Arial, sans-serif; text-align: center; padding: 50px; }
                    .error { color: #b93a3a; }
                </style>
            </head>
            <body>
                <h1 class="error">❌ Geçersiz İstek</h1>
                <p>Token bulunamadı.</p>
            </body>
            </html>
            """), 400
        
        # Token'ı doğrula
        try:
            decoded = jwt.decode(token, SECRET_KEY, algorithms=["HS256"])
        except jwt.ExpiredSignatureError:
            return render_template_string("""
            <!DOCTYPE html>
            <html>
            <head>
                <meta charset="UTF-8">
                <title>Token Süresi Dolmuş</title>
                <style>
                    body { font-family: Arial, sans-serif; text-align: center; padding: 50px; }
                    .error { color: #b93a3a; }
                </style>
            </head>
            <body>
                <h1 class="error">⏰ Token Süresi Dolmuş</h1>
                <p>Bu bağlantının süresi dolmuş. Lütfen yeni bir bağlantı isteyin.</p>
            </body>
            </html>
            """), 400
        except jwt.InvalidTokenError:
            return render_template_string("""
            <!DOCTYPE html>
            <html>
            <head>
                <meta charset="UTF-8">
                <title>Geçersiz Token</title>
                <style>
                    body { font-family: Arial, sans-serif; text-align: center; padding: 50px; }
                    .error { color: #b93a3a; }
                </style>
            </head>
            <body>
                <h1 class="error">❌ Geçersiz Token</h1>
                <p>Bu bağlantı geçersiz.</p>
            </body>
            </html>
            """), 400
        
        if decoded.get("type") != "unsubscribe":
            return render_template_string("""
            <!DOCTYPE html>
            <html>
            <head>
                <meta charset="UTF-8">
                <title>Geçersiz Token Tipi</title>
                <style>
                    body { font-family: Arial, sans-serif; text-align: center; padding: 50px; }
                    .error { color: #b93a3a; }
                </style>
            </head>
            <body>
                <h1 class="error">❌ Geçersiz Token</h1>
                <p>Bu token unsubscribe için kullanılamaz.</p>
            </body>
            </html>
            """), 400
        
        # Kullanıcıyı bul
        user_id = int(decoded.get("sub"))
        user = db.session.get(User, user_id)
        
        if not user:
            return render_template_string("""
            <!DOCTYPE html>
            <html>
            <head>
                <meta charset="UTF-8">
                <title>Kullanıcı Bulunamadı</title>
                <style>
                    body { font-family: Arial, sans-serif; text-align: center; padding: 50px; }
                    .error { color: #b93a3a; }
                </style>
            </head>
            <body>
                <h1 class="error">❌ Kullanıcı Bulunamadı</h1>
                <p>Hesabınız bulunamadı.</p>
            </body>
            </html>
            """), 404
        
        # Email bildirimlerini kapat
        user.email_notifications_enabled = False
        db.session.commit()
        
        logger.info(f"User {user.email} unsubscribed from email notifications")
        
        return render_template_string("""
        <!DOCTYPE html>
        <html>
        <head>
            <meta charset="UTF-8">
            <title>Başarılı</title>
            <style>
                body { 
                    font-family: 'Georgia', 'Times New Roman', serif;
                    background: linear-gradient(135deg, #f9f7f2 0%, #e8e4d9 100%);
                    display: flex;
                    justify-content: center;
                    align-items: center;
                    min-height: 100vh;
                    margin: 0;
                    padding: 20px;
                }
                .container {
                    background: white;
                    padding: 50px 40px;
                    border-radius: 12px;
                    box-shadow: 0 10px 40px rgba(0,0,0,0.1);
                    text-align: center;
                    max-width: 500px;
                    width: 100%;
                    border-top: 6px solid #1f4e3d;
                }
                .icon { font-size: 64px; margin-bottom: 20px; }
                h1 { color: #1f4e3d; margin-bottom: 20px; font-size: 28px; }
                p { color: #555; line-height: 1.8; font-size: 16px; }
            </style>
        </head>
        <body>
            <div class="container">
                <div class="icon">✅</div>
                <h1>Başarılı</h1>
                <p>Email bildirimlerinden başarıyla çıktınız. Artık size email gönderilmeyecek.</p>
                <p style="margin-top: 30px; font-size: 14px; color: #999;">
                    İsterseniz ayarlardan tekrar açabilirsiniz.
                </p>
            </div>
        </body>
        </html>
        """), 200
        
    except Exception as e:
        db.session.rollback()
        logger.error(f"Unsubscribe error: {e}")
        return render_template_string("""
        <!DOCTYPE html>
        <html>
        <head>
            <meta charset="UTF-8">
            <title>Hata</title>
            <style>
                body { font-family: Arial, sans-serif; text-align: center; padding: 50px; }
                .error { color: #b93a3a; }
            </style>
        </head>
        <body>
            <h1 class="error">❌ Hata</h1>
            <p>Bir hata oluştu. Lütfen daha sonra tekrar deneyin.</p>
        </body>
        </html>
        """), 500

