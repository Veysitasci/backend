# -*- coding: utf-8 -*-
"""
Hadith Data API Routes
uploads/hadith_data klasöründeki çoklu dil hadis verilerini sunan API.
Token-authenticated endpoints ile korunur.
"""
from flask import Blueprint, request, jsonify, current_app
try:
    from utils.decorators import token_required, developer_token_required, token_optional
except ImportError:
    from backend.utils.decorators import token_required, developer_token_required, token_optional
import os
import json
import logging
import re
from functools import lru_cache
import hashlib

logger = logging.getLogger(__name__)

hadith_bp = Blueprint('hadith_bp', __name__, url_prefix='/api/hadith')

# ======================== LANGUAGE MAP ========================
LANGUAGE_NAMES = {
    'ak': 'Akanca', 'am': 'Amharca', 'ar': 'Arapça', 'as': 'Assamca',
    'az': 'Azerice', 'bg': 'Bulgarca', 'bm': 'Bambaraca', 'bn': 'Bengalce',
    'bs': 'Boşnakça', 'cs': 'Çekçe', 'da': 'Danca', 'de': 'Almanca',
    'el': 'Yunanca', 'en': 'İngilizce', 'es': 'İspanyolca', 'fa': 'Farsça',
    'ff': 'Fulaca', 'fr': 'Fransızca', 'gu': 'Güceratça', 'ha': 'Hausaca',
    'hi': 'Hintçe', 'hu': 'Macarca', 'id': 'Endonezce', 'it': 'İtalyanca',
    'ja': 'Japonca', 'ka': 'Gürcüce', 'km': 'Kmerce', 'kn': 'Kannadaca',
    'ku': 'Kürtçe', 'ky': 'Kırgızca', 'ln': 'Lingalaca', 'lt': 'Litvanca',
    'mg': 'Malgaşça', 'mk': 'Makedonca', 'ml': 'Malayalamca', 'mos': 'Mosice',
    'mr': 'Maratça', 'my': 'Birmanca', 'ne': 'Nepalce', 'nl': 'Felemenkçe',
    'om': 'Oromoca', 'pa': 'Pencapça', 'prs': 'Darice', 'ps': 'Peştuca',
    'pt': 'Portekizce', 'rn': 'Kirundice', 'ro': 'Romence', 'ru': 'Rusça',
    'rw': 'Kinyarvandaca', 'si': 'Sinhalaca', 'so': 'Somalice', 'sq': 'Arnavutça',
    'sr': 'Sırpça', 'sv': 'İsveççe', 'sw': 'Svahilice', 'ta': 'Tamilce',
    'te': 'Teluguca', 'tg': 'Tacikçe', 'th': 'Tayca', 'tl': 'Filipince',
    'tr': 'Türkçe', 'ug': 'Uygurca', 'uk': 'Ukraynaca', 'ur': 'Urduca',
    'uz': 'Özbekçe', 'vi': 'Vietnamca', 'wo': 'Volofça', 'yao': 'Yaoca',
    'yo': 'Yorubaca', 'zh': 'Çince',
}

COLLECTION_DISPLAY = {
    'bukhari': {'name': 'Sahîh-i Buhârî', 'icon': '📗', 'sort': 1},
    'muslim': {'name': 'Sahîh-i Müslim', 'icon': '📘', 'sort': 2},
    'tirmidhi': {'name': 'Sünen-i Tirmizî', 'icon': '📙', 'sort': 3},
    'abudawud': {'name': 'Sünen-i Ebû Dâvûd', 'icon': '📕', 'sort': 4},
    'nasai': {'name': "Sünen-i Nesâî", 'icon': '📒', 'sort': 5},
    'ibnmajah': {'name': 'Sünen-i İbn Mâce', 'icon': '📓', 'sort': 6},
    'malik': {'name': 'Muvatta', 'icon': '📔', 'sort': 7},
    'hadeethenc': {'name': 'Açıklamalı Seçme Hadisler', 'icon': '🌐', 'sort': 8},
    'nawawi': {'name': "Nevevî'nin Kırk Hadisi", 'icon': '⭐', 'sort': 9},
    'qudsi': {'name': 'Kudsî Hadisler', 'icon': '✨', 'sort': 10},
    'riyazus_salihin': {'name': 'Riyâzü\'s-Sâlihîn', 'icon': '🌿', 'sort': 11},
    'dehlawi': {'name': 'Dehlevî', 'icon': '📖', 'sort': 12},
}

