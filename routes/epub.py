# -*- coding: utf-8 -*-
"""
EPUB routes - Kur'an e-kitap dosyasını serve eder
Dosya: backend/uploads/quran-epub/Kur'an-i Kerim ve Meali.epub
"""

from flask import Blueprint, send_from_directory, jsonify, current_app
import os

epub_bp = Blueprint('epub', __name__)

# EPUB dosyaları klasörü
EPUB_FOLDER = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), 'uploads', 'quran-epub')
EPUB_FILENAME = "Kur'an-i Kerim ve Meali.epub"


@epub_bp.route('/api/epub/quran', methods=['GET'])
def serve_quran_epub():
    """
    Kur'an EPUB dosyasını serve eder
    """
    try:
        file_path = os.path.join(EPUB_FOLDER, EPUB_FILENAME)
        if not os.path.exists(file_path):
            return jsonify({'error': 'EPUB file not found'}), 404
        
        return send_from_directory(
            EPUB_FOLDER,
            EPUB_FILENAME,
            mimetype='application/epub+zip',
            as_attachment=True,
            download_name='kuran-meal.epub'
        )
        
    except Exception as e:
        current_app.logger.error(f"[EPUB] Error serving epub: {e}")
        return jsonify({'error': 'Failed to serve epub file'}), 500


@epub_bp.route('/api/epub/quran/info', methods=['GET'])
def get_epub_info():
    """
    EPUB dosya bilgilerini döndürür
    """
    try:
        file_path = os.path.join(EPUB_FOLDER, EPUB_FILENAME)
        
        if not os.path.exists(file_path):
            return jsonify({
                'exists': False,
                'error': 'EPUB file not found'
            }), 404
        
        file_size = os.path.getsize(file_path)
        
        return jsonify({
            'exists': True,
            'filename': EPUB_FILENAME,
            'size': file_size,
            'sizeFormatted': f"{file_size / (1024*1024):.1f} MB" if file_size > 1024*1024 else f"{file_size / 1024:.1f} KB",
            'downloadUrl': '/api/epub/quran',
            'title': "Kur'an-ı Kerim ve Meali",
            'description': "Arapça metin ve Türkçe meal içeren e-kitap"
        })
        
    except Exception as e:
        current_app.logger.error(f"[EPUB] Error getting info: {e}")
        return jsonify({'error': 'Failed to get epub info'}), 500


@epub_bp.route('/api/epub/quran/check', methods=['GET'])
def check_epub_exists():
    """
    EPUB dosyasının var olup olmadığını kontrol eder
    """
    try:
        file_path = os.path.join(EPUB_FOLDER, EPUB_FILENAME)
        exists = os.path.exists(file_path)
        
        return jsonify({
            'exists': exists,
            'filename': EPUB_FILENAME if exists else None
        })
        
    except Exception as e:
        current_app.logger.error(f"[EPUB] Error checking epub: {e}")
        return jsonify({'error': 'Failed to check epub file'}), 500
