# -*- coding: utf-8 -*-
"""
Kuran API Routes
- Tefsir (İbn Kesir, Elmalılı, Kısa Açıklamalar)
- Meal (Türkçe, İngilizce)
- Word-by-Word (Kelime kelime çeviri)
"""
from flask import Blueprint, jsonify, request, current_app, send_file
import requests
from functools import lru_cache
import os
import json
import logging
from backend.services.quran_service import QuranService
from backend.utils.decorators import device_aware_auth

logger = logging.getLogger(__name__)

quran_bp = Blueprint('quran', __name__)

# AlQuran Cloud API - Ücretsiz ve kapsamlı
ALQURAN_API_BASE = "https://api.alquran.cloud/v1"

# Quran.com API - Tefsir için
QURAN_COM_API_BASE = "https://api.quran.com/api/v4"

# Tefsir kaynakları mapping
# Canonical keys follow the actual folder names under uploads/tefsir.
TAFSIR_SOURCES = {
    'ar-baghawi': {
        'name': 'Tafsir Al-Baghawi',
        'lang': 'ar',
        'folder': 'baghawi',
        'identifier': 'ar.baghawi'
    },
    'ar-ibn-katheer': {
        'name': 'Tafsir Ibn Kathir',
        'lang': 'ar',
        'folder': 'ibn-katheer',
        'identifier': 'ar.ibn-katheer'
    },
    'ar-muyassar': {
        'name': 'Tafsir Al-Muyassar',
        'lang': 'ar',
        'folder': 'muyassar',
        'identifier': 'ara.kingfahadquranc'
    },
    'ar-qurtubi': {
        'name': 'Tafsir Al-Qurtubi',
        'lang': 'ar',
        'folder': 'qurtubi',
        'identifier': 'ar.qurtubi'
    },
    'ar-saadi': {
        'name': 'Tafsir As-Saadi',
        'lang': 'ar',
        'folder': 'saadi',
        'identifier': 'ar.saadi'
    },
    'ar-tabari': {
        'name': 'Tafsir At-Tabari',
        'lang': 'ar',
        'folder': 'tabari',
        'identifier': 'ar.tabari'
    },
    'tr-diyanet_kuranyolu': {
        'name': 'Diyanet Kur\'an Yolu Tefsiri',
        'lang': 'tr',
        'folder': 'diyanet_kuranyolu',
        'identifier': 'tr.diyanet_kuranyolu'
    },
    'tr-omer_celik': {
        'name': 'Ömer Çelik Tefsiri',
        'lang': 'tr',
        'folder': 'omer_celik',
        'identifier': 'tr.omer_celik'
    }
}

# Backward-compatible aliases for older source names used by previous builds/docs.
TAFSIR_SOURCE_ALIASES = {
    'tr-elmali': 'tr-diyanet_kuranyolu',
    'tr-elmalili_orijinal': 'tr-omer_celik',
    'ar-jalalayn': 'ar-baghawi',
    'en-ibnkathir': 'ar-ibn-katheer',
}


def _resolve_tafsir_source(source):
    if source in (None, '', 'all'):
        return source
    return TAFSIR_SOURCE_ALIASES.get(source, source)

# Meal kaynakları
TRANSLATION_SOURCES = {
    'tr': {
        'diyanet': 'tr.diyanet',
        'yazir': 'tr.yazir',
        'yuksel': 'tr.yuksel',
        'vakfi': 'tr.vakfi'
    },
    'en': {
        'sahih': 'en.sahih',
        'pickthall': 'en.pickthall',
        'yusufali': 'en.yusufali'
    }
}


@quran_bp.route('/surahs', methods=['GET'])
@device_aware_auth
def get_surahs(user):
    """Tüm surelerin listesini getir"""
    try:
        response = requests.get(f"{ALQURAN_API_BASE}/surah", timeout=10)
        response.raise_for_status()
        data = response.json()
        
        if data.get('code') == 200:
            return jsonify({
                'success': True,
                'data': data.get('data', [])
            })
        else:
            return jsonify({'success': False, 'message': 'API hatası'}), 500
            
    except Exception as e:
        return jsonify({'success': False, 'message': str(e)}), 500


@quran_bp.route('/surah/<int:surah_number>', methods=['GET'])
@device_aware_auth
def get_surah(user, surah_number):
    """Belirli bir sureyi getir"""
    try:
        edition = request.args.get('edition', 'tr.diyanet')
        
        response = requests.get(
            f"{ALQURAN_API_BASE}/surah/{surah_number}/{edition}",
            timeout=10
        )
        response.raise_for_status()
        data = response.json()
        
        if data.get('code') == 200:
            return jsonify({
                'success': True,
                'data': data.get('data', {})
            })
        else:
            return jsonify({'success': False, 'message': 'Sure bulunamadı'}), 404
            
    except Exception as e:
        return jsonify({'success': False, 'message': str(e)}), 500


@quran_bp.route('/ayah/<int:surah>/<int:ayah>', methods=['GET'])
@device_aware_auth
def get_ayah(user, surah, ayah):
    """Belirli bir ayeti getir (çoklu meal ile)"""
    try:
        editions = request.args.get('editions', 'tr.diyanet,en.sahih')
        
        response = requests.get(
            f"{ALQURAN_API_BASE}/ayah/{surah}:{ayah}/editions/{editions}",
            timeout=10
        )
        response.raise_for_status()
        data = response.json()
        
        if data.get('code') == 200:
            return jsonify({
                'success': True,
                'data': data.get('data', [])
            })
        else:
            return jsonify({'success': False, 'message': 'Ayet bulunamadı'}), 404
            
    except Exception as e:
        return jsonify({'success': False, 'message': str(e)}), 500