# Dile özel koleksiyon adları
COLLECTION_NAMES_I18N = {
    'en': {
        'bukhari': 'Sahih al-Bukhari',
        'muslim': 'Sahih Muslim',
        'tirmidhi': 'Jami at-Tirmidhi',
        'abudawud': 'Sunan Abu Dawud',
        'nasai': "Sunan an-Nasa'i",
        'ibnmajah': 'Sunan Ibn Majah',
        'malik': 'Muwatta Malik',
        'hadeethenc': 'Selected Hadiths with Explanations',
        'nawawi': "An-Nawawi's Forty Hadiths",
        'qudsi': 'Hadith Qudsi',
        'riyazus_salihin': 'Riyad as-Salihin',
        'dehlawi': 'Dehlawi',
    },
    'ar': {
        'bukhari': 'صحيح البخاري',
        'muslim': 'صحيح مسلم',
        'tirmidhi': 'جامع الترمذي',
        'abudawud': 'سنن أبي داود',
        'nasai': 'سنن النسائي',
        'ibnmajah': 'سنن ابن ماجه',
        'malik': 'موطأ مالك',
        'hadeethenc': 'أحاديث مختارة مع الشرح',
        'nawawi': 'الأربعون النووية',
        'qudsi': 'الأحاديث القدسية',
        'riyazus_salihin': 'رياض الصالحين',
        'dehlawi': 'الدهلوي',
    },
    'fr': {
        'bukhari': 'Sahih al-Bukhari',
        'muslim': 'Sahih Muslim',
        'tirmidhi': 'Jami at-Tirmidhi',
        'abudawud': 'Sunan Abu Dawud',
        'nasai': "Sunan an-Nasa'i",
        'ibnmajah': 'Sunan Ibn Majah',
        'malik': 'Muwatta Malik',
        'hadeethenc': 'Hadiths choisis avec explications',
        'nawawi': 'Les Quarante Hadiths de Nawawi',
        'qudsi': 'Hadith Qudsi',
        'riyazus_salihin': 'Riyad as-Salihin',
        'dehlawi': 'Dehlawi',
    },
    'de': {
        'bukhari': 'Sahih al-Bukhari',
        'muslim': 'Sahih Muslim',
        'tirmidhi': 'Jami at-Tirmidhi',
        'abudawud': 'Sunan Abu Dawud',
        'nasai': "Sunan an-Nasa'i",
        'ibnmajah': 'Sunan Ibn Majah',
        'malik': 'Muwatta Malik',
        'hadeethenc': 'Ausgewählte Hadithe mit Erklärungen',
        'nawawi': 'Die Vierzig Hadithe von Nawawi',
        'qudsi': 'Hadith Qudsi',
        'riyazus_salihin': 'Riyad as-Salihin',
        'dehlawi': 'Dehlawi',
    },
    'es': {
        'bukhari': 'Sahih al-Bujari',
        'muslim': 'Sahih Muslim',
        'tirmidhi': 'Yami at-Tirmidhi',
        'abudawud': 'Sunan Abu Dawud',
        'nasai': "Sunan an-Nasa'i",
        'ibnmajah': 'Sunan Ibn Mayah',
        'malik': 'Muwatta Malik',
        'hadeethenc': 'Hadices selectos con explicaciones',
        'nawawi': 'Los Cuarenta Hadices de Nawawi',
        'qudsi': 'Hadiz Qudsi',
        'riyazus_salihin': 'Riyad as-Salihin',
        'dehlawi': 'Dehlawi',
    },
    'ru': {
        'bukhari': 'Сахих аль-Бухари',
        'muslim': 'Сахих Муслим',
        'tirmidhi': 'Джами ат-Тирмизи',
        'abudawud': 'Сунан Абу Дауд',
        'nasai': 'Сунан ан-Насаи',
        'ibnmajah': 'Сунан ибн Маджа',
        'malik': 'Муватта Малик',
        'hadeethenc': 'Избранные хадисы с пояснениями',
        'nawawi': 'Сорок хадисов ан-Навави',
        'qudsi': 'Хадисы Кудси',
        'riyazus_salihin': 'Рияд ас-Салихин',
        'dehlawi': 'Дехлеви',
    },
    'id': {
        'bukhari': 'Shahih Bukhari',
        'muslim': 'Shahih Muslim',
        'tirmidhi': 'Jami at-Tirmidzi',
        'abudawud': 'Sunan Abu Dawud',
        'nasai': "Sunan an-Nasa'i",
        'ibnmajah': 'Sunan Ibnu Majah',
        'malik': 'Muwaththa Malik',
        'hadeethenc': 'Hadis Pilihan dengan Penjelasan',
        'nawawi': 'Empat Puluh Hadis Nawawi',
        'qudsi': 'Hadis Qudsi',
        'riyazus_salihin': 'Riyadhus Shalihin',
        'dehlawi': 'Dehlawi',
    },
    'ur': {
        'bukhari': 'صحیح بخاری',
        'muslim': 'صحیح مسلم',
        'tirmidhi': 'جامع ترمذی',
        'abudawud': 'سنن ابو داؤد',
        'nasai': 'سنن نسائی',
        'ibnmajah': 'سنن ابن ماجہ',
        'malik': 'موطا مالک',
        'hadeethenc': 'منتخب احادیث مع تشریح',
        'nawawi': 'اربعین نووی',
        'qudsi': 'احادیث قدسی',
        'riyazus_salihin': 'ریاض الصالحین',
        'dehlawi': 'دہلوی',
    },
    'ms': {
        'bukhari': 'Sahih Bukhari',
        'muslim': 'Sahih Muslim',
        'tirmidhi': 'Jami at-Tirmizi',
        'abudawud': 'Sunan Abu Daud',
        'nasai': "Sunan an-Nasai",
        'ibnmajah': 'Sunan Ibnu Majah',
        'malik': 'Muwatta Malik',
        'hadeethenc': 'Hadis Terpilih dengan Penerangan',
        'nawawi': 'Empat Puluh Hadis Nawawi',
        'qudsi': 'Hadis Qudsi',
        'riyazus_salihin': 'Riyadus Salihin',
        'dehlawi': 'Dehlawi',
    },
    'pt': {
        'bukhari': 'Sahih al-Bukhari',
        'muslim': 'Sahih Muslim',
        'tirmidhi': 'Jami at-Tirmidhi',
        'abudawud': 'Sunan Abu Dawud',
        'nasai': "Sunan an-Nasa'i",
        'ibnmajah': 'Sunan Ibn Majah',
        'malik': 'Muwatta Malik',
        'hadeethenc': 'Hadiths selecionados com explicações',
        'nawawi': 'Os Quarenta Hadiths de Nawawi',
        'qudsi': 'Hadith Qudsi',
        'riyazus_salihin': 'Riyad as-Salihin',
        'dehlawi': 'Dehlawi',
    },
}


