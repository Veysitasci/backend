"""
Bildirim Sesleri API
Namaz vakitleri için özelleştirilmiş bildirim seslerini yönetir.
Dosyalar: backend/uploads/notife_sounds/{sabah,gunes,oglen,ikindi,aksam,yatsi}/*.mp3
Serverless ortamda (uploads/ yoksa) data/notification_sounds_manifest.json + R2/HF CDN redirect kullanır.
"""

import json
import os
from flask import Blueprint, jsonify, send_from_directory, redirect
from backend.services.r2_storage import build_r2_url, build_public_static_url

notification_sounds_bp = Blueprint('notification_sounds', __name__)

BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SOUNDS_FOLDER = os.path.join(BASE_DIR, 'uploads', 'notife_sounds')
MANIFEST_PATH = os.path.join(BASE_DIR, 'data', 'notification_sounds_manifest.json')
PRAYER_FOLDERS = ['sabah', 'gunes', 'oglen', 'ikindi', 'aksam', 'yatsi']

_manifest_cache = None


def _load_manifest():
    global _manifest_cache
    if _manifest_cache is not None:
        return _manifest_cache
    try:
        if os.path.exists(MANIFEST_PATH):
            with open(MANIFEST_PATH, 'r', encoding='utf-8') as f:
                _manifest_cache = json.load(f)
                return _manifest_cache
    except Exception:
        pass
    return {}


def _list_folder_sounds(folder: str):
    folder_path = os.path.join(SOUNDS_FOLDER, folder)
    entries = []
    if os.path.exists(folder_path) and os.path.isdir(folder_path):
        for filename in sorted(os.listdir(folder_path)):
            if filename.endswith('.mp3'):
                file_path = os.path.join(folder_path, filename)
                entries.append((filename, os.path.getsize(file_path)))
    else:
        for item in _load_manifest().get(folder, []):
            entries.append((item['filename'], int(item.get('size', 0))))

    sounds = []
    for filename, file_size in entries:
        static_url = build_public_static_url(f"notife_sounds/{folder}/{filename}")
        sounds.append({
            'id': f"{folder}_{filename}",
            'filename': filename,
            'name': filename.replace('.mp3', '').replace('_', ' ').title(),
            'size': file_size,
            'sizeFormatted': format_size(file_size),
            'url': static_url or f"/uploads/notife_sounds/{folder}/{filename}",
        })
    return sounds


@notification_sounds_bp.route('/api/notification-sounds', methods=['GET'])
def get_all_sounds():
    """Tüm vakitler için mevcut sesleri listele"""
    try:
        result = {folder: _list_folder_sounds(folder) for folder in PRAYER_FOLDERS}
        return jsonify({'success': True, 'sounds': result})
    except Exception as e:
        return jsonify({'success': False, 'error': str(e)}), 500


@notification_sounds_bp.route('/api/notification-sounds/<prayer>', methods=['GET'])
def get_prayer_sounds(prayer):
    """Belirli bir vakit için mevcut sesleri listele"""
    try:
        if prayer not in PRAYER_FOLDERS:
            return jsonify({
                'success': False,
                'error': f'Geçersiz vakit: {prayer}. Geçerli vakitler: {", ".join(PRAYER_FOLDERS)}'
            }), 400
        return jsonify({
            'success': True,
            'prayer': prayer,
            'sounds': _list_folder_sounds(prayer),
        })
    except Exception as e:
        return jsonify({'success': False, 'error': str(e)}), 500


@notification_sounds_bp.route('/uploads/notife_sounds/<prayer>/<filename>')
def serve_sound_file(prayer, filename):
    """Ses dosyasını serve et — R2 veya Private/Public HF CDN'e 302 redirect destekli"""
    try:
        if prayer not in PRAYER_FOLDERS:
            return jsonify({'error': 'Geçersiz vakit'}), 404

        remote_url = build_r2_url(f"notife_sounds/{prayer}/{filename}")
        if remote_url:
            return redirect(remote_url, code=302)

        folder_path = os.path.join(SOUNDS_FOLDER, prayer)
        file_path = os.path.join(folder_path, filename)
        if not os.path.exists(file_path):
            return jsonify({'error': 'Dosya bulunamadı'}), 404

        response = send_from_directory(folder_path, filename, mimetype='audio/mpeg')
        response.headers['Access-Control-Allow-Origin'] = '*'
        response.headers['Access-Control-Allow-Methods'] = 'GET, OPTIONS'
        response.headers['Access-Control-Allow-Headers'] = 'Content-Type, X-App-Client, X-App-Token'
        response.headers['Cache-Control'] = 'public, max-age=604800'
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
