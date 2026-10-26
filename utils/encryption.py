# -*- coding: utf-8 -*-
"""
PostgreSQL pgcrypto Encryption Helper
Field-level encryption için Python wrapper
"""
import os
import logging
from sqlalchemy import text
from backend.extensions import db

logger = logging.getLogger(__name__)

# Encryption key - .env dosyasından okunmalı
# Production'da AWS KMS, HashiCorp Vault kullanılmalı
ENCRYPTION_KEY = os.getenv('ENCRYPTION_KEY', 'default-change-in-production-very-secret-key')


class EncryptionService:
    """
    PostgreSQL pgcrypto extension kullanarak field-level encryption
    
    Kullanım:
        # Encrypt
        encrypted = EncryptionService.encrypt('05551234567')
        
        # Decrypt
        decrypted = EncryptionService.decrypt(encrypted)
        
        # Database'e kaydet
        user.phone_encrypted = encrypted
        db.session.commit()
    """
    
    @staticmethod
    def encrypt(plaintext: str) -> bytes:
        """
        String'i encrypt et
        
        Args:
            plaintext: Şifrelenecek metin
            
        Returns:
            bytes: Encrypted data (BYTEA)
        """
        if not plaintext:
            return None
        
        try:
            # PostgreSQL encrypt_data() fonksiyonunu çağır
            result = db.session.execute(
                text("SELECT encrypt_data(:data, :key)"),
                {'data': plaintext, 'key': ENCRYPTION_KEY}
            ).scalar()
            
            return result
        except Exception as e:
            logger.error(f"Encryption error: {e}")
            raise
    
    @staticmethod
    def decrypt(encrypted_data: bytes) -> str:
        """
        Encrypted data'yı decrypt et
        
        Args:
            encrypted_data: Şifreli veri (BYTEA)
            
        Returns:
            str: Decrypted plaintext
        """
        if not encrypted_data:
            return None
        
        try:
            # PostgreSQL decrypt_data() fonksiyonunu çağır
            result = db.session.execute(
                text("SELECT decrypt_data(:encrypted, :key)"),
                {'encrypted': encrypted_data, 'key': ENCRYPTION_KEY}
            ).scalar()
            
            return result
        except Exception as e:
            logger.error(f"Decryption error: {e}")
            return None  # Decryption hatası durumunda None döndür
    
    @staticmethod
    def log_access(user_id: int, accessed_user_id: int, data_type: str, 
                   ip_address: str, purpose: str = None):
        """
        Hassas veriye erişimi logla (GDPR compliance)
        
        Args:
            user_id: Erişim yapan kullanıcı ID
            accessed_user_id: Verisi erişilen kullanıcı ID
            data_type: Veri tipi ('phone', 'address', 'national_id')
            ip_address: IP adresi
            purpose: Erişim amacı (opsiyonel)
        """
        try:
            db.session.execute(
                text("""
                    INSERT INTO data_access_log 
                    (user_id, accessed_user_id, data_type, ip_address, purpose)
                    VALUES (:user_id, :accessed_user_id, :data_type, :ip_address, :purpose)
                """),
                {
                    'user_id': user_id,
                    'accessed_user_id': accessed_user_id,
                    'data_type': data_type,
                    'ip_address': ip_address,
                    'purpose': purpose
                }
            )
            db.session.commit()
        except Exception as e:
            logger.error(f"Access log error: {e}")
            db.session.rollback()


# Convenience functions
def encrypt_phone(phone: str) -> bytes:
    """Telefon numarasını encrypt et"""
    return EncryptionService.encrypt(phone)


def decrypt_phone(encrypted: bytes) -> str:
    """Telefon numarasını decrypt et"""
    return EncryptionService.decrypt(encrypted)


def encrypt_address(address: str) -> bytes:
    """Adres bilgisini encrypt et"""
    return EncryptionService.encrypt(address)


def decrypt_address(encrypted: bytes) -> str:
    """Adres bilgisini decrypt et"""
    return EncryptionService.decrypt(encrypted)


def encrypt_national_id(national_id: str) -> bytes:
    """Kimlik numarasını encrypt et"""
    return EncryptionService.encrypt(national_id)


def decrypt_national_id(encrypted: bytes) -> str:
    """Kimlik numarasını decrypt et"""
    return EncryptionService.decrypt(encrypted)


# Örnek kullanım (route içinde)
"""
from backend.utils.encryption import EncryptionService, encrypt_phone, decrypt_phone
from flask import request

@app.route('/api/user/update-phone', methods=['POST'])
@token_required
def update_phone(user):
    data = request.get_json()
    phone = data.get('phone')
    
    # Telefonu encrypt et
    encrypted_phone = encrypt_phone(phone)
    
    # Database'e kaydet
    user.phone_encrypted = encrypted_phone
    db.session.commit()
    
    # Erişimi logla
    EncryptionService.log_access(
        user_id=user.id,
        accessed_user_id=user.id,
        data_type='phone',
        ip_address=request.remote_addr,
        purpose='phone_update'
    )
    
    return jsonify({'message': 'Phone updated successfully'})


@app.route('/api/admin/user/<int:user_id>/phone', methods=['GET'])
@admin_required
def get_user_phone(admin_user, user_id):
    user = User.query.get(user_id)
    
    # Decrypt et
    phone = decrypt_phone(user.phone_encrypted)
    
    # Admin erişimini logla (GDPR)
    EncryptionService.log_access(
        user_id=admin_user.id,
        accessed_user_id=user.id,
        data_type='phone',
        ip_address=request.remote_addr,
        purpose='admin_view'
    )
    
    return jsonify({'phone': phone})
"""