def _get_collection_name(col_id, lang, metadata=None):
    """Koleksiyon adını dile göre döner. Öncelik: metadata > dil map > COLLECTION_DISPLAY > title-case ID"""
    # 1. Metadata'daki isim (JSON dosyasından)
    if isinstance(metadata, dict) and metadata.get('name'):
        return metadata['name']
    # 2. Dile özel map
    lang_names = COLLECTION_NAMES_I18N.get(lang, {})
    if col_id in lang_names:
        return lang_names[col_id]
    # 3. Varsayılan (Türkçe) COLLECTION_DISPLAY
    display = COLLECTION_DISPLAY.get(col_id, {})
    return display.get('name', col_id.replace('_', ' ').title())

# ======================== HELPERS ========================

def _get_data_dir():
    """Hadith data klasörünün yolunu döner."""
    base = current_app.config.get('UPLOAD_FOLDER', 'uploads')
    if os.path.isabs(base):
        return os.path.join(base, 'hadith_data')
    return os.path.join(os.path.dirname(os.path.dirname(__file__)), base, 'hadith_data')


# File-level cache for loaded JSON data
_json_cache = {}
_CACHE_MAX_SIZE = 12  # Dosya başına ~10 MB bellek; bir dilin tüm koleksiyonları (en çok 11) sığar

