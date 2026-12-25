# -*- coding: utf-8 -*-
"""
Audio routes - Kur'an ses dosyalarını serve eder
Dosyalar: 
  - Sure bazlı: backend/uploads/quran-audio/full_audio/001.mp3, 002.mp3, ...
  - Ayet bazlı: backend/uploads/quran-audio/timing_audio/001/001.mp3, 001/002.mp3, ...
"""

from flask import Blueprint, send_from_directory, jsonify, current_app, request, redirect
import os
from functools import wraps
from backend.utils.decorators import (
    device_aware_auth,
    get_device_type,
    get_device_id,
    check_mobile_auth,
    check_web_auth,
    DEVICE_MOBILE,
)

audio_bp = Blueprint('audio', __name__)

def optional_device_auth(f):
    """
    Ses dosyaları ve okuyucu listeleri için esnek doğrulama.
    Token veya JWT varsa kullanıcıyı çözer; header gönderemeyen HTML5 <audio>
    etiketleri, tarayıcılar ve mobil web görünümleri için anonim erişime izin verir.
    """
    @wraps(f)
    def decorated(*args, **kwargs):
        user = None
        try:
            device_type = get_device_type()
            if device_type == DEVICE_MOBILE:
                is_valid, u, _ = check_mobile_auth()
                if is_valid:
                    user = u
            else:
                is_valid, u, _ = check_web_auth()
                if is_valid:
                    user = u
        except Exception:
            pass
        return f(user, *args, **kwargs)
    return decorated

# Ses dosyaları klasörleri
AUDIO_BASE = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), 'uploads', 'quran-audio')
AUDIO_FOLDER = os.path.join(AUDIO_BASE, 'full_audio')  # Sure bazlı (Default reciter: Mishary)
AYET_AUDIO_FOLDER = os.path.join(AUDIO_BASE, 'timing_audio')  # Ayet bazlı

# Standart Kur'an sure-ayet sayıları (1..114). CDN global ayah index hesaplaması için.
SURAH_AYAH_COUNTS = [
    7, 286, 200, 176, 120, 165, 206, 75, 129, 109, 123, 111, 43, 52, 99,
    128, 111, 110, 98, 135, 112, 78, 118, 64, 77, 227, 93, 88, 69, 60,
    34, 30, 73, 54, 45, 83, 182, 88, 75, 85, 54, 53, 89, 59, 37, 35,
    38, 29, 18, 45, 60, 49, 62, 55, 78, 96, 29, 22, 24, 13, 14, 11,
    11, 18, 12, 12, 30, 52, 52, 44, 28, 28, 20, 56, 40, 31, 50, 40,
    46, 42, 29, 19, 36, 25, 22, 17, 19, 26, 30, 20, 15, 21, 11, 8,
    8, 19, 5, 8, 8, 11, 11, 8, 3, 9, 5, 4, 7, 3, 6, 3, 5, 4, 5, 6,
]


def _global_ayah_index(sure_no: int, ayet_no: int) -> int:
    """1..6236 aralığında global ayet indeksi döner (CDN URL için)."""
    offset = sum(SURAH_AYAH_COUNTS[: sure_no - 1])
    return offset + ayet_no

