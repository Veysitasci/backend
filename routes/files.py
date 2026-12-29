# -*- coding: utf-8 -*-
"""
File Download Routes - Güvenli dosya indirme
Kuran verileri, üniversite verileri vb. için
"""
from flask import Blueprint, send_file, jsonify, request
import os
import hashlib
import logging
from backend.utils.decorators import token_required
from backend.utils.security import require_api_key, validate_file
from backend.config import Config

logger = logging.getLogger(__name__)

files_bp = Blueprint('files_bp', __name__, url_prefix='/api/files')

# Dosya yolları
FILES_DIR = os.path.join(os.path.dirname(os.path.dirname(os.path.dirname(__file__))), 'assets')
QURAN_DATA_FILE = os.path.join(FILES_DIR, 'quran', 'ayetler.json')
UNIVERSITIES_DATA_FILE = os.path.join(FILES_DIR, 'data', 'universities-data.json')
QURAN_LOADER_FILE = os.path.join(FILES_DIR, 'quran', 'quran-loader.json')


def calculate_file_hash(file_path: str) -> str:
    """Dosya SHA-256 hash'ini hesapla"""
    sha256_hash = hashlib.sha256()
    try:
        with open(file_path, "rb") as f:
            for byte_block in iter(lambda: f.read(4096), b""):
                sha256_hash.update(byte_block)
        return sha256_hash.hexdigest()
    except Exception as e:
        logger.error(f"Hash hesaplama hatası: {e}")
        return ""


@files_bp.route('/quran-data', methods=['GET'])
@token_required
def get_quran_data(current_user):
    """
    Kuran verilerini indir
    JWT token gerektirir
    """
    try:
        if not os.path.exists(QURAN_DATA_FILE):
            return jsonify({'error': 'Dosya bulunamadı'}), 404
        
        # Dosya hash'ini hesapla
        file_hash = calculate_file_hash(QURAN_DATA_FILE)
        
        return send_file(
            QURAN_DATA_FILE,
            as_attachment=True,
            download_name='ayetler.json',
            mimetype='application/json'
        ), 200, {
            'X-File-Hash': file_hash,
            'X-File-Size': str(os.path.getsize(QURAN_DATA_FILE))
        }
    except Exception as e:
        logger.error(f"Kuran verisi indirme hatası: {e}")
        return jsonify({'error': 'Dosya indirilemedi'}), 500


@files_bp.route('/universities-data', methods=['GET'])
@token_required
def get_universities_data(current_user):
    """
    Üniversite verilerini indir
    JWT token gerektirir
    """
    try:
        if not os.path.exists(UNIVERSITIES_DATA_FILE):
            return jsonify({'error': 'Dosya bulunamadı'}), 404
        
        file_hash = calculate_file_hash(UNIVERSITIES_DATA_FILE)
        
        return send_file(
            UNIVERSITIES_DATA_FILE,
            as_attachment=True,
            download_name='universities-data.json',
            mimetype='application/json'
        ), 200, {
            'X-File-Hash': file_hash,
            'X-File-Size': str(os.path.getsize(UNIVERSITIES_DATA_FILE))
        }
    except Exception as e:
        logger.error(f"Üniversite verisi indirme hatası: {e}")
        return jsonify({'error': 'Dosya indirilemedi'}), 500


@files_bp.route('/quran-loader', methods=['GET'])
@token_required
def get_quran_loader(current_user):
    """
    Kuran loader verilerini indir
    JWT token gerektirir
    """
    try:
        if not os.path.exists(QURAN_LOADER_FILE):
            return jsonify({'error': 'Dosya bulunamadı'}), 404
        
        file_hash = calculate_file_hash(QURAN_LOADER_FILE)
        
        return send_file(
            QURAN_LOADER_FILE,
            as_attachment=True,
            download_name='quran-loader.json',
            mimetype='application/json'
        ), 200, {
            'X-File-Hash': file_hash,
            'X-File-Size': str(os.path.getsize(QURAN_LOADER_FILE))
        }
    except Exception as e:
        logger.error(f"Kuran loader indirme hatası: {e}")
        return jsonify({'error': 'Dosya indirilemedi'}), 500


@files_bp.route('/checksum/<filename>', methods=['GET'])
@token_required
def get_file_checksum(current_user, filename: str):
    """
    Dosya hash'ini döndür (doğrulama için)
    """
    file_map = {
        'ayetler.json': QURAN_DATA_FILE,
        'universities-data.json': UNIVERSITIES_DATA_FILE,
        'quran-loader.json': QURAN_LOADER_FILE,
    }
    
    if filename not in file_map:
        return jsonify({'error': 'Geçersiz dosya adı'}), 400
    
    file_path = file_map[filename]
    
    if not os.path.exists(file_path):
        return jsonify({'error': 'Dosya bulunamadı'}), 404
    
    file_hash = calculate_file_hash(file_path)
    file_size = os.path.getsize(file_path)
    
    return jsonify({
        'filename': filename,
        'hash': file_hash,
        'size': file_size,
        'algorithm': 'SHA-256'
    }), 200