@quran_bp.route('/tafsir/<int:surah>/<int:ayah>', methods=['GET'])
@device_aware_auth
def get_tafsir(user, surah, ayah):
    """
    Belirli bir ayet için tefsir getir
    Query params:
    - source: 'tr-elmali', 'en-ibnkathir', 'ar-jalalayn', 'ar-muyassar' (default: all)
    """
    try:
        source = request.args.get('source', 'all')
        resolved_source = _resolve_tafsir_source(source)
        
        result = {}
        
        # 1. Önce yerel modular tefsir dosyalarından çekmeyi dene
        result = _get_local_tafsir_modular(surah, ayah, resolved_source)
        
        # 2. Eğer yerel dosyalardan bulunamadıysa, API'den çekmeyi dene
        if not result:
            if resolved_source == 'all':
                # Tüm tefsir kaynaklarını getir
                for key, info in TAFSIR_SOURCES.items():
                    tafsir_data = _fetch_tafsir(surah, ayah, info['identifier'])
                    if tafsir_data:
                        result[key] = {
                            'name': info['name'],
                            'text': tafsir_data
                        }
            else:
                # Belirli bir kaynağı getir
                if resolved_source in TAFSIR_SOURCES:
                    info = TAFSIR_SOURCES[resolved_source]
                    tafsir_data = _fetch_tafsir(surah, ayah, info['identifier'])
                    if tafsir_data:
                        result[resolved_source] = {
                            'name': info['name'],
                            'text': tafsir_data
                        }
        
        # 3. Eğer hala veri gelmediyse, eski tefsir fallback yapısını kullan
        if not result:
            result = _get_local_tafsir(surah, ayah, resolved_source)
        
        return jsonify({
            'success': True,
            'surah': surah,
            'ayah': ayah,
            'tafsir': result
        })
        
    except Exception as e:
        return jsonify({'success': False, 'message': str(e)}), 500

@quran_bp.route('/word-by-word/<int:surah>/<int:ayah>', methods=['GET'])
@device_aware_auth
def get_word_by_word(user, surah, ayah):
    """
    Belirli bir ayet için kelime kelime çeviri
    """
    try:
        # Quran.com API'den word-by-word data
        response = requests.get(
            f"{QURAN_COM_API_BASE}/verses/by_key/{surah}:{ayah}",
            params={'words': 'true', 'translations': 'turkish'},
            timeout=10
        )
        
        if response.status_code == 200:
            data = response.json()
            verse = data.get('verse', {})
            words = verse.get('words', [])
            
            word_list = []
            for word in words:
                word_list.append({
                    'position': word.get('position'),
                    'arabic': word.get('text_uthmani', ''),
                    'transliteration': word.get('transliteration', {}).get('text', ''),
                    'translation': word.get('translation', {}).get('text', ''),
                    'root': word.get('root', {}).get('arabic', '') if word.get('root') else None
                })
            
            return jsonify({
                'success': True,
                'surah': surah,
                'ayah': ayah,
                'words': word_list
            })
        else:
            # Fallback: Yerel word-by-word data
            local_data = _get_local_word_by_word(surah, ayah)
            return jsonify({
                'success': True,
                'surah': surah,
                'ayah': ayah,
                'words': local_data
            })
        
    except Exception as e:
        return jsonify({'success': False, 'message': str(e)}), 500


@quran_bp.route('/test', methods=['GET'])
@device_aware_auth
def test_quran_route(user):
    """Test endpoint - route'un çalışıp çalışmadığını kontrol eder"""
    logger.info("✅ [QURAN] Test endpoint çağrıldı!")
    return jsonify({'success': True, 'message': 'Quran blueprint çalışıyor!'})

@quran_bp.route('/audio/timings/<int:surah>', methods=['GET'])
@device_aware_auth
def get_audio_timings(user, surah):
    """
    Belirli bir sure için audio timing verilerini getir
    Query params:
    - reciter: Kıraatçı (default: mishary)
    """
    logger.info(f"🎵 [QURAN] Audio timings endpoint çağrıldı - Surah: {surah}")
    
    try:
        reciter = request.args.get('reciter', 'mishary')
        logger.info(f"🎵 [QURAN] Reciter: {reciter}")
        
        # Flask app'in root path'ini kullan (daha güvenilir)
        # Alternatif yolları dene
        base_dir = None
        
        # 1. app.py'deki BASE_DIR'i kullan (en güvenilir)
        try:
            from backend.app import BASE_DIR
            base_dir = BASE_DIR
            logger.info(f"📁 [QURAN] Using backend.app.BASE_DIR: {base_dir}")
        except Exception as e:
            logger.warning(f"⚠️ [QURAN] BASE_DIR import edilemedi: {e}")
        
        # 2. Flask current_app root_path
        if not base_dir:
            try:
                base_dir = current_app.root_path
                logger.info(f"📁 [QURAN] Using current_app.root_path: {base_dir}")
            except Exception as e:
                logger.warning(f"⚠️ [QURAN] current_app.root_path alınamadı: {e}")
        
        # 3. Bu dosyanın bulunduğu dizinden hesapla
        if not base_dir:
            base_dir = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
            logger.info(f"📁 [QURAN] Using __file__ based path: {base_dir}")
        
        # 4. Working directory'den dene (AWS sunucusunda çalışırken)
        if not base_dir or not os.path.exists(os.path.join(base_dir, 'uploads')):
            cwd = os.getcwd()
            if os.path.exists(os.path.join(cwd, 'uploads')):
                base_dir = cwd
                logger.info(f"📁 [QURAN] Using current working directory: {base_dir}")
        
        # 5. Mutlak yol denemesi (AWS için)
        if not base_dir or not os.path.exists(os.path.join(base_dir, 'uploads')):
            abs_paths = [
                '/home/ubuntu/backend',  # AWS sunucu yolu
                os.path.expanduser('~/backend'),  # Home directory
            ]
            for path in abs_paths:
                if os.path.exists(os.path.join(path, 'uploads')):
                    base_dir = path
                    logger.info(f"📁 [QURAN] Using absolute path: {base_dir}")
                    break
        
        # Timing dosyası yolu
        timing_file = os.path.join(base_dir, 'uploads', 'quran-audio', 'timings', f'{surah:03d}.json')
        
        # Debug: Dosya yolunu logla
        logger.info(f"📂 [QURAN] Base dir: {base_dir}")
        logger.info(f"📂 [QURAN] Timing file path: {timing_file}")
        logger.info(f"📂 [QURAN] File exists: {os.path.exists(timing_file)}")
        
        # Dosya yoksa alternatif yolları dene
        if not os.path.exists(timing_file):
            # Alternatif 1: Doğrudan backend klasöründen
            alt_path1 = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), 'uploads', 'quran-audio', 'timings', f'{surah:03d}.json')
            if os.path.exists(alt_path1):
                timing_file = alt_path1
                logger.info(f"✅ [QURAN] Found file at alternative path 1: {alt_path1}")
        
        if os.path.exists(timing_file):
            logger.info(f"✅ [QURAN] Loading timing file: {timing_file}")
            with open(timing_file, 'r', encoding='utf-8') as f:
                data = json.load(f)
                
                # Reciter kontrolü - eğer dosyadaki reciter farklıysa uyar
                if data.get('reciter') and data.get('reciter') != reciter:
                    logger.warning(f"⚠️ [QURAN] Requested reciter '{reciter}' but file has '{data.get('reciter')}'")
                
                logger.info(f"✅ [QURAN] Timing data loaded successfully for surah {surah}")
                return jsonify({
                    'success': True,
                    'surah': surah,
                    'reciter': reciter,
                    'timings': data
                })
        else:
            # Timing dosyası yoksa, fallback - eşit aralıklarla böl
            logger.warning(f"❌ [QURAN] Timing file not found: {timing_file}")
            logger.info(f"📂 [QURAN] Current working directory: {os.getcwd()}")
            logger.info(f"📂 [QURAN] __file__ location: {__file__}")
            
            # Dosya dizinini kontrol et
            timing_dir = os.path.join(base_dir, 'uploads', 'quran-audio', 'timings')
            if os.path.exists(timing_dir):
                files_in_dir = os.listdir(timing_dir)
                logger.info(f"📂 [QURAN] Files in timing directory: {files_in_dir}")
            else:
                logger.warning(f"❌ [QURAN] Timing directory does not exist: {timing_dir}")
            
            return jsonify({
                'success': False,
                'message': f'Timing verisi bulunamadı: {timing_file}',
                'surah': surah,
                'reciter': reciter,
                'path': timing_file,
                'base_dir': base_dir
            }), 404
            
    except Exception as e:
        import traceback
        logger.error(f"❌ [QURAN] Audio timings error: {str(e)}")
        logger.error(traceback.format_exc())
        return jsonify({'success': False, 'message': str(e)}), 500