# Dil başına koleksiyon özeti. Veri değişmediği için süresizdir ve büyük JSON'ları yeniden okutmaz
_collections_cache = {}


def _get_hadith_zip():
    """Local hadith_data klasörü yoksa Hugging Face hadith_data.zip okuyucusunu döner."""
    data_dir = _get_data_dir()
    if os.path.isdir(data_dir):
        return None
    try:
        from backend.services.hf_archive_store import get_archive
    except ImportError:
        from services.hf_archive_store import get_archive
    return get_archive('hadith_data.zip')


def _list_lang_collections(lang):
    """Belirli bir dildeki koleksiyon ID listesini (local veya HF zip) döner. Yoksa None."""
    data_dir = _get_data_dir()
    lang_path = os.path.join(data_dir, lang)
    if os.path.isdir(lang_path):
        return [f[:-5] for f in sorted(os.listdir(lang_path)) if f.endswith('.json')]
    zf = _get_hadith_zip()
    if zf and zf.dir_exists(f'hadith_data/{lang}'):
        return [f[:-5] for f, _ in zf.list_files(f'hadith_data/{lang}', '.json')]
    return None


def _load_json(lang, collection):
    """JSON dosyasını oku ve cache'le (local disk veya HF hadith_data.zip)."""
    cache_key = f"{lang}/{collection}"

    if cache_key in _json_cache:
        return _json_cache[cache_key]

    data_dir = _get_data_dir()
    filepath = os.path.join(data_dir, lang, f"{collection}.json")
    data = None

    if os.path.exists(filepath):
        try:
            with open(filepath, 'r', encoding='utf-8') as f:
                data = json.load(f)
        except Exception as e:
            logger.error(f"[HADITH] JSON load error: {filepath} - {e}")
            return None
    else:
        zf = _get_hadith_zip()
        if zf:
            data = zf.read_json(f"hadith_data/{lang}/{collection}.json")

    if data is None:
        return None

    # Evict oldest if cache is full
    if len(_json_cache) >= _CACHE_MAX_SIZE:
        oldest = next(iter(_json_cache))
        del _json_cache[oldest]

    _json_cache[cache_key] = data
    return data


def _extract_data(data):
    """JSON verisini normalize eder. Hem dict hem list formatını destekler.
    Returns: (metadata_dict, hadiths_list)
    """
    if data is None:
        return {}, []
    if isinstance(data, list):
        # Plain list format — no metadata wrapper
        return {}, data
    if isinstance(data, dict):
        metadata = data.get('metadata', {})
        if isinstance(metadata, list):
            metadata = {}
        hadiths = data.get('hadiths', [])
        if isinstance(hadiths, dict):
            hadiths = list(hadiths.values()) if hadiths else []
        return metadata, hadiths if isinstance(hadiths, list) else []
    return {}, []


def _format_reference(ref, lang='en'):
    """Referansı dile göre formatlar."""
    if not isinstance(ref, dict):
        return str(ref) if ref else ''
    book = ref.get('book', '')
    hadith = ref.get('hadith', '')
    if lang == 'tr':
        return f"Kitap {book}, Hadis {hadith}"
    elif lang == 'ar':
        return f"كتاب {book}، حديث {hadith}"
    elif lang == 'de':
        return f"Buch {book}, Hadith {hadith}"
    elif lang == 'fr':
        return f"Livre {book}, Hadith {hadith}"
    elif lang == 'es':
        return f"Libro {book}, Hadith {hadith}"
    elif lang == 'ru':
        return f"Книга {book}, Хадис {hadith}"
    elif lang == 'id':
        return f"Kitab {book}, Hadits {hadith}"
    elif lang == 'ur':
        return f"کتاب {book}، حدیث {hadith}"
    elif lang == 'fa':
        return f"کتاب {book}، حدیث {hadith}"
    else:
        return f"Book {book}, Hadith {hadith}"