# Okuyucu (Reciter) listesi - AlQuran.cloud & Fikir API
RECITERS = [
    # --- ARABIC (Murattal) ---
    {'id': 'local', 'name': 'Mishary Rashid Alafasy', 'nameTr': 'Mishari Raşid el-Afasi', 'style': 'Murattal', 'language': 'ar', 'languageTr': 'Arapça', 'languageEn': 'Arabic', 'source': 'local'},
    {'id': 'ar.alafasy', 'name': 'Mishary Rashid Alafasy (CDN)', 'nameTr': 'Mishari Raşid el-Afasi (CDN)', 'style': 'Murattal', 'language': 'ar', 'languageTr': 'Arapça', 'languageEn': 'Arabic', 'source': 'cdn'},
    {'id': 'ar.abdulsamad', 'name': 'Abdul Basit Abdul Samad', 'nameTr': 'Abdulbasit Abdussamed', 'style': 'Mujawwad', 'language': 'ar', 'languageTr': 'Arapça', 'languageEn': 'Arabic', 'source': 'cdn'},
    {'id': 'ar.sudais', 'name': 'Abdurrahman As-Sudais', 'nameTr': 'Abdurrahman es-Sudeys', 'style': 'Murattal', 'language': 'ar', 'languageTr': 'Arapça', 'languageEn': 'Arabic', 'source': 'cdn'},
    {'id': 'ar.minshawi', 'name': 'Mohamed Siddiq El-Minshawi', 'nameTr': 'Muhammed Sıddık el-Minşavi', 'style': 'Murattal', 'language': 'ar', 'languageTr': 'Arapça', 'languageEn': 'Arabic', 'source': 'cdn'},
    {'id': 'ar.husary', 'name': 'Mahmoud Khalil Al-Husary', 'nameTr': 'Mahmud Halil el-Husari', 'style': 'Murattal', 'language': 'ar', 'languageTr': 'Arapça', 'languageEn': 'Arabic', 'source': 'cdn'},
    {'id': 'ar.parhizgar', 'name': 'Shahriar Parhizgar', 'nameTr': 'Şehriyar Pervizgar', 'style': 'Murattal', 'language': 'ar', 'languageTr': 'Arapça', 'languageEn': 'Arabic', 'source': 'cdn'},
    {'id': 'ar.mahermuaiqly', 'name': 'Maher Al Muaiqly', 'nameTr': 'Mahir el-Muayki', 'style': 'Murattal', 'language': 'ar', 'languageTr': 'Arapça', 'languageEn': 'Arabic', 'source': 'cdn'},
    {'id': 'ar.ahmedajamy', 'name': 'Ahmed Al Ajamy', 'nameTr': 'Ahmed el-Acemi', 'style': 'Murattal', 'language': 'ar', 'languageTr': 'Arapça', 'languageEn': 'Arabic', 'source': 'cdn'},
    {'id': 'ar.hudhaify', 'name': 'Ali Al Hudhaify', 'nameTr': 'Ali el-Huzeyfi', 'style': 'Murattal', 'language': 'ar', 'languageTr': 'Arapça', 'languageEn': 'Arabic', 'source': 'cdn'},
    {'id': 'ar.saoodshuraym', 'name': "Sa'ud Al-Shuraym", 'nameTr': 'Suud eş-Şureym', 'style': 'Murattal', 'language': 'ar', 'languageTr': 'Arapça', 'languageEn': 'Arabic', 'source': 'cdn'},
    {'id': 'ar.shaatree', 'name': 'Abu Bakr Al Shatri', 'nameTr': 'Ebu Bekir eş-Şatiri', 'style': 'Murattal', 'language': 'ar', 'languageTr': 'Arapça', 'languageEn': 'Arabic', 'source': 'cdn'},
    {'id': 'ar.haitamdukhin', 'name': 'Haitam Al-Dukhin', 'nameTr': 'Heysem el-Duhin', 'style': 'Murattal', 'language': 'ar', 'languageTr': 'Arapça', 'languageEn': 'Arabic', 'source': 'cdn'},
    {'id': 'ar.muhammadayyoub', 'name': 'Muhammad Ayyoub', 'nameTr': 'Muhammed Eyyüb', 'style': 'Murattal', 'language': 'ar', 'languageTr': 'Arapça', 'languageEn': 'Arabic', 'source': 'cdn'},
    {'id': 'ar.muhammadjibreel', 'name': 'Muhammad Jibreel', 'nameTr': 'Muhammed Cibril', 'style': 'Murattal', 'language': 'ar', 'languageTr': 'Arapça', 'languageEn': 'Arabic', 'source': 'cdn'},
    
    # --- TRANSLATIONS (Meal Sesleri) ---
    {'id': 'tr.vakfi-audio', 'name': 'Diyanet Vakfı (Turkish)', 'nameTr': 'Diyanet Vakfı (Türkçe Meal)', 'style': 'Translation', 'language': 'tr', 'languageTr': 'Türkçe', 'languageEn': 'Turkish', 'source': 'cdn'},
    {'id': 'tr.hamdi', 'name': 'Diyanet Vakfı / Hamdi Döndüren', 'nameTr': 'Diyanet Vakfı (Türkçe Meal)', 'style': 'Translation', 'language': 'tr', 'languageTr': 'Türkçe', 'languageEn': 'Turkish', 'source': 'cdn'},
    {'id': 'en.walk', 'name': 'Ibrahim Walk (English)', 'nameTr': 'Ibrahim Walk (İngilizce Meal)', 'style': 'Translation', 'language': 'en', 'languageTr': 'İngilizce', 'languageEn': 'English', 'source': 'cdn'},
    {'id': 'fr.leclerc', 'name': 'Yacine Leclerc (French)', 'nameTr': 'Yacine Leclerc (Fransızca Meal)', 'style': 'Translation', 'language': 'fr', 'languageTr': 'Fransızca', 'languageEn': 'French', 'source': 'cdn'},
    {'id': 'ur.khan', 'name': 'Shamshad Ali Khan (Urdu)', 'nameTr': 'Şemşad Ali Han (Urduca Meal)', 'style': 'Translation', 'language': 'ur', 'languageTr': 'Urduca', 'languageEn': 'Urdu', 'source': 'cdn'},
    {'id': 'ru.kuliev-audio', 'name': 'Elmir Kuliev (Russian)', 'nameTr': 'Elmir Kuliyev (Rusça Meal)', 'style': 'Translation', 'language': 'ru', 'languageTr': 'Rusça', 'languageEn': 'Russian', 'source': 'cdn'},
    {'id': 'fa.hedayatfarfooladvand', 'name': 'Hedayatfar (Persian)', 'nameTr': 'Hidayetfar (Farsça Meal)', 'style': 'Translation', 'language': 'fa', 'languageTr': 'Farsça', 'languageEn': 'Persian', 'source': 'cdn'},
    {'id': 'zh.chinese', 'name': 'Chinese Translation', 'nameTr': 'Çince Meal', 'style': 'Translation', 'language': 'zh', 'languageTr': 'Çince', 'languageEn': 'Chinese', 'source': 'cdn'},
    {'id': 'kk.khalifahaltai-audio', 'name': 'Khalifah Altai (Kazakh)', 'nameTr': 'Halife Altay (Kazakça Meal)', 'style': 'Translation', 'language': 'kk', 'languageTr': 'Kazakça', 'languageEn': 'Kazakh', 'source': 'cdn'},
    {'id': 'uz.sodik-audio', 'name': 'Muhammad Sodik (Uzbek)', 'nameTr': 'Muhammed Sadık (Özbekçe Meal)', 'style': 'Translation', 'language': 'uz', 'languageTr': 'Özbekçe', 'languageEn': 'Uzbek', 'source': 'cdn'},
    {'id': 'id.indonesian', 'name': 'Indonesian Translation', 'nameTr': 'Endonezce Meal', 'style': 'Translation', 'language': 'id', 'languageTr': 'Endonezce', 'languageEn': 'Indonesian', 'source': 'cdn'},
    {'id': 'es.garcia', 'name': 'Garcia (Spanish)', 'nameTr': 'Garcia (İspanyolca Meal)', 'style': 'Translation', 'language': 'es', 'languageTr': 'İspanyolca', 'languageEn': 'Spanish', 'source': 'cdn'},
    {'id': 'az.musayev', 'name': 'Alikhan Musayev (Azeri)', 'nameTr': 'Alihan Musayev (Azerice Meal)', 'style': 'Translation', 'language': 'az', 'languageTr': 'Azerice', 'languageEn': 'Azerbaijani', 'source': 'cdn'},
    {'id': 'bn.bengali', 'name': 'Bengali Translation', 'nameTr': 'Bengalce Meal', 'style': 'Translation', 'language': 'bn', 'languageTr': 'Bengalce', 'languageEn': 'Bengali', 'source': 'cdn'},
]