@quran_bp.route('/search', methods=['GET'])
@device_aware_auth
def search_quran(user):
    """
    Kuran'da arama yap
    Query params:
    - q: Arama terimi
    - lang: 'tr' veya 'en' (default: tr)
    """
    try:
        query = request.args.get('q', '')
        lang = request.args.get('lang', 'tr')
        
        if not query:
            return jsonify({'success': False, 'message': 'Arama terimi gerekli'}), 400
        
        edition = 'tr.diyanet' if lang == 'tr' else 'en.sahih'
        
        response = requests.get(
            f"{ALQURAN_API_BASE}/search/{query}/all/{edition}",
            timeout=15
        )
        response.raise_for_status()
        data = response.json()
        
        if data.get('code') == 200:
            matches = data.get('data', {}).get('matches', [])
            return jsonify({
                'success': True,
                'query': query,
                'count': len(matches),
                'results': matches
            })
        else:
            return jsonify({'success': False, 'message': 'Arama başarısız'}), 500
            
    except Exception as e:
        return jsonify({'success': False, 'message': str(e)}), 500


# ============================================================================
# LOCAL QURAN DATA ROUTES (from ayetler.json)
# ============================================================================

def _get_quran_service():
    """QuranService instance'ını oluştur veya getir"""
    base_dir = _get_base_dir()
    return QuranService(base_dir)

@quran_bp.route('/local/surahs', methods=['GET'])
@device_aware_auth
def get_local_surahs(user):
    """Yerel ayetler.json'dan tüm sureleri getir"""
    try:
        service = _get_quran_service()
        surahs = service.get_surahs()
        return jsonify({
            'success': True,
            'source': 'local',
            'data': surahs
        })
    except Exception as e:
        logger.error(f"Error in get_local_surahs: {e}")
        return jsonify({'success': False, 'message': str(e)}), 500

@quran_bp.route('/local/surah/<int:surah_id>', methods=['GET'])
@device_aware_auth
def get_local_surah(user, surah_id):
    """Yerel ayetler.json'dan belirli bir sureyi getir"""
    try:
        service = _get_quran_service()
        ayahs = service.get_surah_ayahs(surah_id)
        if not ayahs:
            return jsonify({'success': False, 'message': 'Sure bulunamadı'}), 404
        return jsonify({
            'success': True,
            'source': 'local',
            'surah_id': surah_id,
            'data': ayahs
        })
    except Exception as e:
        logger.error(f"Error in get_local_surah: {e}")
        return jsonify({'success': False, 'message': str(e)}), 500

def get_local_juz(juz_id):
    """Yerel ayetler.json'dan belirli bir cüzü getir"""
    try:
        service = _get_quran_service()
        ayahs = service.get_juz_ayahs(juz_id)
        return jsonify({
            'success': True,
            'source': 'local',
            'juz_id': juz_id,
            'data': ayahs
        })
    except Exception as e:
        logger.error(f"Error in get_local_juz: {e}")
        return jsonify({'success': False, 'message': str(e)}), 500

def get_local_page(page_id):
    """Yerel ayetler.json'dan belirli bir sayfayı getir"""
    try:
        service = _get_quran_service()
        ayahs = service.get_page_ayahs(page_id)
        return jsonify({
            'success': True,
            'source': 'local',
            'page_id': page_id,
            'data': ayahs
        })
    except Exception as e:
        logger.error(f"Error in get_local_page: {e}")
        return jsonify({'success': False, 'message': str(e)}), 500

def search_local_quran():
    """Yerel ayetler.json'da arama yap"""
    try:
        query = request.args.get('q', '')
        lang = request.args.get('lang', 'turkish')
        
        if not query:
            return jsonify({'success': False, 'message': 'Arama terimi gerekli'}), 400
            
        service = _get_quran_service()
        results = service.search(query, lang)
        
        return jsonify({
            'success': True,
            'source': 'local',
            'query': query,
            'count': len(results),
            'results': results
        })
    except Exception as e:
        logger.error(f"Error in search_local_quran: {e}")
        return jsonify({'success': False, 'message': str(e)}), 500

# ============================================================================
# HELPER FUNCTIONS
# ============================================================================

@lru_cache(maxsize=1000)
def _fetch_tafsir(surah, ayah, identifier):
    """API'den tefsir getir (cache'lenmiş)"""
    try:
        response = requests.get(
            f"{ALQURAN_API_BASE}/ayah/{surah}:{ayah}/{identifier}",
            timeout=10
        )
        
        if response.status_code == 200:
            data = response.json()
            if data.get('code') == 200:
                ayah_data = data.get('data', {})
                return ayah_data.get('text', '')
        
        return None
        
    except:
        return None