def _normalize_hadith(hadith, collection_name, lang='en'):
    """Farklı formatlardaki hadisleri standart formata dönüştür."""
    if 'hadeeth' in hadith:
        # HadeethEnc format
        return {
            'id': str(hadith.get('id', '')),
            'number': str(hadith.get('id', '')),
            'text': hadith.get('hadeeth', ''),
            'title': hadith.get('title', ''),
            'attribution': hadith.get('attribution', ''),
            'explanation': hadith.get('explanation', ''),
            'hints': hadith.get('hints', []),
            'categories': hadith.get('categories', []),
            'reference': hadith.get('attribution', ''),
            'source': 'hadeethenc',
        }
    else:
        # Standard format (bukhari, muslim, etc.) or Riyazus Salihin
        ref = hadith.get('reference', {})
        ref_str = _format_reference(ref, lang)
        
        # Determine text and id based on available keys
        text = hadith.get('text')
        if not text:
            # Try language-specific keys (common in some Turkish datasets)
            if lang == 'tr':
                text = hadith.get('turkish')
            elif lang == 'en':
                text = hadith.get('english')
        
        h_id = str(hadith.get('hadithnumber', hadith.get('id', hadith.get('hadith_id', ''))))

        # HTML tag cleaning (strips <p>, </p>, etc.)
        if text and isinstance(text, str):
            # Replace </p> with newline for better readability before stripping
            text = text.replace('</p>', '\n').replace('<br/>', '\n').replace('<br>', '\n')
            text = re.sub(r'<[^>]*>', '', text).strip()

        arabic_text = hadith.get('arabicnumber', hadith.get('arabic'))
        if arabic_text and isinstance(arabic_text, str):
            arabic_text = re.sub(r'<[^>]*>', '', arabic_text).strip()

        return {
            'id': h_id,
            'number': h_id,
            'text': text or '',
            'title': hadith.get('title', ''),
            'attribution': '',
            'explanation': hadith.get('explanation', ''),
            'hints': [],
            'categories': [],
            'reference': ref_str,
            'source': collection_name,
            'arabicNumber': arabic_text,
            'grades': hadith.get('grades', []),
        }


# ======================== ROUTES ========================