RECITER_BITRATES = {
    'en.walk': 192,
    'fa.hedayatfarfooladvand': 40,
    'ur.khan': 64,
    'ru.kuliev-audio-2': 320,
}

# Whitelist of allowed reciter IDs (prevents SSRF and Open Redirect)
ALLOWED_RECITER_IDS = {r['id'] for r in RECITERS} | {'local', 'backend-api'}


@audio_bp.route('/api/audio/quran/<filename>', methods=['GET'])
@audio_bp.route('/api/audio/quran/<reciter>/<filename>', methods=['GET'])
@optional_device_auth
def serve_quran_audio(user, filename, reciter=None):
    """
    Kur'an ses dosyasını serve eder (Enterprise Validated)
    Örnek:
      /api/audio/quran/001.mp3?reciter=ar.alafasy
      /api/audio/quran/local/001.mp3
      /api/audio/quran/ar.alafasy/001.mp3
    """
    # Alt yollarla (ayet, sure, check, reciters, list) çakışmayı önle
    if reciter in ('ayet', 'sure', 'check', 'reciters', 'list'):
        return jsonify({'error': 'Not found'}), 404

    reciter_id = reciter or request.args.get('reciter', 'local')
    if reciter_id not in ALLOWED_RECITER_IDS:
        return jsonify({'error': 'Geçersiz veya desteklenmeyen okuyucu (reciter) kimliği'}), 400

    try:
        # Güvenlik: sadece mp3 dosyalarına izin ver
        if not filename.endswith('.mp3'):
            return jsonify({'error': 'Invalid file type'}), 400
        
        # Dosya adı formatını kontrol et (001.mp3 - 114.mp3)
        name_part = filename.replace('.mp3', '').strip()
        if not name_part.isdigit():
            return jsonify({'error': 'Invalid filename format. Use 001.mp3, 002.mp3, etc.'}), 400
        
        sure_num = int(name_part)
        if sure_num < 1 or sure_num > 114:
            return jsonify({'error': 'Sure number must be between 1 and 114'}), 400
        
        # Eğer okuyucu 'local' değilse CDN'e yönlendir (veya proxy yap)
        if reciter_id != 'local':
            bitrate = RECITER_BITRATES.get(reciter_id, 128)
            cdn_url = f"https://cdn.islamic.network/quran/audio/{bitrate}/{reciter_id}/{sure_num}.mp3"
            if request.args.get('format') == 'json' or request.headers.get('Accept') == 'application/json':
                return jsonify({'url': cdn_url, 'redirect_url': cdn_url, 'source': 'cdn'})
            return redirect(cdn_url, code=302)
        
        # Dosya var mı kontrol et - Path traversal önleme (formatlı güvenli dosya adı)
        safe_filename = f"{sure_num:03d}.mp3"

        # Cloudflare R2 yapılandırıldıysa doğrudan R2 CDN'e yönlendir ($0 egress)
        from backend.services.r2_storage import build_r2_url
        r2_audio_url = build_r2_url(f"quran-audio/full_audio/{safe_filename}")
        if r2_audio_url:
            if request.args.get('format') == 'json' or request.headers.get('Accept') == 'application/json':
                return jsonify({'url': r2_audio_url, 'redirect_url': r2_audio_url, 'source': 'r2'})
            return redirect(r2_audio_url, code=302)

        file_path = os.path.join(AUDIO_FOLDER, safe_filename)
        if not os.path.exists(file_path):
            # Yerel dosya bulunamazsa varsayılan Mishary Alafasy CDN fallback
            bitrate = 128
            cdn_url = f"https://cdn.islamic.network/quran/audio/{bitrate}/ar.alafasy/{sure_num}.mp3"
            if request.args.get('format') == 'json' or request.headers.get('Accept') == 'application/json':
                return jsonify({'url': cdn_url, 'redirect_url': cdn_url, 'source': 'cdn'})
            return redirect(cdn_url, code=302)
        
        return send_from_directory(
            AUDIO_FOLDER,
            safe_filename,
            mimetype='audio/mpeg'
        )
        
    except Exception as e:
        current_app.logger.error(f"[Audio] Error serving {filename}: {e}")
        return jsonify({'error': 'Failed to serve audio file'}), 500