def _get_local_tafsir_modular(surah, ayah, source='all'):
    """
    Belirli bir surah ve ayah için modular tefsir verilerini yerel dosyalardan oku:
    backend/uploads/tefsir/{lang}/{folder}/text/{surah}.json
    """
    import os
    import json
    
    base_dir = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    result = {}
    source = _resolve_tafsir_source(source)
    
    sources_to_check = TAFSIR_SOURCES.keys() if source == 'all' else [source]
    
    for key in sources_to_check:
        if key not in TAFSIR_SOURCES:
            continue
        info = TAFSIR_SOURCES[key]
        lang = info['lang']
        folder = info.get('folder', key)
        
        # Dosya yolu: backend/uploads/tefsir/{lang}/{folder}/text/{surah}.json
        filepath = os.path.join(base_dir, 'uploads', 'tefsir', lang, folder, 'text', f"{surah}.json")
        
        try:
            data = None
            if os.path.exists(filepath):
                with open(filepath, 'r', encoding='utf-8') as f:
                    data = json.load(f)
            else:
                try:
                    from backend.services.hf_archive_store import get_archive
                except ImportError:
                    from services.hf_archive_store import get_archive
                zf = get_archive('tefsir_data.zip')
                if zf:
                    data = zf.read_json(f"tefsir/{lang}/{folder}/text/{surah}.json")
            if data:
                ayahs = data.get('ayahs', [])
                for item in ayahs:
                    if int(item.get('ayah')) == int(ayah):
                        result[key] = {
                            'name': info['name'],
                            'text': item.get('text', '')
                        }
                        break
        except Exception as e:
            print(f"[ERROR] Modular tefsir okuma hatası ({key}, surah {surah}, ayah {ayah}): {e}")
            
    return result


def _get_local_tafsir(surah, ayah, source='all'):
    """
    Yerel tefsir verilerini getir (fallback)

    Bu yardımcı, modular yapıdaki yerel dosyalardan okunan veriyi geri döndürür:
    backend/uploads/tefsir/{lang}/{folder}/text/{surah}.json
    """
    result = _get_local_tafsir_modular(surah, ayah, source)

    if result:
        return result

    return {
        'tr-short': {
            'name': 'Kısa Açıklama',
            'text': 'Bu ayet için yerel tefsir verisi bulunamadı.'
        }
    }


def _get_local_word_by_word(surah, ayah):
    """
    Yerel kelime kelime çeviri verilerini getir (fallback)
    """
    # Fatiha 1. ayet örneği
    local_words = {
        '1': {
            1: [
                {'position': 1, 'arabic': 'بِسۡمِ', 'transliteration': 'bismi', 'translation': 'adıyla', 'root': 'س م و'},
                {'position': 2, 'arabic': 'ٱللَّهِ', 'transliteration': 'Allāhi', 'translation': 'Allah\'ın', 'root': 'ا ل ه'},
                {'position': 3, 'arabic': 'ٱلرَّحۡمَٰنِ', 'transliteration': 'ar-Raḥmāni', 'translation': 'Rahman olan', 'root': 'ر ح م'},
                {'position': 4, 'arabic': 'ٱلرَّحِيمِ', 'transliteration': 'ar-Raḥīmi', 'translation': 'Rahim olan', 'root': 'ر ح م'}
            ]
        }
    }
    
    if str(surah) in local_words and ayah in local_words[str(surah)]:
        return local_words[str(surah)][ayah]
    
    return []


# ============================================================================
# PDF ROUTES
# ============================================================================
def get_pdf_info():
    """
    PDF dosya bilgilerini döndürür
    """
    try:
        # PDF dosyaları klasörü
        base_dir = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
        pdf_folder = os.path.join(base_dir, 'uploads', 'quran-pdf')
        
        # PDF dosyası adı
        pdf_filename = "kuran-meal.pdf"
        pdf_path = os.path.join(pdf_folder, pdf_filename)
        
        if not os.path.exists(pdf_path):
            return jsonify({
                'success': False,
                'exists': False,
                'message': 'PDF dosyası bulunamadı'
            }), 404
        
        # Dosya boyutu
        file_size = os.path.getsize(pdf_path)
        size_mb = round(file_size / (1024 * 1024), 2)
        
        return jsonify({
            'success': True,
            'exists': True,
            'filename': pdf_filename,
            'size': file_size,
            'sizeFormatted': f'{size_mb} MB'
        })
        
    except Exception as e:
        logger.error(f"[PDF] Info error: {e}")
        return jsonify({'success': False, 'message': str(e)}), 500

def serve_quran_pdf():
    """
    Kur'an PDF dosyasını serve eder
    """
    try:
        from flask import send_file
        
        # PDF dosyaları klasörü
        base_dir = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
        pdf_folder = os.path.join(base_dir, 'uploads', 'quran-pdf')
        pdf_filename = "kuran-meal.pdf"
        pdf_path = os.path.join(pdf_folder, pdf_filename)
        
        if not os.path.exists(pdf_path):
            logger.warning(f"[PDF] File not found: {pdf_path}")
            return jsonify({'error': 'PDF file not found'}), 404
        
        logger.info(f"[PDF] Serving PDF: {pdf_filename}")
        return send_file(
            pdf_path,
            mimetype='application/pdf',
            as_attachment=True,
            download_name='kuran-meal.pdf'
        )
        
    except Exception as e:
        logger.error(f"[PDF] Error serving pdf: {e}")
        return jsonify({'error': 'Failed to serve pdf file'}), 500


# ============================================================================
# AYET-BAZLI AUDIO ROUTES
def get_ayet_audio_info(surah):
    """
    Belirli bir sure için tüm ayetlerin audio bilgilerini getir
    
    Response:
    {
        'success': True,
        'surah': 1,
        'data': {
            'index': '001',
            'count': 7,
            'verses': {
                '1': {'file': '001.mp3', 'size': 27426, 'unit': '26,78 KB'},
                '2': {'file': '002.mp3', 'size': 26773, 'unit': '26,15 KB'},
                ...
            }
        }
    }
    """
    try:
        logger.info(f"🎵 [AYET AUDIO] Info request for surah {surah}")
        
        # Base directory bulma
        base_dir = _get_base_dir()
        
        # Service instance
        from backend.services.quran_ayet_audio_service import QuranAyetAudioService
        service = QuranAyetAudioService(base_dir)
        
        # Ayet audio bilgilerini al
        info = service.get_ayet_audio_info(surah)
        
        if not info:
            return jsonify({
                'success': False,
                'message': f'Sure {surah} için ayet audio bilgisi bulunamadı'
            }), 404
        
        logger.info(f"✅ [AYET AUDIO] Info returned for surah {surah}: {info['count']} ayetler")
        
        return jsonify({
            'success': True,
            'surah': surah,
            'data': info
        })
        
    except Exception as e:
        import traceback
        logger.error(f"❌ [AYET AUDIO] Info error: {str(e)}")
        logger.error(traceback.format_exc())
        return jsonify({'success': False, 'message': str(e)}), 500
