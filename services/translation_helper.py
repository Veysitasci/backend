import os
import json
import logging
import urllib.parse
import requests
import threading
import concurrent.futures

logger = logging.getLogger(__name__)

CACHE_FILE_PATH = os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'translation_cache.json')
cache_lock = threading.Lock()

COMMON_TRANSLATIONS = {
    "Unknown": "Bilinmeyen",
    "The Met": "The Met Müzesi",
    "Rijksmuseum": "Rijksmuseum",
    "Harvard Art Museums": "Harvard Sanat Müzeleri",
    "Art Institute of Chicago": "Chicago Sanat Enstitüsü",
    "Cleveland Museum of Art": "Cleveland Sanat Müzesi",
    "Islamic Art": "İslam Sanatı",
    "Islamic": "İslami",
    "Ottoman": "Osmanlı",
    "Turkey": "Türkiye",
    "Iran": "İran",
    "Syria": "Suriye",
    "Egypt": "Mısır",
    "Iraq": "Irak",
    "Spain": "İspanya",
    "India": "Hindistan",
    "stone": "taş",
    "wood": "ahşap",
    "bronze": "bronz",
    "silver": "gümüş",
    "gold": "altın",
    "paper": "kağıt",
    "ink": "mürekkep",
    "glass": "cam",
    "clay": "kil",
    "ceramic": "seramik",
    "silk": "ipek",
    "wool": "yün",
    "cotton": "pamuk",
    "linen": "keten",
    "paint": "boya",
    "watercolor": "suluboya",
    "opaque watercolor": "opak suluboya",
    "brass": "pirinç",
    "copper": "bakır",
    "iron": "demir",
    "steel": "çelik",
    "leather": "deri",
    "parchment": "parşömen",
    "gilded": "yaldızlı",
    "gilt": "yaldızlı",
    "carved": "oyma",
    "painted": "boyalı",
    "woven": "dokuma",
    "embroidered": "nakışlı",
    "calligraphy": "hat sanatı",
    "manuscript": "el yazması",
    "miniature": "minyatür",
    "ceramics": "seramikler",
    "textiles": "tekstiller",
    "woodwork": "ahşap işçiliği",
    "architecture": "mimari"
}

def load_translation_cache():
    if not os.path.exists(CACHE_FILE_PATH):
        return {"strings": {}, "artworks": {}}
    try:
        with open(CACHE_FILE_PATH, 'r', encoding='utf-8') as f:
            data = json.load(f)
            if "strings" not in data:
                data["strings"] = {}
            if "artworks" not in data:
                data["artworks"] = {}
            return data
    except Exception as e:
        logger.error(f"Error loading translation cache: {e}")
        return {"strings": {}, "artworks": {}}

def save_translation_cache(cache_data):
    try:
        os.makedirs(os.path.dirname(CACHE_FILE_PATH), exist_ok=True)
        with open(CACHE_FILE_PATH, 'w', encoding='utf-8') as f:
            json.dump(cache_data, f, ensure_ascii=False, indent=2)
    except Exception as e:
        logger.error(f"Error saving translation cache: {e}")

def translate_string(text, cache):
    if not text or not isinstance(text, str):
        return text
    
    text_stripped = text.strip()
    if not text_stripped or text_stripped.isdigit():
        return text
        
    strings_cache = cache.get("strings", {})
    if text_stripped in strings_cache:
        return strings_cache[text_stripped]
        
    # Check common translations case-insensitively
    text_lower = text_stripped.lower()
    for en_key, tr_val in COMMON_TRANSLATIONS.items():
        if text_lower == en_key.lower():
            strings_cache[text_stripped] = tr_val
            return tr_val
            
    # Try free Google Translate API
    try:
        url = f"https://translate.googleapis.com/translate_a/single?client=gtx&sl=en&tl=tr&dt=t&q={urllib.parse.quote(text_stripped)}"
        resp = requests.get(url, timeout=5)
        if resp.status_code == 200:
            res_data = resp.json()
            parts = res_data[0]
            translated_text = "".join(part[0] for part in parts if part[0])
            if translated_text:
                val = translated_text.strip()
                strings_cache[text_stripped] = val
                return val
    except Exception as e:
        logger.error(f"Error in free Google Translate for string '{text_stripped}': {e}")
        
    return text

def translate_item(item):
    if not item:
        return item
    res = translate_items_batch([item])
    return res[0] if res else item

def _fetch_translation(text):
    try:
        url = f"https://translate.googleapis.com/translate_a/single?client=gtx&sl=en&tl=tr&dt=t&q={urllib.parse.quote(text)}"
        resp = requests.get(url, timeout=5)
        if resp.status_code == 200:
            res_data = resp.json()
            parts = res_data[0]
            translated_text = "".join(part[0] for part in parts if part[0])
            if translated_text:
                return text, translated_text.strip()
    except Exception as e:
        logger.error(f"Error in free Google Translate for string '{text}': {e}")
    return text, None

def translate_items_batch(items):
    if not items:
        return items
        
    with cache_lock:
        cache = load_translation_cache()
        dirty = False
        
        fields_to_translate = ['title', 'artist', 'culture', 'medium', 'period', 'source']
        
        # 1. Gather all unique strings that need translation
        unique_strings = set()
        for item in items:
            for field in fields_to_translate:
                val = item.get(field)
                if val and isinstance(val, str) and val not in ('Bilinmiyor', 'Bilinmeyen'):
                    text_stripped = val.strip()
                    if text_stripped and not text_stripped.isdigit():
                        # Check cache and common translations first
                        text_lower = text_stripped.lower()
                        is_common = any(text_lower == k.lower() for k in COMMON_TRANSLATIONS)
                        if text_stripped not in cache.get("strings", {}) and not is_common:
                            unique_strings.add(text_stripped)
                            
        # 2. Translate missing strings in parallel
        if unique_strings:
            max_workers = min(15, len(unique_strings))
            with concurrent.futures.ThreadPoolExecutor(max_workers=max_workers) as executor:
                strings_list = list(unique_strings)
                results = executor.map(_fetch_translation, strings_list)
                for text, translated in results:
                    if translated:
                        cache.setdefault("strings", {})[text] = translated
                        dirty = True
                        
        # 3. Apply translations from cache
        for item in items:
            for field in fields_to_translate:
                val = item.get(field)
                if val and isinstance(val, str) and val not in ('Bilinmiyor', 'Bilinmeyen'):
                    translated = translate_string(val, cache)
                    if translated != val:
                        if field == 'title':
                            if not item.get('titleEn'):
                                item['titleEn'] = val
                        item[field] = translated
                        dirty = True
                        
        if dirty:
            save_translation_cache(cache)
            
    return items

def get_cached_artwork_enrichment(item_id):
    with cache_lock:
        cache = load_translation_cache()
        return cache.get("artworks", {}).get(item_id)

def cache_artwork_enrichment(item_id, enrichment_data):
    if not enrichment_data:
        return
    with cache_lock:
        cache = load_translation_cache()
        cache.setdefault("artworks", {})[item_id] = enrichment_data
        save_translation_cache(cache)