@audio_bp.route('/api/audio/quran/reciters', methods=['GET'])
@optional_device_auth
def list_reciters(user):
    """
    Mevcut okuyucu listesini döndürür
    """
    return jsonify({
        'success': True,
        'reciters': RECITERS,
        'count': len(RECITERS)
    })


@audio_bp.route('/api/audio/quran/list', methods=['GET'])
@optional_device_auth
def list_quran_audio(user):
    """
    Mevcut Kur'an ses dosyalarının listesini döndürür
    """
    try:
        if not os.path.exists(AUDIO_FOLDER):
            os.makedirs(AUDIO_FOLDER, exist_ok=True)
            return jsonify({'files': [], 'total': 0})
        
        files = [f for f in os.listdir(AUDIO_FOLDER) if f.endswith('.mp3')]
        files.sort()
        
        # Sure isimleri (tüm 114 sure)
        sure_names = {
            '001': 'Fatiha', '002': 'Bakara', '003': 'Ali İmran', '004': 'Nisa', '005': 'Maide',
            '006': 'Enam', '007': 'Araf', '008': 'Enfal', '009': 'Tevbe', '010': 'Yunus',
            '011': 'Hud', '012': 'Yusuf', '013': 'Rad', '014': 'İbrahim', '015': 'Hicr',
            '016': 'Nahl', '017': 'İsra', '018': 'Kehf', '019': 'Meryem', '020': 'Taha',
            '021': 'Enbiya', '022': 'Hac', '023': 'Müminun', '024': 'Nur', '025': 'Furkan',
            '026': 'Şuara', '027': 'Neml', '028': 'Kasas', '029': 'Ankebut', '030': 'Rum',
            '031': 'Lokman', '032': 'Secde', '033': 'Ahzab', '034': 'Sebe', '035': 'Fatır',
            '036': 'Yasin', '037': 'Saffat', '038': 'Sad', '039': 'Zümer', '040': 'Mümin',
            '041': 'Fussilet', '042': 'Şura', '043': 'Zuhruf', '044': 'Duhan', '045': 'Casiye',
            '046': 'Ahkaf', '047': 'Muhammed', '048': 'Fetih', '049': 'Hucurat', '050': 'Kaf',
            '051': 'Zariyat', '052': 'Tur', '053': 'Necm', '054': 'Kamer', '055': 'Rahman',
            '056': 'Vakia', '057': 'Hadid', '058': 'Mücadele', '059': 'Haşr', '060': 'Mümtehine',
            '061': 'Saf', '062': 'Cuma', '063': 'Münafikun', '064': 'Tegabun', '065': 'Talak',
            '066': 'Tahrim', '067': 'Mülk', '068': 'Kalem', '069': 'Hakka', '070': 'Mearic',
            '071': 'Nuh', '072': 'Cin', '073': 'Müzzemmil', '074': 'Müddessir', '075': 'Kıyame',
            '076': 'İnsan', '077': 'Mürselat', '078': 'Nebe', '079': 'Naziat', '080': 'Abese',
            '081': 'Tekvir', '082': 'İnfitar', '083': 'Mutaffifin', '084': 'İnşikak', '085': 'Büruc',
            '086': 'Tarık', '087': 'Ala', '088': 'Gaşiye', '089': 'Fecr', '090': 'Beled',
            '091': 'Şems', '092': 'Leyl', '093': 'Duha', '094': 'İnşirah', '095': 'Tin',
            '096': 'Alak', '097': 'Kadir', '098': 'Beyyine', '099': 'Zilzal', '100': 'Adiyat',
            '101': 'Karia', '102': 'Tekasür', '103': 'Asr', '104': 'Hümeze', '105': 'Fil',
            '106': 'Kureyş', '107': 'Maun', '108': 'Kevser', '109': 'Kafirun', '110': 'Nasr',
            '111': 'Tebbet', '112': 'İhlas', '113': 'Felak', '114': 'Nas',
        }
        
        file_list = []
        for f in files:
            number = f.replace('.mp3', '')
            file_list.append({
                'filename': f,
                'number': number,
                'name': sure_names.get(number, f'Sure {int(number)}'),
                'size': os.path.getsize(os.path.join(AUDIO_FOLDER, f))
            })
        
        return jsonify({
            'files': file_list,
            'total': len(file_list),
            'folder': 'uploads/quran-audio/full_audio'
        })
        
    except Exception as e:
        current_app.logger.error(f"[Audio] Error listing files: {e}")
        return jsonify({'error': 'Failed to list audio files'}), 500