def serve_ayet_audio(surah, ayah):
    """
    Belirli bir ayet için MP3 dosyasını serve et
    
    Örnek: /api/quran/ayet-audio/1/1 -> Fatiha 1. ayet
    """
    try:
        logger.info(f"🎵 [AYET AUDIO] Serving surah {surah}, ayah {ayah}")
        
        # Base directory
        base_dir = _get_base_dir()
        
        # Service instance
        from backend.services.quran_ayet_audio_service import QuranAyetAudioService
        service = QuranAyetAudioService(base_dir)
        
        # MP3 dosyası yolu
        mp3_path = service.get_ayet_audio_path(surah, ayah)
        
        if not mp3_path:
            logger.warning(f"❌ [AYET AUDIO] MP3 not found: surah {surah}, ayah {ayah}")
            return jsonify({
                'error': f'Ayet MP3 bulunamadı: Sure {surah}, Ayet {ayah}'
            }), 404
        
        logger.info(f"✅ [AYET AUDIO] Serving MP3: {mp3_path}")
        
        return send_file(
            mp3_path,
            mimetype='audio/mpeg',
            as_attachment=False,
            download_name=f'surah_{surah:03d}_ayah_{ayah:03d}.mp3'
        )
        
    except Exception as e:
        import traceback
        logger.error(f"❌ [AYET AUDIO] Serve error: {str(e)}")
        logger.error(traceback.format_exc())
        return jsonify({'error': 'Failed to serve ayet audio'}), 500
def check_ayet_audio_exists(surah, ayah):
    """
    Belirli bir ayetin MP3 dosyasının var olup olmadığını kontrol et
    """
    try:
        base_dir = _get_base_dir()
        
        from backend.services.quran_ayet_audio_service import QuranAyetAudioService
        service = QuranAyetAudioService(base_dir)
        
        exists = service.check_ayet_audio_exists(surah, ayah)
        
        return jsonify({
            'success': True,
            'surah': surah,
            'ayah': ayah,
            'exists': exists
        })
        
    except Exception as e:
        logger.error(f"❌ [AYET AUDIO] Check error: {str(e)}")
        return jsonify({'success': False, 'message': str(e)}), 500
def get_all_ayet_audio_status():
    """
    Tüm surelerin ayet audio durumunu döndür
    
    Response:
    {
        'success': True,
        'data': {
            '1': {'available': True, 'count': 7},
            '2': {'available': True, 'count': 286},
            ...
        }
    }
    """
    try:
        logger.info("🎵 [AYET AUDIO] All status request")
        
        base_dir = _get_base_dir()
        
        from backend.services.quran_ayet_audio_service import QuranAyetAudioService
        service = QuranAyetAudioService(base_dir)
        
        status = service.get_all_sures_ayet_audio_status()
        
        logger.info(f"✅ [AYET AUDIO] Status returned for {len(status)} surahs")
        
        return jsonify({
            'success': True,
            'data': status
        })
        
    except Exception as e:
        import traceback
        logger.error(f"❌ [AYET AUDIO] Status error: {str(e)}")
        logger.error(traceback.format_exc())
        return jsonify({'success': False, 'message': str(e)}), 500


# ============================================================================
# HELPER FUNCTIONS
# ============================================================================

def _get_base_dir():
    """Backend base directory'yi bul"""
    # Önce app.py'den dene
    try:
        from backend.app import BASE_DIR
        return BASE_DIR
    except:
        pass
    
    # Flask root path
    try:
        return current_app.root_path
    except:
        pass
    
    # Bu dosyanın konumundan hesapla
    return os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


# ============================================================================
# TRANSLATION PACK ROUTES (İndirilebilir Çeviri Paketleri)
# Veri kaynağı: uploads/quran_data/<lang>/<translator>/text/<surah>.json
# ============================================================================

# Dil adları ve yön bilgisi
_LANGUAGE_META = {
    'am': {'name': 'Amharca', 'direction': 'ltr'},
    'ar': {'name': 'Arapça', 'direction': 'rtl'},
    'az': {'name': 'Azerice', 'direction': 'ltr'},
    'ba': {'name': 'Başkurtça', 'direction': 'ltr'},
    'ber': {'name': 'Berberice', 'direction': 'ltr'},
    'bg': {'name': 'Bulgarca', 'direction': 'ltr'},
    'bn': {'name': 'Bengalce', 'direction': 'ltr'},
    'bs': {'name': 'Boşnakça', 'direction': 'ltr'},
    'ce': {'name': 'Çeçence', 'direction': 'ltr'},
    'cs': {'name': 'Çekçe', 'direction': 'ltr'},
    'de': {'name': 'Almanca', 'direction': 'ltr'},
    'dv': {'name': 'Divehice', 'direction': 'rtl'},
    'en': {'name': 'İngilizce', 'direction': 'ltr'},
    'es': {'name': 'İspanyolca', 'direction': 'ltr'},
    'fa': {'name': 'Farsça', 'direction': 'rtl'},
    'fr': {'name': 'Fransızca', 'direction': 'ltr'},
    'ha': {'name': 'Hausaca', 'direction': 'ltr'},
    'hi': {'name': 'Hintçe', 'direction': 'ltr'},
    'id': {'name': 'Endonezce', 'direction': 'ltr'},
    'it': {'name': 'İtalyanca', 'direction': 'ltr'},
    'ja': {'name': 'Japonca', 'direction': 'ltr'},
    'ko': {'name': 'Korece', 'direction': 'ltr'},
    'ku': {'name': 'Kürtçe', 'direction': 'ltr'},
    'ml': {'name': 'Malayalamca', 'direction': 'ltr'},
    'ms': {'name': 'Malayca', 'direction': 'ltr'},
    'my': {'name': 'Birmanca', 'direction': 'ltr'},
    'nl': {'name': 'Hollandaca', 'direction': 'ltr'},
    'no': {'name': 'Norveççe', 'direction': 'ltr'},
    'pl': {'name': 'Lehçe', 'direction': 'ltr'},
    'ps': {'name': 'Peştuca', 'direction': 'rtl'},
    'pt': {'name': 'Portekizce', 'direction': 'ltr'},
    'ro': {'name': 'Romence', 'direction': 'ltr'},
    'ru': {'name': 'Rusça', 'direction': 'ltr'},
    'sd': {'name': 'Sindice', 'direction': 'rtl'},
    'si': {'name': 'Sinhala', 'direction': 'ltr'},
    'so': {'name': 'Somalice', 'direction': 'ltr'},
    'sq': {'name': 'Arnavutça', 'direction': 'ltr'},
    'sv': {'name': 'İsveççe', 'direction': 'ltr'},
    'sw': {'name': 'Svahili', 'direction': 'ltr'},
    'ta': {'name': 'Tamilce', 'direction': 'ltr'},
    'tg': {'name': 'Tacikçe', 'direction': 'ltr'},
    'th': {'name': 'Tayca', 'direction': 'ltr'},
    'tr': {'name': 'Türkçe', 'direction': 'ltr'},
    'tt': {'name': 'Tatarca', 'direction': 'ltr'},
    'ug': {'name': 'Uygurca', 'direction': 'rtl'},
    'ur': {'name': 'Urduca', 'direction': 'rtl'},
    'uz': {'name': 'Özbekçe', 'direction': 'ltr'},
    'zh': {'name': 'Çince', 'direction': 'ltr'},
}