@hadith_bp.route('/languages', methods=['GET'])
@token_optional
def get_languages(user):
    """Kullanılabilir dilleri döner."""
    try:
        data_dir = _get_data_dir()
        languages = []

        if os.path.isdir(data_dir):
            for lang_code in sorted(os.listdir(data_dir)):
                lang_path = os.path.join(data_dir, lang_code)
                if not os.path.isdir(lang_path):
                    continue

                json_files = [f for f in os.listdir(lang_path) if f.endswith('.json')]
                if not json_files:
                    continue

                total_size = 0
                for jf in json_files:
                    try:
                        total_size += os.path.getsize(os.path.join(lang_path, jf))
                    except OSError:
                        pass
                estimated_hadiths = max(total_size // 200, len(json_files))

                languages.append({
                    'code': lang_code,
                    'name': LANGUAGE_NAMES.get(lang_code, lang_code),
                    'collectionsCount': len(json_files),
                    'totalHadiths': estimated_hadiths,
                })
        else:
            zf = _get_hadith_zip()
            if not zf:
                return jsonify({'error': 'Hadith verisi bulunamadı'}), 404
            for lang_code in zf.list_dirs('hadith_data'):
                files = zf.list_files(f'hadith_data/{lang_code}', '.json')
                if not files:
                    continue
                total_size = sum(sz for _, sz in files)
                estimated_hadiths = max(total_size // 200, len(files))
                languages.append({
                    'code': lang_code,
                    'name': LANGUAGE_NAMES.get(lang_code, lang_code),
                    'collectionsCount': len(files),
                    'totalHadiths': estimated_hadiths,
                })

        # Türkçe ve İngilizce'yi üste çıkar, sonra ada göre sırala
        priority = {'tr': 0, 'en': 1, 'ar': 2}
        languages.sort(key=lambda x: (priority.get(x['code'], 99), x['name']))

        return jsonify({
            'languages': languages,
            'total': len(languages),
        }), 200

    except Exception as e:
        logger.error(f"[HADITH] get_languages error: {e}")
        return jsonify({'error': 'Diller yüklenirken hata oluştu'}), 500


@hadith_bp.route('/collections/<lang>', methods=['GET'])
@token_optional
def get_collections(user, lang):
    """Bir dildeki hadis koleksiyonlarını döner."""
    try:
        if lang in _collections_cache:
            return jsonify(_collections_cache[lang]), 200

        col_ids = _list_lang_collections(lang)
        if col_ids is None:
            return jsonify({'error': f'{lang} dili bulunamadı'}), 404

        collections = []
        for col_id in col_ids:
            data = _load_json(lang, col_id)

            if not data:
                continue

            metadata, hadiths = _extract_data(data)
            display = COLLECTION_DISPLAY.get(col_id, {})

            # Bölümleri (sections) çıkar — dict olmalı
            sections = metadata.get('sections', {}) if isinstance(metadata, dict) else {}
            if not isinstance(sections, dict):
                sections = {}
            section_list = [{'id': str(k), 'name': str(v)} for k, v in sections.items() if v]

            # Koleksiyon adını dile göre belirle
            col_name = _get_collection_name(col_id, lang, metadata)

            total_h = len(hadiths)
            if isinstance(metadata, dict) and metadata.get('total_hadiths'):
                total_h = metadata['total_hadiths']

            collections.append({
                'id': col_id,
                'name': col_name,
                'icon': display.get('icon', '📚'),
                'totalHadiths': total_h,
                'language': metadata.get('language_name', LANGUAGE_NAMES.get(lang, lang)) if isinstance(metadata, dict) else LANGUAGE_NAMES.get(lang, lang),
                'sections': section_list,
                'sectionsCount': len(section_list),
                'sort': display.get('sort', 99),
            })

        collections.sort(key=lambda x: x['sort'])

        result = {
            'language': lang,
            'languageName': LANGUAGE_NAMES.get(lang, lang),
            'collections': collections,
            'total': len(collections),
        }
        if collections:
            _collections_cache[lang] = result
        return jsonify(result), 200

    except Exception as e:
        logger.error(f"[HADITH] get_collections error: {e}")
        return jsonify({'error': 'Koleksiyonlar yüklenirken hata oluştu'}), 500


@hadith_bp.route('/<lang>/<collection>', methods=['GET'])
@token_optional
def get_hadiths(user, lang, collection):
    """Hadisleri pagination ile döner."""
    try:
        page = request.args.get('page', 1, type=int)
        per_page = request.args.get('per_page', 20, type=int)
        section = request.args.get('section', None, type=str)

        # Güvenlik sınırları
        per_page = min(per_page, 50)
        page = max(page, 1)

        data = _load_json(lang, collection)
        if not data:
            return jsonify({'error': 'Koleksiyon bulunamadı'}), 404

        metadata, hadiths = _extract_data(data)

        # Bölüm filtresi
        if section is not None:
            filtered = []
            for h in hadiths:
                ref = h.get('reference', {})
                h_section = str(ref.get('book', '')) if isinstance(ref, dict) else ''
                if h_section == str(section):
                    filtered.append(h)
            hadiths = filtered

        total = len(hadiths)
        start = (page - 1) * per_page
        end = start + per_page
        page_hadiths = hadiths[start:end]

        # Normalize
        normalized = [_normalize_hadith(h, collection, lang) for h in page_hadiths]

        return jsonify({
            'hadiths': normalized,
            'pagination': {
                'page': page,
                'perPage': per_page,
                'total': total,
                'totalPages': (total + per_page - 1) // per_page,
                'hasNext': end < total,
                'hasPrevious': page > 1,
            },
            'metadata': {
                'collection': collection,
                'collectionName': _get_collection_name(collection, lang, metadata),
                'language': lang,
                'languageName': LANGUAGE_NAMES.get(lang, lang),
                'sections': metadata.get('sections', {}) if isinstance(metadata, dict) else {},
            },
        }), 200

    except Exception as e:
        logger.error(f"[HADITH] get_hadiths error: {e}")
        return jsonify({'error': 'Hadisler yüklenirken hata oluştu'}), 500


@hadith_bp.route('/<lang>/<collection>/<int:hadith_id>', methods=['GET'])
@token_optional
def get_hadith_detail(user, lang, collection, hadith_id):
    """Tek bir hadisi döner."""
    try:
        data = _load_json(lang, collection)
        if not data:
            return jsonify({'error': 'Koleksiyon bulunamadı'}), 404

        _, hadiths = _extract_data(data)

        # ID ile ara
        found = None
        for h in hadiths:
            # Check all possible ID keys
            h_id = str(h.get('hadithnumber', h.get('id', h.get('hadith_id', ''))))
            if h_id == str(hadith_id):
                found = h
                break

        if not found:
            return jsonify({'error': 'Hadis bulunamadı'}), 404

        normalized = _normalize_hadith(found, collection, lang)

        return jsonify({
            'hadith': normalized,
            'collection': collection,
            'collectionName': COLLECTION_DISPLAY.get(collection, {}).get('name', collection.title()),
            'language': lang,
        }), 200

    except Exception as e:
        logger.error(f"[HADITH] get_hadith_detail error: {e}")
        return jsonify({'error': 'Hadis yüklenirken hata oluştu'}), 500


@hadith_bp.route('/random', methods=['GET'])
@token_optional
def get_random_hadiths(user):
    """Rastgele hadis döner. Koleksiyon, bölüm (kitap) ve adet filtresi destekler.
    Query params:
      - lang (varsayılan: tr)
      - collection (opsiyonel, örn: bukhari — verilmezse tüm koleksiyonlar)
      - section (opsiyonel, kitap/bölüm numarası)
      - count (kaç adet, varsayılan: 1, max: 10)
    """
    import random
    try:
        lang       = request.args.get('lang', 'tr')
        collection = request.args.get('collection', None)
        section    = request.args.get('section', None, type=str)
        count      = min(request.args.get('count', 1, type=int), 10)
        count      = max(count, 1)

        available_cols = _list_lang_collections(lang)
        if available_cols is None:
            return jsonify({'error': f'{lang} dili bulunamadı'}), 404

        if collection:
            collections_to_use = [collection]
        else:
            collections_to_use = available_cols

        groups = []
        for col in collections_to_use:
            data = _load_json(lang, col)
            if not data:
                continue
            metadata, hadiths = _extract_data(data)
            if section is not None:
                hadiths = [
                    h for h in hadiths
                    if str((h.get('reference', {}) or {}).get('book', '')) == str(section)
                ]
            if hadiths:
                groups.append((col, metadata, hadiths))

        total = sum(len(hadiths) for _, _, hadiths in groups)
        if not total:
            return jsonify({'error': 'Kriterlere uygun hadis bulunamadı'}), 404

        # On binlerce hadisi tek listede toplamadan, hepsinden eşit olasılıkla seç
        result = []
        for index in random.sample(range(total), min(count, total)):
            for col, metadata, hadiths in groups:
                if index < len(hadiths):
                    break
                index -= len(hadiths)
            h = hadiths[index]
            normalized = _normalize_hadith(h, col, lang)
            normalized['collectionId']   = col
            normalized['collectionName'] = _get_collection_name(col, lang, metadata)
            result.append(normalized)

        return jsonify({
            'hadiths': result,
            'count':   len(result),
            'lang':    lang,
            'collection': collection or 'all',
        }), 200

    except Exception as e:
        logger.error(f"[HADITH] get_random_hadiths error: {e}")
        return jsonify({'error': 'Rastgele hadis alınamadı'}), 500


@hadith_bp.route('/<lang>/<collection>/random', methods=['GET'])
@token_optional
def get_random_from_collection(user, lang, collection):
    """Belirli bir koleksiyondan rastgele hadis döner.
    Query params:
      - section (opsiyonel, kitap/bölüm numarası)
      - count (kaç adet, varsayılan: 1, max: 10)
    """
    import random
    try:
        section = request.args.get('section', None, type=str)
        count   = min(request.args.get('count', 1, type=int), 10)
        count   = max(count, 1)

        data = _load_json(lang, collection)
        if not data:
            return jsonify({'error': 'Koleksiyon bulunamadı'}), 404

        metadata, hadiths = _extract_data(data)

        if section is not None:
            hadiths = [
                h for h in hadiths
                if str((h.get('reference', {}) or {}).get('book', '')) == str(section)
            ]

        if not hadiths:
            return jsonify({'error': 'Kriterlere uygun hadis bulunamadı'}), 404

        selected   = random.sample(hadiths, min(count, len(hadiths)))
        normalized = [_normalize_hadith(h, collection, lang) for h in selected]

        return jsonify({
            'hadiths':        normalized,
            'count':          len(normalized),
            'lang':           lang,
            'collection':     collection,
            'collectionName': _get_collection_name(collection, lang, metadata),
        }), 200

    except Exception as e:
        logger.error(f"[HADITH] get_random_from_collection error: {e}")
        return jsonify({'error': 'Rastgele hadis alınamadı'}), 500


@hadith_bp.route('/search', methods=['GET'])
@token_optional
def search_hadiths(user):
    """Hadislerde metin araması yapar."""
    try:
        query = request.args.get('q', '').strip().lower()
        lang = request.args.get('lang', 'tr')
        collection = request.args.get('collection', None)
        page = request.args.get('page', 1, type=int)
        per_page = request.args.get('per_page', 20, type=int)

        if not query or len(query) < 2:
            return jsonify({'error': 'Arama sorgusu en az 2 karakter olmalı'}), 400

        per_page = min(per_page, 50)
        page = max(page, 1)

        available_cols = _list_lang_collections(lang)
        if available_cols is None:
            return jsonify({'error': f'{lang} dili bulunamadı'}), 404

        # Hangi koleksiyonlarda aranacak
        if collection:
            collections_to_search = [collection]
        else:
            collections_to_search = available_cols

        results = []
        for col in collections_to_search:
            data = _load_json(lang, col)
            if not data:
                continue

            metadata, hadiths = _extract_data(data)
            # Koleksiyon adını dile göre belirle
            col_display_name = _get_collection_name(col, lang, metadata)

            for h in hadiths:
                # Metin alanlarında ara
                text = (h.get('text', '') or h.get('hadeeth', '')).lower()
                title = (h.get('title', '')).lower()

                if query in text or query in title:
                    normalized = _normalize_hadith(h, col, lang)
                    normalized['collectionId'] = col
                    normalized['collectionName'] = col_display_name
                    results.append(normalized)

                # Sonuç sınırla (performans)
                if len(results) >= 200:
                    break

            if len(results) >= 200:
                break

        total = len(results)
        start = (page - 1) * per_page
        end = start + per_page
        page_results = results[start:end]

        return jsonify({
            'results': page_results,
            'query': query,
            'pagination': {
                'page': page,
                'perPage': per_page,
                'total': total,
                'totalPages': (total + per_page - 1) // per_page,
                'hasNext': end < total,
                'hasPrevious': page > 1,
            },
        }), 200

    except Exception as e:
        logger.error(f"[HADITH] search error: {e}")
        return jsonify({'error': 'Arama sırasında hata oluştu'}), 500