@audio_bp.route('/api/audio/quran/check/<filename>', methods=['GET'])
@optional_device_auth
def check_audio_exists(user, filename):
    """
    Ses dosyasının var olup olmadığını kontrol eder (Strict Validation)
    """
    try:
        clean_name = filename.replace('.mp3', '').strip()
        if not clean_name.isdigit() or int(clean_name) < 1 or int(clean_name) > 114:
            return jsonify({'error': 'Geçersiz sure ses dosyası formatı (001.mp3 - 114.mp3)'}), 400
        
        safe_filename = f"{int(clean_name):03d}.mp3"
        file_path = os.path.join(AUDIO_FOLDER, safe_filename)
        exists = os.path.exists(file_path)
        
        result = {'exists': exists, 'filename': safe_filename}
        if exists:
            result['size'] = os.path.getsize(file_path)
            
        return jsonify(result)
        
    except Exception as e:
        return jsonify({'error': str(e)}), 500


@audio_bp.route('/api/audio/quran/ayet/<sure_no>/<ayet_no>', methods=['GET'])
@optional_device_auth
def serve_ayet_audio(user, sure_no, ayet_no):
    """
    Ayet ses dosyasını serve eder (Enterprise Validated)
    Örnek: /api/audio/quran/ayet/001/001 veya /api/audio/quran/ayet/001/001.mp3
    Query: ?reciter=<id>  (örn: ar.alafasy, ar.sudais, local, backend-api)
           - 'local' ya da 'backend-api' veya boş: yerel dosyayı serve eder
           - Diğer reciter'lar: CDN'e 302 redirect
    """
    try:
        # .mp3 uzantısı varsa kaldır
        clean_sure = sure_no.strip()
        clean_ayet = ayet_no.replace('.mp3', '').strip()
        
        # Format ve sınır kontrolü (1-114 sure, ilgili surenin ayet sayısı)
        if not clean_sure.isdigit() or not clean_ayet.isdigit():
            return jsonify({'error': 'Geçersiz format. Sayısal sure ve ayet no giriniz.'}), 400
        
        sure_num = int(clean_sure)
        ayet_num = int(clean_ayet)
        
        if sure_num < 1 or sure_num > 114:
            return jsonify({'error': 'Sure numarası 1 ile 114 arasında olmalıdır.'}), 400
        
        if ayet_num < 1 or ayet_num > SURAH_AYAH_COUNTS[sure_num - 1]:
            return jsonify({'error': f'Bu sure için geçerli ayet aralığı: 1-{SURAH_AYAH_COUNTS[sure_num - 1]}'}), 400

        reciter_id = (request.args.get('reciter') or '').strip()
        lang = (request.args.get('lang') or '').strip().lower()

        # Eğer reciter verilmemişse ama lang verilmişse ilgili dilin varsayılan sesine yönlendir
        if not reciter_id and lang:
            LANG_DEFAULT_RECITERS = {
                'en': 'en.walk',
                'fr': 'fr.leclerc',
                'ru': 'ru.kuliev-audio',
                'tr': 'tr.vakfi-audio',
                'ar': 'ar.alafasy',
                'az': 'az.musayev',
                'bn': 'bn.bengali',
                'es': 'es.garcia',
                'fa': 'fa.hedayatfarfooladvand',
                'id': 'id.indonesian',
                'kk': 'kk.khalifahaltai-audio',
                'ur': 'ur.khan',
                'uz': 'uz.sodik-audio',
                'zh': 'zh.chinese'
            }
            if lang in LANG_DEFAULT_RECITERS and lang != 'ar':
                reciter_id = LANG_DEFAULT_RECITERS[lang]

        if reciter_id == 'tr.hamdi':
            reciter_id = 'tr.vakfi-audio'

        # Güvenlik: Okuyucu whitelist kontrolü (Open Redirect / SSRF engelleme)
        if reciter_id and reciter_id not in ALLOWED_RECITER_IDS:
            return jsonify({'error': 'Geçersiz veya desteklenmeyen okuyucu (reciter) kimliği'}), 400

        # Yerel kaynak: 'local', 'backend-api' veya boş (Sadece Arapça tilavet için)
        is_local = reciter_id in ('', 'local', 'backend-api') and (not lang or lang == 'ar')

        if not is_local:
            # CDN'e yönlendir (alquran.cloud / islamic.network)
            global_idx = _global_ayah_index(sure_num, ayet_num)
            bitrate = RECITER_BITRATES.get(reciter_id, 128)
            cdn_url = f"https://cdn.islamic.network/quran/audio/{bitrate}/{reciter_id}/{global_idx}.mp3"
            if request.args.get('format') == 'json' or request.headers.get('Accept') == 'application/json':
                return jsonify({'url': cdn_url, 'redirect_url': cdn_url, 'source': 'cdn'})
            return redirect(cdn_url, code=302)

        # 3 haneli güvenli format oluştur (Path traversal imkansızdır)
        sure_padded = f"{sure_num:03d}"
        ayet_padded = f"{ayet_num:03d}"
        safe_filename = f"{ayet_padded}.mp3"

        # Cloudflare R2 yapılandırıldıysa doğrudan R2 CDN'e yönlendir ($0 egress)
        from backend.services.r2_storage import build_r2_url
        r2_ayet_url = build_r2_url(f"quran-audio/timing_audio/{sure_padded}/{safe_filename}")
        if r2_ayet_url:
            if request.args.get('format') == 'json' or request.headers.get('Accept') == 'application/json':
                return jsonify({'url': r2_ayet_url, 'redirect_url': r2_ayet_url, 'source': 'r2'})
            return redirect(r2_ayet_url, code=302)
        
        # Sure klasörü
        sure_folder = os.path.join(AYET_AUDIO_FOLDER, sure_padded)
        if not os.path.exists(sure_folder):
            # Yerel yoksa Alafasy CDN fallback
            global_idx = _global_ayah_index(sure_num, ayet_num)
            cdn_url = f"https://cdn.islamic.network/quran/audio/128/ar.alafasy/{global_idx}.mp3"
            if request.args.get('format') == 'json' or request.headers.get('Accept') == 'application/json':
                return jsonify({'url': cdn_url, 'redirect_url': cdn_url, 'source': 'cdn'})
            return redirect(cdn_url, code=302)
        
        file_path = os.path.join(sure_folder, safe_filename)
        if not os.path.exists(file_path):
            global_idx = _global_ayah_index(sure_num, ayet_num)
            cdn_url = f"https://cdn.islamic.network/quran/audio/128/ar.alafasy/{global_idx}.mp3"
            if request.args.get('format') == 'json' or request.headers.get('Accept') == 'application/json':
                return jsonify({'url': cdn_url, 'redirect_url': cdn_url, 'source': 'cdn'})
            return redirect(cdn_url, code=302)
        
        return send_from_directory(
            sure_folder,
            safe_filename,
            mimetype='audio/mpeg'
        )
        
    except Exception as e:
        current_app.logger.error(f"[Audio] Error serving ayet {sure_no}/{ayet_no}: {e}")
        return jsonify({'error': 'Failed to serve ayet audio'}), 500