# Katalog cache
_translations_catalog_cache = None
_translations_catalog_mtime = 0


def _get_quran_data_dir():
    """uploads/quran_data dizinini döndür"""
    base_dir = _get_base_dir()
    return os.path.join(base_dir, 'uploads', 'quran_data')


def _build_translations_catalog():
    """
    uploads/quran_data klasör yapısını tarayarak çeviri kataloğu oluştur.
    Yapı: <lang>/<translator>/text/<surah>.json
    """
    global _translations_catalog_cache, _translations_catalog_mtime
    
    data_dir = _get_quran_data_dir()
    
    if not os.path.isdir(data_dir):
        if _translations_catalog_cache and _translations_catalog_cache.get('total', 0) > 0:
            return _translations_catalog_cache
        try:
            from backend.services.hf_archive_store import get_archive
        except ImportError:
            from services.hf_archive_store import get_archive
        zf = get_archive('quran_data.zip')
        if not zf:
            logger.warning(f"[TRANSLATIONS] quran_data dir not found and HF zip unavailable: {data_dir}")
            return {'total': 0, 'translations': []}
        translations = []
        for lang_code in zf.list_dirs('quran_data'):
            lang_meta = _LANGUAGE_META.get(lang_code, {'name': lang_code.upper(), 'direction': 'ltr'})
            for translator_name in zf.list_dirs(f'quran_data/{lang_code}'):
                if translator_name == 'transliteration':
                    continue
                text_prefix = f'quran_data/{lang_code}/{translator_name}/text'
                surah_files = zf.list_files(text_prefix, '.json')
                if not surah_files:
                    continue
                total_size = sum(sz for _, sz in surah_files)
                meta = zf.read_json(f'quran_data/{lang_code}/{translator_name}/surahs_metadata.json')
                verse_count = sum(s.get('numberOfAyahs', 0) for s in meta) if isinstance(meta, list) else 6236
                translations.append({
                    'key': f"{lang_code}-{translator_name}",
                    'name': translator_name.replace('-', ' ').replace('_', ' ').title(),
                    'language': lang_code,
                    'language_name': lang_meta['name'],
                    'direction': lang_meta['direction'],
                    'verse_count': verse_count,
                    'size_bytes': total_size,
                    'surah_count': len(surah_files),
                })
        catalog = {'total': len(translations), 'translations': translations}
        if translations:
            _translations_catalog_cache = catalog
            logger.info(f"✅ [TRANSLATIONS] Catalog built from HF zip: {len(translations)} translations")
        return catalog
    
    # Cache kontrolü - klasör değişmediyse cache'den dön
    try:
        current_mtime = os.path.getmtime(data_dir)
        if _translations_catalog_cache and current_mtime <= _translations_catalog_mtime:
            return _translations_catalog_cache
    except:
        pass
    
    translations = []
    
    for lang_code in sorted(os.listdir(data_dir)):
        lang_dir = os.path.join(data_dir, lang_code)
        if not os.path.isdir(lang_dir):
            continue
        
        lang_meta = _LANGUAGE_META.get(lang_code, {'name': lang_code.upper(), 'direction': 'ltr'})
        
        for translator_name in sorted(os.listdir(lang_dir)):
            translator_dir = os.path.join(lang_dir, translator_name)
            text_dir = os.path.join(translator_dir, 'text')
            
            if not os.path.isdir(text_dir):
                continue
            
            # transliteration klasörünü atla
            if translator_name == 'transliteration':
                continue
            
            # Ayet sayısını hesapla
            verse_count = 0
            surah_files = [f for f in os.listdir(text_dir) if f.endswith('.json')]
            
            # Boyut hesapla
            total_size = 0
            for sf in surah_files:
                sf_path = os.path.join(text_dir, sf)
                total_size += os.path.getsize(sf_path)
                # İlk sure dosyasından ayet sayısı örneği almak yerine dosya sayısını kullan
            
            # Hızlı ayet sayısı: metadata varsa oradan al
            meta_path = os.path.join(translator_dir, 'surahs_metadata.json')
            if os.path.exists(meta_path):
                try:
                    with open(meta_path, 'r', encoding='utf-8') as f:
                        meta = json.load(f)
                    verse_count = sum(s.get('numberOfAyahs', 0) for s in meta)
                except:
                    verse_count = 6236  # Varsayılan toplam ayet sayısı
            else:
                verse_count = 6236
            
            # Benzersiz key: lang-translator (ör: tr-vakfi, en-sahih)
            key = f"{lang_code}-{translator_name}"
            
            translations.append({
                'key': key,
                'name': translator_name.replace('-', ' ').replace('_', ' ').title(),
                'language': lang_code,
                'language_name': lang_meta['name'],
                'direction': lang_meta['direction'],
                'verse_count': verse_count,
                'size_bytes': total_size,
                'surah_count': len(surah_files),
            })
    
    catalog = {
        'total': len(translations),
        'translations': translations
    }
    
    _translations_catalog_cache = catalog
    _translations_catalog_mtime = os.path.getmtime(data_dir) if os.path.isdir(data_dir) else 0
    
    logger.info(f"✅ [TRANSLATIONS] Catalog built: {len(translations)} translations from quran_data")
    return catalog
