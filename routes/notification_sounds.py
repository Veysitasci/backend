"""
Bildirim Sesleri API
Namaz vakitleri için özelleştirilmiş bildirim seslerini yönetir.
Dosyalar: backend/uploads/notife_sounds/{sabah,gunes,oglen,ikindi,aksam,yatsi}/*.mp3
"""

import os
from flask import Blueprint, jsonify, send_from_directory, request

notification_sounds_bp = Blueprint('notification_sounds', __name__)

# Ses dosyaları klasörü
SOUNDS_FOLDER = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), 'uploads', 'notife_sounds')

# Vakit klasör isimleri (Türkçe karaktersiz - dosya sistemi uyumlu)
PRAYER_FOLDERS = ['sabah', 'gunes', 'oglen', 'ikindi', 'aksam', 'yatsi']


@notification_sounds_bp.route('/api/notification-sounds', methods=['GET'])
def get_all_sounds():
    """Tüm vakitler için mevcut sesleri listele"""
    try:
        result = {}
        
        for folder in PRAYER_FOLDERS:
            folder_path = os.path.join(SOUNDS_FOLDER, folder)
            if os.path.exists(folder_path) and os.path.isdir(folder_path):
                sounds = []
                for filename in os.listdir(folder_path):
                    if filename.endswith('.mp3'):
                        file_path = os.path.join(folder_path, filename)
                        file_size = os.path.getsize(file_path)
                        
                        sounds.append({
                            'id': f"{folder}_{filename}",
                            'filename': filename,
                            'name': filename.replace('.mp3', '').replace('_', ' ').title(),
                            'size': file_size,
                            'sizeFormatted': format_size(file_size),
                            'url': f"/uploads/notife_sounds/{folder}/{filename}"
                        })
                
                result[folder] = sounds
            else:
                result[folder] = []
        
        return jsonify({
            'success': True,
            'sounds': result
        })
    except Exception as e:
        return jsonify({
            'success': False,
            'error': str(e)
        }), 500


@notification_sounds_bp.route('/api/notification-sounds/<prayer>', methods=['GET'])
def get_prayer_sounds(prayer):
    """Belirli bir vakit için mevcut sesleri listele"""
    try:
        if prayer not in PRAYER_FOLDERS:
            return jsonify({
                'success': False,
                'error': f'Geçersiz vakit: {prayer}. Geçerli vakitler: {", ".join(PRAYER_FOLDERS)}'
            }), 400
        
        folder_path = os.path.join(SOUNDS_FOLDER, prayer)
        
        if not os.path.exists(folder_path) or not os.path.isdir(folder_path):
            return jsonify({
                'success': True,
                'prayer': prayer,
                'sounds': []
            })
        
        sounds = []
        for filename in os.listdir(folder_path):
            if filename.endswith('.mp3'):
                file_path = os.path.join(folder_path, filename)
                file_size = os.path.getsize(file_path)
                
                sounds.append({
                    'id': f"{prayer}_{filename}",
                    'filename': filename,
                    'name': filename.replace('.mp3', '').replace('_', ' ').title(),
                    'size': file_size,
                    'sizeFormatted': format_size(file_size),
                    'url': f"/uploads/notife_sounds/{prayer}/{filename}"
                })
        
        return jsonify({
            'success': True,
            'prayer': prayer,
            'sounds': sounds
        })
    except Exception as e:
        return jsonify({
            'success': False,
            'error': str(e)
        }), 500


@notification_sounds_bp.route('/uploads/notife_sounds/<prayer>/<filename>')
def serve_sound_file(prayer, filename):
    """Ses dosyasını serve et - CORS destekli"""
    try:
        if prayer not in PRAYER_FOLDERS:
            return jsonify({'error': 'Geçersiz vakit'}), 404
        
        folder_path = os.path.join(SOUNDS_FOLDER, prayer)
        file_path = os.path.join(folder_path, filename)
        
        if not os.path.exists(file_path):
            return jsonify({'error': 'Dosya bulunamadı'}), 404
        
        # Ses dosyasını serve et
        response = send_from_directory(folder_path, filename, mimetype='audio/mpeg')
        
        # CORS headers ekle (mobil uygulamalar için)
        response.headers['Access-Control-Allow-Origin'] = '*'
        response.headers['Access-Control-Allow-Methods'] = 'GET, OPTIONS'
        response.headers['Access-Control-Allow-Headers'] = 'Content-Type, X-App-Client, X-App-Token'
        response.headers['Cache-Control'] = 'public, max-age=604800'  # 1 hafta cache
        
        return response
    except Exception as e:
        return jsonify({'error': str(e)}), 500


def format_size(size_bytes):
    """Dosya boyutunu formatla"""
    if size_bytes < 1024:
        return f"{size_bytes} B"
    elif size_bytes < 1024 * 1024:
        return f"{size_bytes / 1024:.1f} KB"
    else:
        return f"{size_bytes / (1024 * 1024):.1f} MB"