@audio_bp.route('/api/audio/quran/ayet/check/<sure_no>/<ayet_no>', methods=['GET'])
@optional_device_auth
def check_ayet_exists(user, sure_no, ayet_no):
    """
    Ayet ses dosyasının var olup olmadığını kontrol eder (Strict Validation)
    """
    try:
        clean_sure = sure_no.strip()
        clean_ayet = ayet_no.replace('.mp3', '').strip()
        if not clean_sure.isdigit() or not clean_ayet.isdigit():
            return jsonify({'error': 'Geçersiz sayısal format'}), 400
        
        s_num = int(clean_sure)
        a_num = int(clean_ayet)
        if s_num < 1 or s_num > 114 or a_num < 1 or a_num > SURAH_AYAH_COUNTS[s_num - 1]:
            return jsonify({'error': 'Sure veya ayet no kapsam dışı'}), 400

        sure_padded = f"{s_num:03d}"
        ayet_padded = f"{a_num:03d}"
        safe_filename = f"{ayet_padded}.mp3"
        
        file_path = os.path.join(AYET_AUDIO_FOLDER, sure_padded, safe_filename)
        exists = os.path.exists(file_path)
        
        result = {
            'exists': exists,
            'sure': sure_padded,
            'ayet': ayet_padded,
            'filename': safe_filename
        }
        if exists:
            result['size'] = os.path.getsize(file_path)
            
        return jsonify(result)
        
    except Exception as e:
        return jsonify({'error': str(e)}), 500