@quran_bp.route('/translations/list', methods=['GET'])
@quran_bp.route('/translations', methods=['GET'])
def list_translation_packs():
    """
    Mevcut çeviri paketlerinin listesini döndür.
    Veri kaynağı: uploads/quran_data/<lang>/<translator>/text/*.json
    
    Response:
    {
      "success": true,
      "total": 80,
      "translations": [
        {
          "key": "tr-vakfi",
          "name": "Vakfi",
          "language": "tr",
          "language_name": "Türkçe",
          "direction": "ltr",
          "verse_count": 6236,
          "size_bytes": 739456
        },
        ...
      ]
    }
    """
    try:
        catalog = _build_translations_catalog()
        
        if catalog['total'] == 0:
            data_dir = _get_quran_data_dir()
            logger.warning(f"[TRANSLATIONS] No translations found in: {data_dir}")
            return jsonify({
                'success': False,
                'message': 'Çeviri verisi bulunamadı'
            }), 404
        
        logger.info(f"✅ [TRANSLATIONS] Catalog returned: {catalog['total']} translations")
        
        return jsonify({
            'success': True,
            'total': catalog['total'],
            'translations': catalog['translations']
        })
        
    except Exception as e:
        logger.error(f"❌ [TRANSLATIONS] List error: {str(e)}")
        return jsonify({'success': False, 'message': str(e)}), 500


@quran_bp.route('/translations/download/<string:translator_key>', methods=['GET'])
@device_aware_auth
def download_translation_pack(user, translator_key):
    """
    Belirli bir çevirmenin tüm çeviri verisini JSON olarak döndür.
    Key formatı: <lang>-<translator> (ör: tr-vakfi, en-sahih)
    
    Veri kaynağı: uploads/quran_data/<lang>/<translator>/text/<surah>.json
    
    Response:
    {
      "key": "tr-vakfi",
      "name": "Vakfi",
      "language": "tr",
      "direction": "ltr",
      "verse_count": 6236,
      "surahs": {
        "1": [{"verse": 1, "text": "..."}],
        "2": [{"verse": 1, "text": "..."}, ...],
        ...
      }
    }
    """
    try:
        # Güvenlik: Sadece alfanumerik, tire ve alt çizgi karakterlerine izin ver
        if not translator_key.replace('-', '').replace('_', '').isalnum():
            return jsonify({'success': False, 'message': 'Geçersiz çevirmen kodu'}), 400
        
        # Key'den lang ve translator'ı ayır (ör: tr-vakfi -> tr, vakfi)
        parts = translator_key.split('-', 1)
        if len(parts) != 2:
            return jsonify({'success': False, 'message': 'Geçersiz key formatı. Beklenen: <lang>-<translator>'}), 400
        
        lang_code, translator_name = parts
        
        data_dir = _get_quran_data_dir()
        text_dir = os.path.join(data_dir, lang_code, translator_name, 'text')
        surahs = {}
        verse_count = 0

        if os.path.isdir(text_dir):
            for filename in sorted(os.listdir(text_dir), key=lambda x: int(x.replace('.json', '')) if x.replace('.json', '').isdigit() else 0):
                if not filename.endswith('.json'):
                    continue
                surah_num = filename.replace('.json', '')
                filepath = os.path.join(text_dir, filename)
                try:
                    with open(filepath, 'r', encoding='utf-8') as f:
                        surah_data = json.load(f)
                    ayahs = surah_data.get('ayahs', [])
                    surahs[surah_num] = [
                        {
                            'verse': a.get('numberInSurah', a.get('number', i + 1)),
                            'text': a.get('text', '')
                        }
                        for i, a in enumerate(ayahs)
                    ]
                    verse_count += len(ayahs)
                except Exception as e:
                    logger.warning(f"[TRANSLATIONS] Error reading {filepath}: {e}")
                    continue
        else:
            try:
                from backend.services.hf_archive_store import get_archive
            except ImportError:
                from services.hf_archive_store import get_archive
            zf = get_archive('quran_data.zip')
            text_prefix = f'quran_data/{lang_code}/{translator_name}/text'
            zip_files = zf.list_files(text_prefix, '.json') if zf else []
            if not zip_files:
                logger.warning(f"[TRANSLATIONS] Pack not found: {translator_key}")
                return jsonify({
                    'success': False,
                    'message': f'Çeviri paketi bulunamadı: {translator_key}'
                }), 404
            for filename, _ in sorted(zip_files, key=lambda x: int(x[0].replace('.json', '')) if x[0].replace('.json', '').isdigit() else 0):
                surah_num = filename.replace('.json', '')
                surah_data = zf.read_json(f'{text_prefix}/{filename}')
                if not isinstance(surah_data, dict):
                    continue
                ayahs = surah_data.get('ayahs', [])
                surahs[surah_num] = [
                    {
                        'verse': a.get('numberInSurah', a.get('number', i + 1)),
                        'text': a.get('text', '')
                    }
                    for i, a in enumerate(ayahs)
                ]
                verse_count += len(ayahs)
        
        if not surahs:
            return jsonify({
                'success': False,
                'message': f'Çeviri verisi boş: {translator_key}'
            }), 404
        
        lang_meta = _LANGUAGE_META.get(lang_code, {'name': lang_code.upper(), 'direction': 'ltr'})
        
        pack = {
            'key': translator_key,
            'name': translator_name.replace('-', ' ').replace('_', ' ').title(),
            'language': lang_code,
            'language_name': lang_meta['name'],
            'direction': lang_meta['direction'],
            'verse_count': verse_count,
            'surahs': surahs
        }
        
        logger.info(f"📥 [TRANSLATIONS] Serving pack: {translator_key} ({len(surahs)} surahs, {verse_count} verses)")
        
        return jsonify(pack)
        
    except Exception as e:
        logger.error(f"❌ [TRANSLATIONS] Download error: {str(e)}")
        return jsonify({'success': False, 'message': str(e)}), 500


# ============================================================================
# TIMING-AUDIO / RECITER EDITIONS
# ============================================================================