@audio_bp.route('/api/audio/quran/sure/<sure_no>/list', methods=['GET'])
@optional_device_auth
def list_sure_ayets(user, sure_no):
    """
    Bir surenin tüm ayet ses dosyalarını listeler (Strict Validation)
    """
    try:
        clean_sure = sure_no.strip()
        if not clean_sure.isdigit() or int(clean_sure) < 1 or int(clean_sure) > 114:
            return jsonify({'error': 'Geçersiz sure numarası (1-114)'}), 400
        
        s_num = int(clean_sure)
        sure_padded = f"{s_num:03d}"
        sure_folder = os.path.join(AYET_AUDIO_FOLDER, sure_padded)
        
        if not os.path.exists(sure_folder):
            return jsonify({'error': f'Sure klasörü bulunamadı: {sure_padded}', 'files': [], 'total': 0}), 404
        
        files = [f for f in os.listdir(sure_folder) if f.endswith('.mp3')]
        files.sort()
        
        file_list = []
        for f in files:
            ayet_num = f.replace('.mp3', '')
            file_list.append({
                'filename': f,
                'ayet': ayet_num,
                'size': os.path.getsize(os.path.join(sure_folder, f))
            })
        
        return jsonify({
            'sure': sure_padded,
            'files': file_list,
            'total': len(file_list)
        })
        
    except Exception as e:
        current_app.logger.error(f"[Audio] Error listing sure {sure_no}: {e}")
        return jsonify({'error': 'Failed to list ayet files'}), 500