_RECITER_NAMES = {
    # Arabic reciters
    'abdulbasitmurattal': 'Abdul Basit (Murattal)',
    'abdullahbasfar': 'Abdullah Basfar',
    'abdulsamad': 'Abdul Samad',
    'abdurrahmaansudais': 'Abdurrahman As-Sudais',
    'ahmedajamy': 'Ahmed Al-Ajamy',
    'alafasy': 'Mishary Rashid Alafasy',
    'aymanswoaid': 'Ayman Suwaid',
    'hanirifai': 'Hani Ar-Rifai',
    'hudhaify': 'Ali Al-Hudhaify',
    'husary': 'Mahmoud Khalil Al-Husary',
    'husarymujawwad': 'Al-Husary (Mujawwad)',
    'ibrahimakhbar': 'Ibrahim Al-Akhbar',
    'mahermuaiqly': 'Maher Al-Muaiqly',
    'minshawi': 'Mohamed Siddiq Al-Minshawi',
    'minshawimujawwad': 'Al-Minshawi (Mujawwad)',
    'muhammadayyoub': 'Muhammad Ayyoub',
    'muhammadjibreel': 'Muhammad Jibreel',
    'parhizgar': 'Parhizgar',
    'saoodshuraym': 'Saud Ash-Shuraym',
    'shaatree': 'Abu Bakr Ash-Shaatree',
    # Non-Arabic reciters
    'walk': 'Ibrahim Walk (English)',
    'hedayatfarfooladvand': 'Hedayatfar Fooladvand',
    'leclerc': 'Yusuf Leclerc',
    'kuliev-audio': 'Elmir Kuliev',
    'kuliev-audio-2': 'Elmir Kuliev (2)',
    'khan': 'Fateh Muhammad Jalandhari',
    'chinese': 'Chinese Translation Audio',
}

_reciters_catalog_cache = None
_reciters_catalog_mtime = 0


def _build_reciters_catalog():
    """
    uploads/quran_data klasörünü tarayarak timing-audio kari listesi oluştur.
    Yapı: <lang>/<reciter>/timing-audio/<surah>.json
    """
    global _reciters_catalog_cache, _reciters_catalog_mtime

    data_dir = _get_quran_data_dir()
    if not os.path.isdir(data_dir):
        return {'total': 0, 'reciters': []}

    try:
        current_mtime = os.path.getmtime(data_dir)
        if _reciters_catalog_cache and current_mtime <= _reciters_catalog_mtime:
            return _reciters_catalog_cache
    except:
        pass

    reciters = []

    for lang_code in sorted(os.listdir(data_dir)):
        lang_dir = os.path.join(data_dir, lang_code)
        if not os.path.isdir(lang_dir):
            continue

        lang_meta = _LANGUAGE_META.get(lang_code, {'name': lang_code.upper(), 'direction': 'ltr'})

        for reciter_name in sorted(os.listdir(lang_dir)):
            timing_dir = os.path.join(lang_dir, reciter_name, 'timing-audio')
            if not os.path.isdir(timing_dir):
                continue

            surah_files = [f for f in os.listdir(timing_dir) if f.endswith('.json')]
            total_size = sum(
                os.path.getsize(os.path.join(timing_dir, sf))
                for sf in surah_files
            )

            # İlk dosyadan örnek audio URL al
            sample_audio = None
            try:
                first_file = sorted(surah_files, key=lambda x: int(x.replace('.json', '')))[0]
                with open(os.path.join(timing_dir, first_file), 'r', encoding='utf-8') as f:
                    data = json.load(f)
                ayahs = data.get('ayahs', [])
                if ayahs:
                    sample_audio = ayahs[0].get('audio', '')
            except:
                pass

            key = f"{lang_code}/{reciter_name}"
            display_name = _RECITER_NAMES.get(reciter_name, reciter_name.replace('-', ' ').replace('_', ' ').title())

            reciters.append({
                'key': key,
                'name': display_name,
                'reciter_id': reciter_name,
                'language': lang_code,
                'language_name': lang_meta['name'],
                'surah_count': len(surah_files),
                'size_bytes': total_size,
                'sample_audio': sample_audio or '',
            })

    catalog = {'total': len(reciters), 'reciters': reciters}
    _reciters_catalog_cache = catalog
    _reciters_catalog_mtime = os.path.getmtime(data_dir) if os.path.isdir(data_dir) else 0
    logger.info(f"✅ [RECITERS] Catalog built: {len(reciters)} reciters from quran_data")
    return catalog

def list_reciters():
    """Mevcut timing-audio kari edisyonlarının listesini döndür."""
    try:
        catalog = _build_reciters_catalog()
        return jsonify({
            'success': True,
            'total': catalog['total'],
            'reciters': catalog['reciters']
        })
    except Exception as e:
        logger.error(f"❌ [RECITERS] List error: {str(e)}")
        return jsonify({'success': False, 'message': str(e)}), 500


@quran_bp.route('/reciters/surah/<string:reciter_key>/<int:surah>', methods=['GET'])
@device_aware_auth
def get_reciter_surah(user, reciter_key, surah):
    """
    Belirli bir kari'nin bir sure timing-audio verisini döndür.
    reciter_key: <lang>/<reciter_id> (ör: ar/alafasy, en/walk)
    """
    try:
        # Güvenlik kontrolü
        parts = reciter_key.split('/', 1)
        if len(parts) != 2:
            return jsonify({'success': False, 'message': 'Geçersiz key'}), 400

        lang_code, reciter_id = parts
        if not lang_code.isalpha() or not reciter_id.replace('-', '').replace('_', '').isalnum():
            return jsonify({'success': False, 'message': 'Geçersiz key'}), 400

        data_dir = _get_quran_data_dir()
        filepath = os.path.join(data_dir, lang_code, reciter_id, 'timing-audio', f'{surah}.json')

        if not os.path.exists(filepath):
            return jsonify({'success': False, 'message': 'Sure bulunamadı'}), 404

        with open(filepath, 'r', encoding='utf-8') as f:
            data = json.load(f)

        return jsonify({'success': True, 'data': data})

    except Exception as e:
        logger.error(f"❌ [RECITERS] Surah error: {str(e)}")
        return jsonify({'success': False, 'message': str(e)}), 500


# ============================================================================
# BLUEPRINT REGISTRATION
# ============================================================================

def register_quran_routes(app):
    """Quran routes'ları app'e kaydet"""
    app.register_blueprint(quran_bp, url_prefix='/api/quran')

