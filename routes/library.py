# -*- coding: utf-8 -*-
"""
Library routes - İslami kitap kütüphanesi
Admin panelden EPUB/PDF yükleme, katalog API'leri, indirme
"""

from flask import Blueprint, request, send_from_directory, jsonify, current_app
from functools import wraps
from backend.utils.decorators import token_required
import os
import json
import time
import uuid
import hashlib
import zipfile
import re
import xml.etree.ElementTree as ET
from io import BytesIO
import pypdfium2 as pdfium
from backend.services.notification_service import send_push_notification
from services.google_books_api import GoogleBooksAPI
try:
    from docx2pdf import convert
except ImportError:
    convert = None

library_bp = Blueprint('library', __name__)


# ─── CONFIG ─────────────────────────────────────────────────────
LIBRARY_FOLDER = os.path.join(
    os.path.dirname(os.path.dirname(os.path.abspath(__file__))),
    'uploads', 'library'
)
print(f"DEBUG: LIBRARY_FOLDER configured as: {LIBRARY_FOLDER}")

CATALOG_FILE = os.path.join(LIBRARY_FOLDER, 'catalog.json')
ALLOWED_EXTENSIONS = {'epub', 'pdf', 'docx'}
ALLOWED_COVER_EXTENSIONS = {'jpg', 'jpeg', 'png', 'webp'}
MAX_FILE_SIZE = 100 * 1024 * 1024  # 100 MB

CATEGORIES = {
    'tefsir': 'Tefsir',
    'siyer': 'Siyer',
    'fikih': 'Fıkıh',
    'akaid': 'Akaid',
    'tasavvuf': 'Tasavvuf',
    'ahlak': 'Ahlak',
    'hadis': 'Hadis',
    'tarih': 'Tarih',
    'dua': 'Dua & Zikir',
    'dil_edebiyat': 'Dil & Edebiyat',
    'genel': 'Genel',
}

# Anahtar kelimelerden kategoriye otomatik eşleştirme
CATEGORY_KEYWORDS = {
    'tefsir': ['tefsir', 'tefsîr', 'kuran', 'kur\'an', 'quran', 'meal', 'meâl',
               'ayet', 'âyet', 'sure', 'sûre', 'mushaf', 'nüzul', 'nüzûl', 'tercüme'],
    'siyer': ['siyer', 'sîyer', 'peygamber', 'hz. muhammed', 'rasulullah', 'rasûlullah',
              'sahabe', 'sahâbe', 'ashab', 'sünnet', 'nebevi', 'nebevî', 'mekke', 'medine'],
    'fikih': ['fıkıh', 'fikih', 'fikh', 'fetvâ', 'fetva', 'hanefi', 'şafii', 'maliki',
              'hanbeli', 'ibadet', 'helal', 'haram', 'namaz', 'oruç', 'zekat', 'hac'],
    'akaid': ['akaid', 'akâid', 'kelam', 'kelâm', 'iman', 'îman', 'itikad', 'i\'takad',
              'tevhid', 'tevhîd', 'amentü', 'ehl-i sünnet'],
    'tasavvuf': ['tasavvuf', 'sufi', 'sûfi', 'tarikat', 'tarîkat', 'mevlana', 'mevlânâ',
                 'maneviyat', 'irfan', 'irfân', 'zühd', 'zikir', 'murakabe', 'rabıta'],
    'ahlak': ['ahlak', 'ahlâk', 'adab', 'âdâb', 'edep', 'fazilet', 'fazîlet',
              'güzel ahlak', 'karakter', 'terbiye'],
    'hadis': ['hadis', 'hadîs', 'sünnet', 'rivayet', 'rivâyet', 'buhari', 'buhârî',
              'müslim', 'tirmizi', 'tirmizî', 'ebu davud', 'nesai', 'nesâî',
              'ibn mace', 'kütüb-i sitte'],
    'tarih': ['tarih', 'târih', 'osmanlı', 'islam tarihi', 'İslam tarihi',
              'hilafet', 'hilâfet', 'fetih', 'savaş', 'medeniyet', 'uygarlık'],
    'dua': ['dua', 'duâ', 'zikir', 'evrad', 'evrâd', 'salavat', 'salavât', 'cevşen',
            'cevsen', 'hizb', 'münacat', 'münâcât', 'tesbih', 'vird'],
    'dil_edebiyat': ['edebiyat', 'şiir', 'roman', 'hikaye', 'dil', 'gramer', 'sarf',
                     'nahiv', 'belagat', 'belâgat', 'lugat', 'sözlük', 'sozluk', 'türkçe', 'turkce'],
}


def detect_category(subject_text, title_text="", description_text=""):
    """Konu/anahtar kelime metninden en uygun kategoriyi tahmin et"""
    if not subject_text and not title_text:
        return 'genel'
    
    combined = f"{subject_text} {title_text} {description_text}".lower()
    
    best_category = 'genel'
    best_score = 0
    
    for cat, keywords in CATEGORY_KEYWORDS.items():
        score = sum(1 for kw in keywords if kw.lower() in combined)
        if score > best_score:
            best_score = score
            best_category = cat
    
    return best_category if best_score > 0 else 'genel'


def ensure_library_folder():
    """Kütüphane klasörünü oluştur"""
    try:
        print(f"DEBUG: Creating library folder at {LIBRARY_FOLDER}")
        os.makedirs(LIBRARY_FOLDER, exist_ok=True)
        if not os.path.exists(CATALOG_FILE):
            print(f"DEBUG: Creating catalog file at {CATALOG_FILE}")
            with open(CATALOG_FILE, 'w', encoding='utf-8') as f:
                json.dump([], f, ensure_ascii=False)
    except Exception as e:
        print(f"ERROR: Failed to create library folder: {e}")


def load_catalog():
    """Katalog dosyasını yükle"""
    ensure_library_folder()
    try:
        if not os.path.exists(CATALOG_FILE):
            return []
        with open(CATALOG_FILE, 'r', encoding='utf-8') as f:
            return json.load(f)
    except (json.JSONDecodeError, FileNotFoundError) as e:
        print(f"ERROR: Failed to load catalog: {e}")
        return []


def save_catalog(catalog):
    """Katalog dosyasını kaydet"""
    ensure_library_folder()
    try:
        with open(CATALOG_FILE, 'w', encoding='utf-8') as f:
            json.dump(catalog, f, ensure_ascii=False, indent=2)
    except Exception as e:
        print(f"ERROR: Failed to save catalog: {e}")


def allowed_file(filename, allowed_set=None):
    if allowed_set is None:
        allowed_set = ALLOWED_EXTENSIONS
    return '.' in filename and \
           filename.rsplit('.', 1)[1].lower() in allowed_set


def allowed_cover_file(filename):
    return allowed_file(filename, ALLOWED_COVER_EXTENSIONS)


# Helper: HTML etiketlerini temizle
def clean_html(raw_html):
    if not raw_html: return ""
    # HTML etiketlerini (çok satırlı dahil) ve &nbsp; gibi karakterleri temizle
    # Kullanıcı isteği üzerine <p> ve </p> etiketlerine özel dikkat
    raw_html = raw_html.replace('<p>', '').replace('</p>', '\n').replace('<br>', '\n').replace('<br/>', '\n')
    
    cleanr = re.compile(r'<[^>]*?>|&([a-z0-9]+|#[0-9]{1,6}|#x[0-9a-f]{1,6});', re.S)
    cleantext = re.sub(cleanr, '', raw_html)
    # Birden fazla boşluğu ve yeni satırı düzenle
    cleantext = re.sub(r'\n+', '\n', cleantext)
    cleantext = re.sub(r'\s+', ' ', cleantext)
    return cleantext.strip()

def normalize_string_tr(s):
    if not s:
        return ""
    s = s.replace('I', 'ı').replace('İ', 'i').replace('Ş', 'ş').replace('Ğ', 'ğ').replace('Ü', 'ü').replace('Ö', 'ö').replace('Ç', 'ç')
    s = s.lower()
    replacements = {
        'ı': 'i', 'ğ': 'g', 'ü': 'u', 'ş': 's', 'ö': 'o', 'ç': 'c',
        'â': 'a', 'î': 'i', 'û': 'u'
    }
    for k, v in replacements.items():
        s = s.replace(k, v)
    import re
    s = re.sub(r'[^a-z0-9]', '', s)
    return s

def is_valid_metadata_value(key, val):
    if not val:
        return False
    val_lower = val.lower().strip()
    
    # Common placeholders
    placeholders = {
        'untitled', 'unknown', 'none', 'pdf document', 'epub document', 
        'microsoft word', 'microsoft® word', 'microsoft office word',
        'libreoffice', 'writer', 'adobe', 'acrobat', 'scan', 'camscanner',
        'combine files', 'pages', 'cilt', 'document', 'boş', 'bilinmiyor'
    }
    if val_lower in placeholders:
        return False
        
    # Check for question marks (garbage encoding)
    if '??' in val_lower or val_lower.count('?') > 2:
        return False
        
    # Check for non-alphanumeric dominance
    letters = sum(1 for c in val if c.isalnum() or c.isspace())
    if len(val) > 0 and (letters / len(val)) < 0.4:
        return False

    if key == 'author':
        # Garbage author values
        garbage_author_keywords = [
            'design', 'construction', 'creator', 'producer', 'scanner', 
            'application', 'software', 'unknown', 'admin', 'user', 'owner',
            'pc', 'windows', 'combines', 'convert', 'converter'
        ]
        if any(kw in val_lower for kw in garbage_author_keywords):
            return False
            
    return True

def clean_title_text(text):
    if not text:
        return ""
    import re
    from urllib.parse import unquote
    # URL decode
    text = unquote(text)
    
    # Decode raw hex-encoded Turkish and punctuation characters (e.g. e28099 -> ’, c4b1 -> ı)
    hex_mappings = {
        'e28099': '’',
        'e2809c': '“',
        'e2809d': '”',
        'c3a7': 'ç',
        'c3b6': 'ö',
        'c59f': 'ş',
        'c4b1': 'ı',
        'c49f': 'ğ',
        'c3bc': 'ü',
        'c387': 'Ç',
        'c396': 'Ö',
        'c59e': 'Ş',
        'c4b0': 'İ',
        'c49e': 'Ğ',
        'c39c': 'Ü'
    }
    for hex_seq, char in hex_mappings.items():
        text = re.sub(hex_seq, char, text, flags=re.IGNORECASE)

    # Köşeli parantezleri ve içindekileri sil
    text = re.sub(r'\[[^\]]*\]', '', text)
    text = re.sub(r'[\(\[\{][^\)\]\}]*[\)\]\}]', '', text)
    # Tire ve alt çizgileri boşlukla değiştirerek dosya adlarını okunabilir yap
    text = re.sub(r'[-_]', ' ', text)
    # Kopya, pdf vb. artıkları temizle
    text = re.sub(r'\b(kopya|kopyasi|kopyası|pdf|epub)\b', '', text, flags=re.IGNORECASE)
    text = re.sub(r'[\'\"’“”„`‘’]', '', text)
    text = re.sub(r'\s+', ' ', text)
    return text.strip()

def title_case_tr(text):
    if not text:
        return ""
    words = []
    for word in text.split():
        if not word:
            continue
        first = word[0]
        rest = word[1:]
        if first == 'i': first = 'İ'
        elif first == 'ı': first = 'I'
        elif first == 'ş': first = 'Ş'
        elif first == 'ğ': first = 'Ğ'
        elif first == 'ü': first = 'Ü'
        elif first == 'ö': first = 'Ö'
        elif first == 'ç': first = 'Ç'
        else: first = first.upper()
        words.append(first + rest.lower())
    return " ".join(words)

def parse_filename_to_title_and_author(filename):
    name = filename.rsplit('.', 1)[0]
    # Sadece etrafında boşluk olan net ayrıcıları kullan
    separators = [' - ', ' – ', ' | ']
    part1, part2 = None, None
    for sep in separators:
        if sep in name:
            parts = name.split(sep, 1)
            part1 = clean_title_text(parts[0])
            part2 = clean_title_text(parts[1])
            break
            
    if part1 and part2:
        part1_words = len(part1.split())
        part2_words = len(part2.split())
        
        if part1_words <= 3 and part2_words > part1_words:
            author = part1
            title = part2
        elif part2_words <= 3 and part1_words > part2_words:
            author = part2
            title = part1
        else:
            title = part1
            author = part2
    else:
        # Net bir ayırıcı yoksa, tüm temizlenmiş ismi kitap adı olarak kabul et
        title = clean_title_text(name)
        author = ""
        
    return title_case_tr(title), title_case_tr(author)

def find_exact_matching_phrase(text_content, candidate_phrase):
    if not text_content or not candidate_phrase:
        return None
        
    normalized_candidate = normalize_string_tr(candidate_phrase)
    if len(normalized_candidate) < 3:
        return None
        
    lines = [line.strip() for line in text_content.split('\n') if line.strip()]
    for line in lines:
        if len(line) < 3 or len(line) > 100:
            continue
        normalized_line = normalize_string_tr(line)
        if normalized_candidate == normalized_line or normalized_candidate in normalized_line or normalized_line in normalized_candidate:
            return line
            
    words = text_content.split()
    cand_len = len(candidate_phrase.split())
    for i in range(len(words) - cand_len + 1):
        window_words = words[i:i+cand_len]
        window_phrase = " ".join(window_words)
        if normalize_string_tr(window_phrase) == normalized_candidate:
            return window_phrase
            
    return None


def find_elem_ignore_ns(root, tag_name):
    """Bulunan ilk elementi namespace-bağımsız olarak eşleştirir"""
    for elem in root.iter():
        local_tag = elem.tag.split('}', 1)[1] if '}' in elem.tag else elem.tag
        if local_tag.lower() == tag_name.lower():
            return elem
    return None


def find_all_elems_ignore_ns(root, tag_name):
    """Eşleşen tüm elementleri namespace-bağımsız olarak döndürür"""
    matches = []
    for elem in root.iter():
        local_tag = elem.tag.split('}', 1)[1] if '}' in elem.tag else elem.tag
        if local_tag.lower() == tag_name.lower():
            matches.append(elem)
    return matches


def extract_title_from_epub_first_page(z, opf_root, opf_dir):
    try:
        # Find the first item in the spine
        spine_el = find_elem_ignore_ns(opf_root, 'spine')
        if spine_el is not None:
            itemrefs = find_all_elems_ignore_ns(spine_el, 'itemref')
            if itemrefs:
                first_idref = itemrefs[0].get('idref')
                # Find this item in the manifest
                items = find_all_elems_ignore_ns(opf_root, 'item')
                for item in items:
                    if item.get('id') == first_idref:
                        href = item.get('href')
                        import urllib.parse
                        decoded_href = urllib.parse.unquote(href)
                        full_path = os.path.normpath(os.path.join(opf_dir, decoded_href)).replace('\\', '/')
                        if full_path in z.namelist():
                            html_content = z.read(full_path).decode('utf-8', errors='ignore')
                            # Find <title> or <h1> or <h2>
                            import re
                            title_match = re.search(r'<title[^>]*>(.*?)</title>', html_content, re.I | re.S)
                            if title_match:
                                title = clean_html(title_match.group(1))
                                if title and len(title) > 2 and not any(x in title.lower() for x in ['cover', 'kapak', 'title']):
                                    return title
                            h1_match = re.search(r'<h1[^>]*>(.*?)</h1>', html_content, re.I | re.S)
                            if h1_match:
                                title = clean_html(h1_match.group(1))
                                if title and len(title) > 2:
                                    return title
    except Exception as e:
        print(f"DEBUG: Error extracting title from EPUB first page: {e}")
    return None


def extract_epub_metadata(file_path, original_filename=None):
    """EPUB (.zip) içinden OPF dosyasını bul, meta verileri ve kapağı çek"""
    meta = {"title": "", "author": "", "description": "", "language": "", "pages": 0, "coverUrl": ""}
    
    if original_filename:
        fn_title, fn_author = parse_filename_to_title_and_author(original_filename)
        meta["title"] = fn_title
        meta["author"] = fn_author
        
    try:
        with zipfile.ZipFile(file_path, 'r') as z:
            # 1. container.xml'den .opf yolunu bul
            container_xml = z.read('META-INF/container.xml')
            root = ET.fromstring(container_xml)
            rootfile_el = find_elem_ignore_ns(root, 'rootfile')
            if rootfile_el is None:
                return meta
            opf_path = rootfile_el.get('full-path')
            opf_dir = os.path.dirname(opf_path)

            # 2. .opf dosyasını oku
            opf_content = z.read(opf_path)
            opf_root = ET.fromstring(opf_content)
            
            # Metadata alanlarını namespace-bağımsız oku
            title_el = find_elem_ignore_ns(opf_root, 'title')
            extracted_title = clean_html(title_el.text) if title_el is not None and title_el.text else ""
            if is_valid_metadata_value('title', extracted_title):
                meta["title"] = extracted_title
            
            creator_el = find_elem_ignore_ns(opf_root, 'creator')
            extracted_author = clean_html(creator_el.text) if creator_el is not None and creator_el.text else ""
            if is_valid_metadata_value('author', extracted_author):
                meta["author"] = extracted_author
            
            desc_el = find_elem_ignore_ns(opf_root, 'description')
            extracted_desc = clean_html(desc_el.text) if desc_el is not None and desc_el.text else ""
            if is_valid_metadata_value('description', extracted_desc):
                meta["description"] = extracted_desc
            
            lang_el = find_elem_ignore_ns(opf_root, 'language')
            meta["language"] = lang_el.text.strip() if lang_el is not None and lang_el.text else "tr"
            
            pub_el = find_elem_ignore_ns(opf_root, 'publisher')
            extracted_pub = clean_html(pub_el.text) if pub_el is not None and pub_el.text else ""
            if is_valid_metadata_value('publisher', extracted_pub):
                meta["publisher"] = extracted_pub
            
            # Subjects (Keywords)
            subjects = find_all_elems_ignore_ns(opf_root, 'subject')
            if subjects:
                meta["subject"] = ", ".join([clean_html(s.text) for s in subjects if s.text])
            else:
                meta["subject"] = ""

            # Eğer title yoksa veya anlamsızsa birinci sayfadan çıkartmaya çalış
            if not meta.get("title") or meta["title"].lower() in ('untitled', 'unknown', 'none', ''):
                first_page_title = extract_title_from_epub_first_page(z, opf_root, opf_dir)
                if first_page_title:
                    meta["title"] = first_page_title
                    print(f"DEBUG: EPUB title from first page HTML: {first_page_title}")
            
            # 2.5 Sayfa Sayısı Çıkarımı
            page_count = 0
            metas = find_all_elems_ignore_ns(opf_root, 'meta')
            for m in metas:
                name = m.get('name', '')
                if name in ('page-count', 'adobe-page-count'):
                    try:
                        page_count = int(m.get('content', '0'))
                        break
                    except:
                        pass
            
            # Eğer meta veride yoksa, basit bir tahmin yürüt (HTML dosyalarından)
            if page_count == 0:
                html_files = [f for f in z.namelist() if f.lower().endswith(('.html', '.xhtml'))]
                total_size = sum(z.getinfo(f).file_size for f in html_files)
                page_count = max(len(html_files), int(total_size / 2500))
            
            meta["pages"] = page_count
            
            # 3. Kapak görselini bul
            cover_href = None
            items = find_all_elems_ignore_ns(opf_root, 'item')
            
            # Yöntem A: IDPF EPUB 3 (properties="cover-image")
            for item in items:
                if item.get('properties') == 'cover-image':
                    mtype = item.get('media-type', '')
                    if 'image' in mtype:
                        cover_href = item.get('href')
                        break
            
            # Yöntem B: EPUB 2 (<meta name="cover" content="id"/>)
            if not cover_href:
                cover_id = None
                for m in metas:
                    if m.get('name') == 'cover':
                        cover_id = m.get('content')
                        break
                if cover_id:
                    for item in items:
                        if item.get('id') == cover_id:
                            mtype = item.get('media-type', '')
                            if 'image' in mtype:
                                cover_href = item.get('href')
                                break

            # Yöntem C: Yaygın ID'ler
            if not cover_href:
                for target_id in ['cover', 'cover-image', 'title-page', 'cover-img', 'image-cover']:
                    for item in items:
                        if item.get('id') == target_id:
                            mtype = item.get('media-type', '')
                            if 'image' in mtype:
                                cover_href = item.get('href')
                                break
                    if cover_href:
                        break

            # Yöntem D: Manifest içinde isme göre ara
            if not cover_href:
                priority_patterns = ['cover', 'kapak', 'front', 'jacket']
                for pattern in priority_patterns:
                    for item in items:
                        href = item.get('href', '').lower()
                        mtype = item.get('media-type', '').lower()
                        if 'image' in mtype and pattern in href:
                            if 'svg' in mtype and not cover_href:
                                cover_href = item.get('href')
                            elif 'svg' not in mtype:
                                cover_href = item.get('href')
                                break
                    if cover_href and 'svg' not in str(cover_href).lower():
                        break

            # Yöntem E: Fallback
            if not cover_href:
                for item in items:
                    mtype = item.get('media-type', '').lower()
                    href = item.get('href', '').lower()
                    if 'image' in mtype and not any(x in href for x in ['thumb', 'icon', 'pixel', 'spacer', 'transparent']):
                        cover_href = item.get('href')
                        if 'svg' not in mtype:
                            break
            
            # 4. Kapağı dışarı aktar
            full_cover_path = None
            if cover_href:
                # Path'i düzelt (relative to opf)
                import urllib.parse
                decoded_cover_href = urllib.parse.unquote(cover_href)
                full_cover_path = os.path.normpath(os.path.join(opf_dir, decoded_cover_href)).replace('\\', '/')
                
                # Eğer tam yol eşleşmediyse, zip dosya listesinde basit isim araması yap
                if full_cover_path not in z.namelist():
                    cover_basename = os.path.basename(decoded_cover_href).lower()
                    for name in z.namelist():
                        if name.lower().endswith(cover_basename):
                            full_cover_path = name
                            break
            else:
                # Yöntem F: Manifest'te hiç bulunamadıysa, zip içinde doğrudan tara
                image_extensions = ('.jpg', '.jpeg', '.png')
                priority_names = ['cover', 'kapak', 'front', 'jacket']
                
                # 1. Aşama: Öncelikli isimler
                for name in z.namelist():
                    if name.lower().endswith(image_extensions):
                        basename = os.path.basename(name).lower()
                        if any(pat in basename for pat in priority_names) and not any(x in basename for x in ['thumb', 'icon', 'pixel', 'spacer', 'transparent']):
                            full_cover_path = name
                            break
                
                # 2. Aşama: Herhangi bir resim
                if not full_cover_path:
                    for name in z.namelist():
                        if name.lower().endswith(image_extensions):
                            basename = os.path.basename(name).lower()
                            if not any(x in basename for x in ['thumb', 'icon', 'pixel', 'spacer', 'transparent']):
                                full_cover_path = name
                                break

            if full_cover_path and full_cover_path in z.namelist():
                cover_data = z.read(full_cover_path)
                ext = full_cover_path.rsplit('.', 1)[1].lower() if '.' in full_cover_path else 'jpg'
                temp_cover_name = f"temp_cover_{uuid.uuid4().hex[:8]}.{ext}"
                temp_cover_path = os.path.join(LIBRARY_FOLDER, temp_cover_name)
                
                with open(temp_cover_path, 'wb') as f:
                    f.write(cover_data)
                
                meta["coverUrl"] = f"/api/library/cover/{temp_cover_name}"
                meta["coverFilename"] = temp_cover_name
                print(f"DEBUG: EPUB cover extracted: {temp_cover_name}")
            else:
                print("DEBUG: Cover path not found in zip or no cover available")

            # Orijinal başlığı EPUB içindeki metinlerden tarayarak düzelt
            first_page_text = ""
            try:
                spine_el = find_elem_ignore_ns(opf_root, 'spine')
                if spine_el is not None:
                    itemrefs = find_all_elems_ignore_ns(spine_el, 'itemref')
                    if itemrefs:
                        first_idref = itemrefs[0].get('idref')
                        items = find_all_elems_ignore_ns(opf_root, 'item')
                        for item in items:
                            if item.get('id') == first_idref:
                                href = item.get('href')
                                import urllib.parse
                                decoded_href = urllib.parse.unquote(href)
                                full_path = os.path.normpath(os.path.join(opf_dir, decoded_href)).replace('\\', '/')
                                if full_path in z.namelist():
                                    html_content = z.read(full_path).decode('utf-8', errors='ignore')
                                    first_page_text = clean_html(html_content)
                                    break
            except Exception as ep:
                print(f"DEBUG: EPUB first page text extract failed: {ep}")

            if first_page_text:
                if meta.get("title"):
                    refined_title = find_exact_matching_phrase(first_page_text, meta.get("title"))
                    if refined_title:
                        meta["title"] = refined_title
                if meta.get("author"):
                    refined_author = find_exact_matching_phrase(first_page_text, meta.get("author"))
                    if refined_author:
                        meta["author"] = refined_author

    except Exception as e:
        print(f"DEBUG: EPUB metadata error: {e}")
    return meta


def extract_docx_metadata(file_path):
    """DOCX içinden core.xml dosyasını bul ve meta verileri çek"""
    meta = {"title": "", "author": "", "description": "", "language": "tr", "pages": 0, "publisher": "", "subject": ""}
    
    # ---------------------------------------------------------
    # KAPAK GÖRSELİ OLUŞTURMA (Server-Side Rendering via docx2pdf + pypdfium2)
    # ---------------------------------------------------------
    # Öncelik: Gerçek render (Word varsa)
    # Windows'ta Word yüklü ise docx2pdf çalışır.
    cover_generated = False
    if convert:
        try:
            # Geçici PDF dosyası
            ext = os.path.splitext(file_path)[1]
            temp_pdf_path = file_path.replace(ext, f'_temp_cover_{uuid.uuid4().hex}.pdf')
            
            # DOCX -> PDF
            # Not: python-docx2pdf Word'ün yüklü olmasını gerektirir.
            # Arka planda Word'ü açıp PDF olarak kaydeder.
            convert(file_path, temp_pdf_path)
            
            if os.path.exists(temp_pdf_path):
                # PDF -> Image (pypdfium2)
                pdf = pdfium.PdfDocument(temp_pdf_path)
                page = pdf[0]
                bitmap = page.render(scale=2)
                pil_image = bitmap.to_pil()
                
                # Kaydet — LIBRARY_FOLDER'a yaz
                cover_filename = f"cover_{uuid.uuid4().hex}.jpg"
                cover_path = os.path.join(LIBRARY_FOLDER, cover_filename)
                ensure_library_folder()
                pil_image.save(cover_path, format="JPEG", quality=80)
                
                meta["coverUrl"] = f"/api/library/cover/{cover_filename}"
                meta["coverFilename"] = cover_filename
                print(f"DEBUG: DOCX Server-Side Cover Generated (via Word): {cover_filename}")
                cover_generated = True
                
                # Temizlik
                pdf.close()
                try: os.remove(temp_pdf_path)
                except: pass
            
        except Exception as e:
            print(f"DEBUG: DOCX to PDF conversion failed (Word not installed?): {e}")

    try:
        with zipfile.ZipFile(file_path, 'r') as z:
            # Core Properties
            if 'docProps/core.xml' in z.namelist():
                core_xml = z.read('docProps/core.xml')
                root = ET.fromstring(core_xml)
                
                # Namespaces
                cp_ns = {
                    'cp': 'http://schemas.openxmlformats.org/package/2006/metadata/core-properties',
                    'dc': 'http://purl.org/dc/elements/1.1/',
                    'dcterms': 'http://purl.org/dc/terms/'
                }
                
                def get_text(xpath, ns):
                    node = root.find(xpath, ns)
                    return node.text if node is not None and node.text else ""
                
                meta["title"] = clean_html(get_text('.//dc:title', cp_ns))
                meta["author"] = clean_html(get_text('.//dc:creator', cp_ns))
                meta["description"] = clean_html(get_text('.//dc:description', cp_ns))
                meta["subject"] = clean_html(get_text('.//dc:subject', cp_ns))
                
                # Keywords
                keywords = clean_html(get_text('.//cp:keywords', cp_ns))
                if keywords:
                    if meta["subject"]: meta["subject"] += f", {keywords}"
                    else: meta["subject"] = keywords

                # Publisher (Some tools write it here)
                publisher = clean_html(get_text('.//dc:publisher', cp_ns))
                if publisher: meta["publisher"] = publisher
                
                # Language
                lang = get_text('.//dc:language', cp_ns)
                if lang: meta["language"] = lang

            # Standard App Properties (Pages, Publisher fallback)
            if 'docProps/app.xml' in z.namelist():
                app_xml = z.read('docProps/app.xml')
                root_app = ET.fromstring(app_xml)
                ns_app = {'ns': 'http://schemas.openxmlformats.org/officeDocument/2006/extended-properties'}
                
                pages_tag = root_app.find('.//ns:Pages', ns_app)
                if pages_tag is not None:
                    try:
                        meta["pages"] = int(pages_tag.text)
                    except:
                        pass
                
                # Bazen Company alanı Publisher olarak kullanılır
                company_tag = root_app.find('.//ns:Company', ns_app)
                if company_tag is not None and not meta["publisher"]:
                    meta["publisher"] = clean_html(company_tag.text)

            # Cover Image Fallback (Eğer Word render çalışmadıysa ve içerde resim varsa)
            if not cover_generated:
                media_files = [f for f in z.namelist() if f.lower().startswith('word/media/')]
                if media_files:
                    # Sıralama yap ki image1 önce gelsin
                    media_files.sort() 
                    cover_file = media_files[0]
                    # Sadece resim formatlarını al
                    if cover_file.lower().endswith(('.jpg', '.jpeg', '.png')):
                        cover_data = z.read(cover_file)
                        
                        # Temp dosyaya kaydet (cover extraction)
                        ext = os.path.splitext(cover_file)[1]
                        cover_filename = f"cover_{uuid.uuid4().hex}{ext}"
                        cover_path = os.path.join(LIBRARY_FOLDER, cover_filename)
                        
                        ensure_library_folder()
                        with open(cover_path, 'wb') as f:
                            f.write(cover_data)
                        
                        meta["coverUrl"] = f"/api/library/cover/{cover_filename}"
                        meta["coverFilename"] = cover_filename
                        print(f"DEBUG: DOCX cover extracted (fallback): {cover_filename}")

    except Exception as e:
        print(f"DEBUG: DOCX metadata error: {e}")
    return meta


def extract_pdf_metadata(file_path, original_filename=None):
    """PDF içinden metadata (XMP ve Info Dict) çıkar"""
    meta = {"title": "", "author": "", "description": "", "language": "tr", 
            "pages": 0, "publisher": "", "subject": ""}
            
    def decode_pdf_str(b_str):
        if not b_str:
            return ""
        try:
            if b_str.startswith(b'\xfe\xff'):
                return b_str[2:].decode('utf-16be', errors='ignore').replace('\x00', '').strip()
            if b_str.startswith(b'\xef\xbb\xbf'):
                return b_str[3:].decode('utf-8', errors='ignore').strip()
            return b_str.decode('utf-8').strip()
        except:
            try:
                return b_str.decode('latin-1', errors='ignore').strip()
            except:
                return ""
            
    if original_filename:
        fn_title, fn_author = parse_filename_to_title_and_author(original_filename)
        meta["title"] = fn_title
        meta["author"] = fn_author
    
    try:
        # ─── 1. pypdfium2 ile metadata ve kapak ───────────────────
        try:
            pdf_doc = pdfium.PdfDocument(file_path)
            
            # Sayfa sayısı (en güvenilir kaynak)
            meta["pages"] = len(pdf_doc)
            print(f"DEBUG: PDF page count: {meta['pages']}")
            
            # Standart PDF /Info sözlüğünden metadata
            try:
                metadata = pdf_doc.get_metadata_dict(skip_empty=True)
                print(f"DEBUG: PDF Info metadata: {metadata}")
                
                mapping = {
                    'Title': 'title',
                    'Author': 'author',
                    'Subject': 'description',
                    'Creator': '_creator',
                    'Keywords': 'subject'
                }
                for pdf_key, meta_key in mapping.items():
                    val = metadata.get(pdf_key, '').strip()
                    if val:
                        if is_valid_metadata_value(meta_key, val):
                            if meta_key == '_creator' and (not meta.get("author") or meta["author"] == "Bilinmiyor"):
                                meta["author"] = val
                            elif meta_key == 'description' and not meta.get("description"):
                                meta["description"] = val
                            elif not meta_key.startswith('_'):
                                if meta_key in ('title', 'author'):
                                    meta[meta_key] = val
                                elif not meta.get(meta_key):
                                    meta[meta_key] = val
            except Exception as e:
                print(f"DEBUG: PDF metadata dict error: {e}")
            
            # Kapak görseli oluşturma (ilk sayfa render)
            cover_generated = False
            
            # ─── A. pdftoppm ile Kapak Oluşturma (Primary) ─────────
            try:
                import subprocess
                ensure_library_folder()
                cover_filename = f"cover_{uuid.uuid4().hex}.jpg"
                cover_path = os.path.join(LIBRARY_FOLDER, cover_filename)
                
                # Geçici çıkış öneki
                temp_prefix = os.path.join(LIBRARY_FOLDER, f"temp_ppm_{uuid.uuid4().hex}")
                
                # pdftoppm -f 1 -l 1 -jpeg -r 150 file_path temp_prefix
                cmd = ["pdftoppm", "-f", "1", "-l", "1", "-jpeg", "-r", "150", file_path, temp_prefix]
                print(f"DEBUG: Running pdftoppm cmd: {' '.join(cmd)}")
                res = subprocess.run(cmd, stdout=subprocess.PIPE, stderr=subprocess.PIPE, timeout=15)
                
                generated_file = f"{temp_prefix}-1.jpg"
                if os.path.exists(generated_file):
                    os.rename(generated_file, cover_path)
                    meta["coverUrl"] = f"/api/library/cover/{cover_filename}"
                    meta["coverFilename"] = cover_filename
                    cover_generated = True
                    print(f"DEBUG: PDF Cover Generated via pdftoppm: {cover_filename}")
                else:
                    print(f"DEBUG: pdftoppm did not produce output: {res.stderr.decode('utf-8', errors='ignore')}")
            except Exception as e:
                print(f"DEBUG: pdftoppm cover error: {e}")

            # ─── B. pypdfium2 ile Kapak Oluşturma (Fallback) ───────
            if not cover_generated:
                try:
                    page = pdf_doc[0]
                    bitmap = page.render(scale=2)
                    pil_image = bitmap.to_pil()
                    
                    cover_filename = f"cover_{uuid.uuid4().hex}.jpg"
                    cover_path = os.path.join(LIBRARY_FOLDER, cover_filename)
                    ensure_library_folder()
                    pil_image.save(cover_path, format="JPEG", quality=85)
                    
                    meta["coverUrl"] = f"/api/library/cover/{cover_filename}"
                    meta["coverFilename"] = cover_filename
                    cover_generated = True
                    print(f"DEBUG: PDF Cover Generated via pypdfium2 fallback: {cover_filename}")
                except Exception as e:
                    print(f"DEBUG: PDF Cover Fallback Error: {e}")
            
            # İlk sayfadan metin çıkar (title/author fallback)
            if not meta.get("title") or not meta.get("author") or meta["author"] == "Bilinmiyor" or meta["author"] == "":
                try:
                    page = pdf_doc[0]
                    textpage = page.get_textpage()
                    text = textpage.get_text_range()
                    if text:
                        # Satırları temizle
                        cleaned_lines = []
                        for line in text.split('\n'):
                            line = line.strip()
                            if not line:
                                continue
                            # Ortak başlık/sayfa no/yayıncı gibi gürültüleri atla
                            lower_line = line.lower()
                            if any(x in lower_line for x in ['t.c.', 'yayınları', 'isbn', 'sayfa', 'tarih', 'bölüm', 'önsöz', 'içindekiler', 'tüm hakları saklıdır']):
                                continue
                            if len(line) < 2 or len(line) > 150:
                                continue
                            cleaned_lines.append(line)
                        
                        if cleaned_lines:
                            # İlk kalan satır muhtemelen kitap adı
                            candidate_title = cleaned_lines[0]
                            if not meta.get("title") or meta["title"].lower() in ('untitled', 'unknown', 'none', ''):
                                meta["title"] = candidate_title
                                print(f"DEBUG: PDF title from text: {candidate_title[:80]}")
                            
                            # Sonraki satırlardan yazar adı bulmaya çalış
                            if not meta.get("author") or meta["author"] == "Bilinmiyor" or meta["author"] == "":
                                for candidate in cleaned_lines[1:5]:
                                    # Yazar adı genellikle 2-3 kelimeden oluşur, noktalama ve rakam içermez, ilk harfleri büyük olur
                                    words = candidate.split()
                                    if 1 <= len(words) <= 4 and all(w[0].isupper() if w[0].isalpha() else True for w in words if w):
                                        if not any(char.isdigit() or char in '.,;:!?/*-+=' for char in candidate):
                                            meta["author"] = candidate
                                            print(f"DEBUG: PDF author from text: {candidate[:80]}")
                                            break

                        # İlk 3 sayfadaki tüm metni çıkarıp, title/author benzerliklerini bulalım ve düzeltelim
                        first_pages_text = ""
                        for i in range(min(3, len(pdf_doc))):
                            try:
                                page_p = pdf_doc[i]
                                textpage_p = page_p.get_textpage()
                                text_range = textpage_p.get_text_range()
                                if text_range:
                                    first_pages_text += text_range + "\n"
                            except Exception as ep:
                                print(f"DEBUG: PDF text extraction page {i} error: {ep}")

                        if first_pages_text:
                            if meta.get("title"):
                                refined_title = find_exact_matching_phrase(first_pages_text, meta.get("title"))
                                if refined_title:
                                    meta["title"] = refined_title
                            if meta.get("author"):
                                refined_author = find_exact_matching_phrase(first_pages_text, meta.get("author"))
                                if refined_author:
                                    meta["author"] = refined_author

                except Exception as e:
                    print(f"DEBUG: PDF text extraction error: {e}")
            
            pdf_doc.close()
        except Exception as e:
            print(f"DEBUG: pdfium error: {e}")
            
        # ─── 2. XMP Metadata (fallback) ──────────────────────────
        if not meta.get("title") or not meta.get("author") or meta["author"] == "Bilinmiyor":
            try:
                with open(file_path, 'rb') as f:
                    header = f.read(16384)
                    f.seek(0, os.SEEK_END)
                    file_size = f.tell()
                    footer_size = min(file_size, 65536)
                    f.seek(-footer_size, os.SEEK_END)
                    footer = f.read(footer_size)
                    data_chunks = [header, footer]
                    
                    if file_size < 2 * 1024 * 1024:
                        f.seek(0)
                        full_data = f.read()
                        data_chunks = [full_data]
                
                for chunk in data_chunks:
                    xmp_start = chunk.find(b'<x:xmpmeta')
                    if xmp_start != -1:
                        xmp_end = chunk.find(b'</x:xmpmeta>', xmp_start)
                        if xmp_end != -1:
                            try:
                                xmp_content = chunk[xmp_start:xmp_end + 12]
                                
                                if not meta.get("title"):
                                    t_match = re.search(rb'<dc:title>\s*<rdf:Alt>\s*<rdf:li[^>]*>(.*?)</rdf:li>', xmp_content, re.S)
                                    if t_match:
                                        meta["title"] = decode_pdf_str(t_match.group(1)).strip()
                                
                                if not meta.get("author") or meta["author"] == "Bilinmiyor":
                                    c_match = re.search(rb'<dc:creator>\s*<rdf:Seq>\s*<rdf:li>(.*?)</rdf:li>', xmp_content, re.S)
                                    if c_match:
                                        meta["author"] = decode_pdf_str(c_match.group(1)).strip()
                                
                                if not meta.get("description"):
                                    d_match = re.search(rb'<dc:description>\s*<rdf:Alt>\s*<rdf:li[^>]*>(.*?)</rdf:li>', xmp_content, re.S)
                                    if d_match:
                                        meta["description"] = decode_pdf_str(d_match.group(1)).strip()
                                
                                if not meta.get("publisher"):
                                    p_match = re.search(rb'<dc:publisher>\s*<rdf:Bag>\s*<rdf:li>(.*?)</rdf:li>', xmp_content, re.S)
                                    if p_match:
                                        meta["publisher"] = decode_pdf_str(p_match.group(1)).strip()
                                
                            except Exception as e:
                                print(f"DEBUG: XMP Parse Error: {e}")
            except Exception as e:
                print(f"DEBUG: XMP fallback error: {e}")
        
        # 3. Regex Fallback (XMP bulunamazsa)
        if not meta.get("title") or not meta.get("author") or meta["author"] == "Bilinmiyor" or not meta.get("subject") or not meta.get("publisher"):
            try:
                with open(file_path, 'rb') as f:
                    start_data = f.read(4096)
                    f.seek(0, os.SEEK_END)
                    file_size = f.tell()
                    f.seek(max(0, file_size - 4096))
                    end_data = f.read()
                    data_chunks_fallback = [start_data, end_data]
                
                def regex_search_fallback(pattern, content):
                    m1 = re.search(pattern + rb'\s*\((.*?)\)(?!\))', content)
                    if m1:
                        return decode_pdf_str(m1.group(1))
                    m2 = re.search(pattern + rb'\s*<([0-9A-Fa-f]+)>', content)
                    if m2:
                        try:
                            return decode_pdf_str(bytes.fromhex(m2.group(1).decode('ascii')))
                        except:
                            pass
                    return ""
                
                page_count = 0
                for chunk in data_chunks_fallback:
                    if not meta.get("title"):
                        meta["title"] = regex_search_fallback(rb'/Title', chunk).strip()
                    if not meta.get("author") or meta["author"] == "Bilinmiyor":
                        meta["author"] = regex_search_fallback(rb'/Author', chunk).strip()
                    if not meta.get("subject"):
                        meta["subject"] = regex_search_fallback(rb'/Subject', chunk).strip()
                    if not meta.get("publisher"):
                        meta["publisher"] = regex_search_fallback(rb'/Producer', chunk).strip()
                    
                    kw = regex_search_fallback(rb'/Keywords', chunk).strip()
                    if kw:
                        meta["subject"] = f"{meta['subject']}, {kw}" if meta["subject"] else kw
                    
                    counts = re.findall(rb'/Count\s+(\d+)', chunk)
                    if counts:
                        page_count = max([int(c) for c in counts])
                        break
                
                if page_count == 0 and file_size < 5 * 1024 * 1024:
                    with open(file_path, 'rb') as f:
                        full_data = f.read()
                    pages = re.findall(rb'/Type\s*/Page\b', full_data)
                    page_count = len(pages)
                
                if page_count > 0:
                    meta["pages"] = page_count
            
            except Exception as e:
                print(f"DEBUG: Regex fallback error: {e}")
                
    except Exception as e:
        print(f"DEBUG: PDF metadata error: {e}")
    return meta


def require_admin(f):
    """Admin kontrolü decorator (JWT ve Key destekli)"""
    @wraps(f)
    def decorated(*args, **kwargs):
        # 1. Header'lardan kontrol (Legacy X-Admin-Key)
        admin_key = request.headers.get('X-Admin-Key', '')
        if admin_key and admin_key == os.environ.get('ADMIN_SECRET', 'fikir-admin-2024'):
            return f(*args, **kwargs)
            
        # 2. JWT Token kontrolü (Modern mobil yöntem)
        # _get_user_from_token bu dosyanın ilerleyen kısımlarında tanımlıdır.
        user = _get_user_from_token()
        if user and user.role in ['admin', 'super_admin']:
            return f(*args, **kwargs)
            
        return jsonify({'error': 'Unauthorized', 'message': 'Yönetici yetkisi gerekli'}), 401
    return decorated



# ─── PUBLIC API ──────────────────────────────────────────────────

def _process_book_urls(book, base_url):
    """Kitap URL'lerini (kapak vb) absolute hale getir"""
    if book.get('coverUrl') and book['coverUrl'].startswith('/'):
        book['coverUrl'] = f"{base_url.rstrip('/')}{book['coverUrl']}"
    return book

@library_bp.route('/api/library/catalog', methods=['GET'])
def get_catalog():
    """
    Tüm kitap kataloğunu döndürür
    Query params: category, search, page, limit
    """
    try:
        catalog = load_catalog()

        # Sadece aktif kitapları göster
        books = [b for b in catalog if b.get('active', True)]

        # Kategori filtresi
        category = request.args.get('category')
        if category:
            books = [b for b in books if b.get('category') == category]

        # Arama
        search = request.args.get('search', '').strip().lower()
        if search:
            books = [b for b in books if
                     search in b.get('title', '').lower() or
                     search in b.get('author', '').lower() or
                     search in b.get('description', '').lower()]

        # Gruplandırma kontrolü
        flat = request.args.get('flat', 'false').lower() == 'true'

        all_reviews = load_reviews()

        if flat:
            books_list = []
            for b in books:
                book_copy = dict(b)
                # Düz listede her kitap kendi volumes listesini sadece kendisini içerecek şekilde tutar
                book_copy['volumes'] = [{
                    'id': b['id'],
                    'volume': b.get('volume', 0),
                    'format': b.get('format', ''),
                    'filename': b.get('filename', ''),
                    'fileSize': b.get('fileSize', 0),
                    'fileSizeFormatted': b.get('fileSizeFormatted', ''),
                    'pages': b.get('pages', 0),
                    'downloadCount': b.get('downloadCount', 0),
                    'addedAt': b.get('addedAt', 0)
                }]
                book_copy['totalVolumes'] = 1
                
                # Rating hesaplama
                book_reviews = all_reviews.get(b['id'], [])
                ratings = [r['rating'] for r in book_reviews if r.get('rating')]
                avg_rating = round(sum(ratings) / len(ratings), 1) if ratings else 0.0
                book_copy['averageRating'] = avg_rating
                
                books_list.append(book_copy)
        else:
            # Gruplandırma (groupId'ye göre)
            grouped_books = {}
            for b in books:
                gid = b.get('groupId', b['id']) # groupId yoksa (eski kitaplar), id'yi groupId olarak kullan
                if gid not in grouped_books:
                    # İlk karşılaşılan cildi ana kitap bilgisi olarak kullanıyoruz
                    # Sığ bir kopya oluşturuyoruz ki asıl veriyi bozmayalım
                    group_main = dict(b)
                    group_main['volumes'] = []
                    # Ana kitabın ID'si grubun id'si olsun, ya da ilk cilt olarak kalsın
                    # Frontend bunu tek kitapmış gibi renderlayacak
                    grouped_books[gid] = group_main
                
                # Bu cildin bilgilerini volumes listesine ekle
                grouped_books[gid]['volumes'].append({
                    'id': b['id'],
                    'volume': b.get('volume', 0),
                    'format': b.get('format', ''),
                    'filename': b.get('filename', ''),
                    'fileSize': b.get('fileSize', 0),
                    'fileSizeFormatted': b.get('fileSizeFormatted', ''),
                    'pages': b.get('pages', 0),
                    'downloadCount': b.get('downloadCount', 0),
                    'addedAt': b.get('addedAt', 0)
                })
                
                # Gruba ait toplam indirme sayısını vs. toplayabiliriz
                if b['id'] != grouped_books[gid]['id']:
                    grouped_books[gid]['downloadCount'] = grouped_books[gid].get('downloadCount', 0) + b.get('downloadCount', 0)

            # Average rating for each grouped book
            for gid, group in grouped_books.items():
                main_book_id = group['id']
                book_reviews = all_reviews.get(main_book_id, [])
                ratings = [r['rating'] for r in book_reviews if r.get('rating')]
                avg_rating = round(sum(ratings) / len(ratings), 1) if ratings else 0.0
                group['averageRating'] = avg_rating

            books_list = list(grouped_books.values())
            # Volumes'ları cilt numarasına göre sırala ve totalVolumes ayarla
            for b in books_list:
                b['volumes'].sort(key=lambda x: x.get('volume', 0))
                b['totalVolumes'] = len(b['volumes'])

        # Sıralama: öne çıkan önce, sonra ekleme tarihi
        books_list.sort(key=lambda b: (
            -b.get('featured', 0),
            -b.get('downloadCount', 0),
            -b.get('addedAt', 0)
        ))

        # URL'leri işle
        base_url = request.url_root
        books_list = [_process_book_urls(b, base_url) for b in books_list]

        # Sayfalama
        page = int(request.args.get('page', 1))
        limit = int(request.args.get('limit', 50))
        start = (page - 1) * limit
        end = start + limit

        return jsonify({
            'success': True,
            'books': books_list[start:end],
            'total': len(books_list),
            'page': page,
            'totalPages': (len(books_list) + limit - 1) // limit,
            'categories': CATEGORIES,
        })

    except Exception as e:
        current_app.logger.error(f"[LIBRARY] Error getting catalog: {e}")
        return jsonify({'error': 'Failed to load catalog'}), 500


# ==================== KÜTÜPHANE - KİTAP TAKİBİ ====================

@library_bp.route('/api/library/my-books', methods=['GET'])
@token_required
def get_my_books(current_user):
    """Kullanıcının okuduğu/okumaya devam ettiği kitapları getirir."""
    from flask import current_app
    try:
        try:
            from backend.models.user import UserBook
        except ImportError:
            try:
                from models.user import UserBook
            except ImportError:
                UserBook = None
        
        if UserBook is None:
            current_app.logger.error("[LIBRARY] UserBook model not found")
            return jsonify({'error': 'Kitap modeli bulunamadı'}), 500
            
        # Tüm kitapların metadata bilgilerini al
        catalog = load_catalog()
        books_meta = {book['id']: book for book in catalog}

        # Kullanıcının UserBook kayıtlarını al
        user_books = UserBook.query.filter_by(user_id=current_user.id).order_by(UserBook.last_read_at.desc()).all()

        # URL'leri işle
        base_url = request.url_root
        results = []
        for ub in user_books:
            # Metadata kontrolü
            if ub.book_id in books_meta:
                book_data = books_meta[ub.book_id].copy()
                book_data['userStatus'] = ub.status
                book_data['pagesRead'] = ub.pages_read
                book_data['startedAt'] = ub.started_at.isoformat() if ub.started_at else None
                book_data['completedAt'] = ub.completed_at.isoformat() if ub.completed_at else None
                book_data['lastReadAt'] = ub.last_read_at.isoformat() if ub.last_read_at else None
                
                # URL'leri absolute hale getir
                book_data = _process_book_urls(book_data, base_url)
                results.append(book_data)

        return jsonify(results), 200

    except Exception as e:
        current_app.logger.error(f"[LIBRARY] Error getting my books: {str(e)}")
        import traceback
        traceback.print_exc()
        return jsonify({'error': 'Kitaplarınız alınamadı', 'details': str(e)}), 500


@library_bp.route('/api/library/book/<book_id>/progress', methods=['POST'])
@token_required
def update_book_progress(current_user, book_id):
    """
    Kitap okuma durumunu günceller.
    Beklenen body (Opsiyonel alanlar olabilir):
    {
       "status": "reading" | "completed",
       "pagesRead": 50
    }
    """
    try:
        from flask import current_app
        try:
            from backend.models.user import UserBook
        except ImportError:
            try:
                from models.user import UserBook
            except ImportError:
                UserBook = None
        
        if UserBook is None:
            current_app.logger.error("[LIBRARY] UserBook model not found")
            return jsonify({'error': 'Kitap modeli bulunamadı'}), 500
            
        from backend.extensions import db
        import datetime
        # from flask import current_app as logger # Removed this line

        # Kitap katalogda var mı kontrol et
        catalog = load_catalog()
        book_exists = any(b['id'] == book_id for b in catalog)
        if not book_exists:
            return jsonify({'error': 'Kitap bulunamadı'}), 404

        data = request.get_json() or {}
        
        status = data.get('status')
        pages_read = data.get('pagesRead')

        ub = UserBook.query.filter_by(user_id=current_user.id, book_id=book_id).first()

        if not ub:
            # Kitap daha önce izlenmiyorsa oluştur
            ub = UserBook(
                user_id=current_user.id,
                book_id=book_id,
                status=status if status else 'reading',
                pages_read=pages_read if pages_read is not None else 0
            )
            # Eğer initial durum completed ise
            if ub.status == 'completed':
                ub.completed_at = datetime.datetime.utcnow()
            
            db.session.add(ub)
        else:
            # Mevcut kaydı güncelle
            old_status = ub.status
            old_pages = ub.pages_read or 0

            if status:
                # Durum reading -> completed olduysa
                if ub.status != 'completed' and status == 'completed':
                    ub.completed_at = datetime.datetime.utcnow()
                    # Toplam okuma sayısını artır
                    try:
                        current_user.total_reads = (current_user.total_reads or 0) + 1
                    except Exception as e:
                        current_app.logger.error(f"[LIBRARY] Fail to update total_reads: {e}")
                # Durum completed -> reading olduysa
                elif ub.status == 'completed' and status == 'reading':
                     ub.completed_at = None
                     # Toplam okuma sayısını azalt (geri alındığı için)
                     try:
                        current_user.total_reads = max(0, (current_user.total_reads or 0) - 1)
                     except Exception as e:
                        current_app.logger.error(f"[LIBRARY] Fail to update total_reads: {e}")
                
                ub.status = status
                
            if pages_read is not None:
                # Global istatistikleri güncelle (sayfa farkı kadar)
                try:
                    from backend.models.user import UserStats
                    stats = UserStats.query.filter_by(user_id=current_user.id).first()
                    if stats:
                        page_diff = pages_read - old_pages
                        if page_diff != 0:
                            stats.pages_read = (stats.pages_read or 0) + page_diff
                            # Günlük log'u da güncelle
                            try:
                                from backend.routes.statistics import get_or_create_activity_log
                                log = get_or_create_activity_log(current_user.id)
                                # activity_log'da quran_reads veya yeni bir kitap_reads alanı yoksa quran_reads'e ekleyelim (veya genel aktivite)
                                # Şu an quran_reads ağırlıklı olduğu için ona ekliyoruz veya dokunmuyoruz.
                                # stats.pages_read yeterli summary için.
                            except: pass
                except Exception as e:
                    current_app.logger.error(f"[LIBRARY] Fail to update UserStats: {e}")

                ub.pages_read = pages_read

        db.session.commit()

        return jsonify({
            'message': 'İlerleme kaydedildi',
            'progress': ub.to_dict()
        }), 200

    except Exception as e:
        current_app.logger.error(f"[LIBRARY] Error updating book progress: {str(e)}")
        db.session.rollback()
        return jsonify({'error': 'İlerleme kaydedilemedi', 'details': str(e)}), 500


@library_bp.route('/api/library/book/<book_id>', methods=['GET'])
def get_book_info(book_id):
    """Tek kitap detayı"""
    try:
        catalog = load_catalog()
        book = next((b for b in catalog if b['id'] == book_id), None)
        if not book:
            return jsonify({'error': 'Book not found'}), 404
        
        # URL işle
        book = _process_book_urls(book, request.url_root)

        return jsonify({'success': True, 'book': book})

    except Exception as e:
        current_app.logger.error(f"[LIBRARY] Error: {e}")
        return jsonify({'error': 'Failed'}), 500


@library_bp.route('/api/library/download/<book_id>', methods=['GET'])
def download_book(book_id):
    """Kitap dosyasını indir"""
    try:
        catalog = load_catalog()
        book = next((b for b in catalog if b['id'] == book_id), None)
        if not book:
            return jsonify({'error': 'Book not found'}), 404

        filename = book.get('filename')
        if not filename:
            return jsonify({'error': 'No file associated'}), 404

        file_path = os.path.join(LIBRARY_FOLDER, filename)
        if not os.path.exists(file_path):
            return jsonify({'error': 'File not found on server'}), 404

        # İndirme sayısını artır
        book['downloadCount'] = book.get('downloadCount', 0) + 1
        save_catalog(catalog)

        mimetype = 'application/epub+zip' if filename.endswith('.epub') else 'application/pdf'

        return send_from_directory(
            LIBRARY_FOLDER,
            filename,
            mimetype=mimetype,
            as_attachment=True,
            download_name=f"{book['title']}.{filename.rsplit('.', 1)[1]}"
        )

    except Exception as e:
        current_app.logger.error(f"[LIBRARY] Download error: {e}")
        return jsonify({'error': 'Download failed'}), 500


@library_bp.route('/api/library/cover/<filename>', methods=['GET'])
def get_cover_image(filename):
    """Kapak görselini sun"""
    try:
        return send_from_directory(LIBRARY_FOLDER, filename)
    except Exception as e:
        return jsonify({'error': 'Image not found'}), 404


@library_bp.route('/api/library/categories', methods=['GET'])
def get_categories():
    """Kategori listesi + her kategorideki kitap sayısı"""
    try:
        catalog = load_catalog()
        active_books = [b for b in catalog if b.get('active', True)]

        category_counts = {}
        for cat_key, cat_name in CATEGORIES.items():
            count = len([b for b in active_books if b.get('category') == cat_key])
            category_counts[cat_key] = {
                'name': cat_name,
                'count': count
            }

        return jsonify({
            'success': True,
            'categories': category_counts,
            'totalBooks': len(active_books)
        })

    except Exception as e:
        current_app.logger.error(f"[LIBRARY] Error: {e}")
        return jsonify({'error': 'Failed'}), 500


# ─── REVIEWS / RATINGS / RECOMMENDATIONS ─────────────────────────

REVIEWS_FILE = os.path.join(LIBRARY_FOLDER, 'reviews.json')
RECOMMENDATIONS_FILE = os.path.join(LIBRARY_FOLDER, 'recommendations.json')


def load_reviews():
    ensure_library_folder()
    try:
        if not os.path.exists(REVIEWS_FILE):
            return {}
        with open(REVIEWS_FILE, 'r', encoding='utf-8') as f:
            return json.load(f)
    except (json.JSONDecodeError, FileNotFoundError):
        return {}


def save_reviews(data):
    ensure_library_folder()
    with open(REVIEWS_FILE, 'w', encoding='utf-8') as f:
        json.dump(data, f, ensure_ascii=False, indent=2)


def load_recommendations():
    ensure_library_folder()
    try:
        if not os.path.exists(RECOMMENDATIONS_FILE):
            return []
        with open(RECOMMENDATIONS_FILE, 'r', encoding='utf-8') as f:
            return json.load(f)
    except (json.JSONDecodeError, FileNotFoundError):
        return []


def save_recommendations(data):
    ensure_library_folder()
    with open(RECOMMENDATIONS_FILE, 'w', encoding='utf-8') as f:
        json.dump(data, f, ensure_ascii=False, indent=2)


def _get_user_from_token():
    """Token varsa user bilgisini döndür, yoksa None"""
    auth_header = request.headers.get('Authorization', '')
    if not auth_header or not auth_header.startswith('Bearer '):
        return None
    token = auth_header.replace('Bearer ', '').strip()
    if not token or len(token.split('.')) != 3:
        return None
    try:
        import jwt
        from flask import current_app
        secret_key = current_app.config.get('SECRET_KEY')
        data = jwt.decode(token, secret_key, algorithms=['HS256'])
        if data.get('type') != 'auth':
            return None
        from backend.extensions import db
        from backend.models.user import User
        user = db.session.get(User, int(data['sub']))
        return user
    except Exception:
        return None


@library_bp.route('/api/library/book/<book_id>/reviews', methods=['GET'])
def get_book_reviews(book_id):
    """Kitap yorumları ve puanlamaları"""
    try:
        all_reviews = load_reviews()
        book_reviews = all_reviews.get(book_id, [])

        # Ortalama puan
        ratings = [r['rating'] for r in book_reviews if r.get('rating')]
        avg_rating = round(sum(ratings) / len(ratings), 1) if ratings else 0
        
        # Mevcut kullanıcının review'ı var mı?
        user = _get_user_from_token()
        user_review = None
        if user:
            user_review = next((r for r in book_reviews if r.get('userId') == user.id), None)

        return jsonify({
            'success': True,
            'reviews': book_reviews,
            'averageRating': avg_rating,
            'totalReviews': len(book_reviews),
            'ratingDistribution': {
                str(i): len([r for r in book_reviews if r.get('rating') == i])
                for i in range(1, 6)
            },
            'userReview': user_review
        })
    except Exception as e:
        current_app.logger.error(f"[LIBRARY] Reviews error: {e}")
        return jsonify({'error': 'Failed to load reviews'}), 500


@library_bp.route('/api/library/book/<book_id>/review', methods=['POST'])
def add_or_update_review(book_id):
    """Yorum ekle veya güncelle (giriş yapmış kullanıcı)"""
    try:
        user = _get_user_from_token()
        if not user:
            return jsonify({'error': 'Giriş yapmanız gerekiyor'}), 401

        data = request.get_json()
        if not data:
            return jsonify({'error': 'Veri gerekli'}), 400

        rating = data.get('rating')
        comment = (data.get('comment') or '').strip()

        if not rating or not isinstance(rating, (int, float)) or rating < 1 or rating > 5:
            return jsonify({'error': 'Geçerli bir puan girin (1-5)'}), 400
        
        rating = int(rating)

        all_reviews = load_reviews()
        if book_id not in all_reviews:
            all_reviews[book_id] = []

        # Mevcut review var mı?
        existing_idx = next((i for i, r in enumerate(all_reviews[book_id]) if r.get('userId') == user.id), None)

        review_obj = {
            'userId': user.id,
            'username': user.username or user.name or 'Anonim',
            'rating': rating,
            'comment': comment[:500],  # Max 500 karakter
            'createdAt': int(time.time()),
            'updatedAt': int(time.time()),
        }

        if existing_idx is not None:
            # Güncelle
            review_obj['createdAt'] = all_reviews[book_id][existing_idx].get('createdAt', int(time.time()))
            all_reviews[book_id][existing_idx] = review_obj
            msg = 'Yorumunuz güncellendi'
        else:
            all_reviews[book_id].append(review_obj)
            msg = 'Yorumunuz eklendi'

        save_reviews(all_reviews)

        # Ortalama puan hesapla
        ratings = [r['rating'] for r in all_reviews[book_id] if r.get('rating')]
        avg_rating = round(sum(ratings) / len(ratings), 1) if ratings else 0

        return jsonify({
            'success': True,
            'message': msg,
            'review': review_obj,
            'averageRating': avg_rating,
            'totalReviews': len(all_reviews[book_id])
        })
    except Exception as e:
        current_app.logger.error(f"[LIBRARY] Add review error: {e}")
        return jsonify({'error': 'Yorum eklenemedi'}), 500


@library_bp.route('/api/library/book/<book_id>/review', methods=['DELETE'])
def delete_review(book_id):
    """Kendi yorumunu sil"""
    try:
        user = _get_user_from_token()
        if not user:
            return jsonify({'error': 'Giriş yapmanız gerekiyor'}), 401

        all_reviews = load_reviews()
        if book_id not in all_reviews:
            return jsonify({'error': 'Yorum bulunamadı'}), 404

        original_len = len(all_reviews[book_id])
        all_reviews[book_id] = [r for r in all_reviews[book_id] if r.get('userId') != user.id]
        
        if len(all_reviews[book_id]) == original_len:
            return jsonify({'error': 'Yorum bulunamadı'}), 404

        save_reviews(all_reviews)
        return jsonify({'success': True, 'message': 'Yorumunuz silindi'})
    except Exception as e:
        current_app.logger.error(f"[LIBRARY] Delete review error: {e}")
        return jsonify({'error': 'Yorum silinemedi'}), 500


@library_bp.route('/api/library/book/<book_id>/vote', methods=['POST'])
def vote_review(book_id):
    """Bir yoruma oy ver (beğen / beğenme)"""
    try:
        user = _get_user_from_token()
        if not user:
            return jsonify({'error': 'Giriş yapmanız gerekiyor'}), 401

        data = request.get_json()
        target_user_id = data.get('targetUserId')
        vote_type = data.get('voteType')  # 'up' veya 'down'

        if not target_user_id or vote_type not in ('up', 'down'):
            return jsonify({'error': 'Geçersiz oy parametreleri'}), 400

        all_reviews = load_reviews()
        if book_id not in all_reviews:
            return jsonify({'error': 'Kitap bulunamadı'}), 404

        review = next((r for r in all_reviews[book_id] if r.get('userId') == target_user_id), None)
        if not review:
            return jsonify({'error': 'Yorum bulunamadı'}), 404

        # Kendi yorumuna oy veremez kısıtlaması kaldırıldı (kullanıcı talebi)

        # votes dict yapısı: { "userId": "up" | "down" }
        if 'votes' not in review:
            review['votes'] = {}

        prev_vote = review['votes'].get(str(user.id))
        if prev_vote == vote_type:
            # Aynı oy tekrar => geri al
            del review['votes'][str(user.id)]
        else:
            review['votes'][str(user.id)] = vote_type

        # Toplam oy hesapla
        up_count = sum(1 for v in review['votes'].values() if v == 'up')
        down_count = sum(1 for v in review['votes'].values() if v == 'down')
        review['upvotes'] = up_count
        review['downvotes'] = down_count

        save_reviews(all_reviews)

        return jsonify({
            'success': True,
            'upvotes': up_count,
            'downvotes': down_count,
            'userVote': review['votes'].get(str(user.id))
        })
    except Exception as e:
        current_app.logger.error(f"[LIBRARY] Vote error: {e}")
        return jsonify({'error': 'Oy verilemedi'}), 500


@library_bp.route('/api/library/recommendations', methods=['GET'])
def get_recommendations():
    """Kitap önerilerini getir"""
    try:
        recs = load_recommendations()
        
        # Kullanıcı bilgisini zenginleştir
        user = _get_user_from_token()

        # En son öneriler önce
        recs.sort(key=lambda r: r.get('createdAt', 0), reverse=True)

        return jsonify({
            'success': True,
            'recommendations': recs[:50],  # Son 50 öneri
            'total': len(recs)
        })
    except Exception as e:
        current_app.logger.error(f"[LIBRARY] Recommendations error: {e}")
        return jsonify({'error': 'Failed'}), 500


@library_bp.route('/api/library/recommendations', methods=['POST'])
def add_recommendation():
    """Kitap önerisi gönder"""
    try:
        user = _get_user_from_token()
        if not user:
            return jsonify({'error': 'Giriş yapmanız gerekiyor'}), 401

        data = request.get_json()
        if not data:
            return jsonify({'error': 'Veri gerekli'}), 400

        title = (data.get('title') or '').strip()
        author = (data.get('author') or '').strip()
        reason = (data.get('reason') or '').strip()
        category = (data.get('category') or 'genel').strip()

        if not title:
            return jsonify({'error': 'Kitap adı gerekli'}), 400
        if not author:
            return jsonify({'error': 'Yazar adı gerekli'}), 400

        recs = load_recommendations()

        # Aynı kullanıcı aynı kitabı tekrar öneremez
        existing = next((r for r in recs if r.get('userId') == user.id and r.get('title', '').lower() == title.lower()), None)
        if existing:
            return jsonify({'error': 'Bu kitabı zaten önerdiniz'}), 400

        rec_obj = {
            'id': uuid.uuid4().hex[:12],
            'userId': user.id,
            'username': user.username or user.name or 'Anonim',
            'title': title[:200],
            'author': author[:100],
            'reason': reason[:500],
            'category': category if category in CATEGORIES else 'genel',
            'upvotes': 0,
            'votes': {},
            'createdAt': int(time.time()),
        }

        recs.append(rec_obj)
        save_recommendations(recs)

        return jsonify({
            'success': True,
            'message': 'Öneriniz eklendi!',
            'recommendation': rec_obj
        })
    except Exception as e:
        current_app.logger.error(f"[LIBRARY] Add recommendation error: {e}")
        return jsonify({'error': 'Öneri eklenemedi'}), 500


@library_bp.route('/api/library/recommendations/<rec_id>/vote', methods=['POST'])
def vote_recommendation(rec_id):
    """Bir öneriye oy ver"""
    try:
        user = _get_user_from_token()
        if not user:
            return jsonify({'error': 'Giriş yapmanız gerekiyor'}), 401

        recs = load_recommendations()
        rec = next((r for r in recs if r.get('id') == rec_id), None)
        if not rec:
            return jsonify({'error': 'Öneri bulunamadı'}), 404

        if 'votes' not in rec:
            rec['votes'] = {}

        user_key = str(user.id)
        if user_key in rec['votes']:
            # Oy geri al
            del rec['votes'][user_key]
        else:
            rec['votes'][user_key] = 'up'

        rec['upvotes'] = len(rec['votes'])
        save_recommendations(recs)

        return jsonify({
            'success': True,
            'upvotes': rec['upvotes'],
            'voted': user_key in rec['votes']
        })
    except Exception as e:
        current_app.logger.error(f"[LIBRARY] Vote recommendation error: {e}")
        return jsonify({'error': 'Oy verilemedi'}), 500


# ─── ADMIN API ──────────────────────────────────────────────────

@library_bp.route('/api/library/admin/upload-cover', methods=['POST'])
@require_admin
def upload_cover():
    """Admin: Kapak görseli yükle"""
    try:
        ensure_library_folder()

        if 'cover' not in request.files:
            return jsonify({'error': 'No cover file'}), 400
        
        file = request.files['cover']
        if file.filename == '':
            return jsonify({'error': 'Empty filename'}), 400

        if not allowed_cover_file(file.filename):
            return jsonify({'error': 'Invalid image format'}), 400

        ext = file.filename.rsplit('.', 1)[1].lower()
        unique_name = f"cover_{uuid.uuid4().hex[:8]}.{ext}"
        
        file_path = os.path.join(LIBRARY_FOLDER, unique_name)
        file.save(file_path)

        return jsonify({
            'success': True,
            'filename': unique_name,
            'url': f"/api/library/cover/{unique_name}"
        })

    except Exception as e:
        current_app.logger.error(f"[LIBRARY] Cover upload error: {e}")
        return jsonify({'error': str(e)}), 500


@library_bp.route('/api/library/admin/analyze', methods=['POST'])
@require_admin
def analyze_book():
    """Admin: Yüklenmek üzere seçilen dosyayı analiz et ve meta verileri çıkar"""
    print("[LIBRARY] analyze_book endpoint called")
    try:
        if 'file' not in request.files:
            return jsonify({'error': 'Dosya bulunamadı'}), 400

        file = request.files['file']
        # Frontend'den gelen orijinal dosya adını al (query param)
        original_filename = request.args.get('filename', file.filename)
        print(f"[LIBRARY] Received file: {file.filename}")
        print(f"[LIBRARY] Original filename from frontend: {original_filename}")
        if not allowed_file(original_filename):
            return jsonify({'error': 'Desteklenmeyen dosya formatı'}), 400

        # Kapak çıkarma isteği optional (query param)
        extract_cover = request.args.get('extract_cover', 'true').lower() == 'true'

        # Geçici dosya oluştur
        ext = file.filename.rsplit('.', 1)[1].lower()
        temp_path = os.path.join(LIBRARY_FOLDER, f"temp_analyze_{uuid.uuid4().hex}.{ext}")
        ensure_library_folder()
        file.save(temp_path)

        # Dosya adından yazar/kitap adı ayıkla
        fn_title, fn_author = parse_filename_to_title_and_author(original_filename)

        meta = {"title": fn_title, "author": fn_author, "description": "", "language": "tr", "pages": 0}

        if ext == 'epub':
            meta = extract_epub_metadata(temp_path, original_filename)
        elif ext == 'docx':
            meta = extract_docx_metadata(temp_path)
        elif ext == 'pdf':
            meta = extract_pdf_metadata(temp_path, original_filename)

        # Varsayılan başlık dosya adı olsun (eğer meta veride yoksa veya anlamsızsa)
        if not meta.get("title") or str(meta.get("title")).lower().strip() in ('untitled', 'unknown', 'none', '', 'pdf document', 'epub document', 'microsoft word'):
            meta["title"] = fn_title

        # Yazar boşsa veya anlamsızsa dosya adından çıkardığımız yazar olsun
        if not meta.get("author") or str(meta.get("author")).lower().strip() in ('untitled', 'unknown', 'none', '', 'bilinmiyor'):
            meta["author"] = fn_author

        # Google Books API check
        search_title = meta.get("title", "").strip()
        search_author = meta.get("author", "").strip()
        
        is_meaningful = True
        if not search_title or len(search_title) < 3:
            is_meaningful = False
        else:
            lower_title = search_title.lower()
            placeholders = ['untitled', 'unknown', 'none', 'scan', 'document', 'camscanner', 'kopyası', 'copy', 'pdf document', 'epub document', 'microsoft word']
            if any(p in lower_title for p in placeholders):
                is_meaningful = False
                
        if is_meaningful:
            try:
                query = search_title
                if search_author and search_author.lower() != 'bilinmiyor':
                    query = f"{search_title} {search_author}"
                
                gb_info = GoogleBooksAPI.search_book(query)
                if not gb_info and search_author and search_author.lower() != 'bilinmiyor':
                    gb_info = GoogleBooksAPI.search_book(search_title)
                    
                if gb_info:
                    from difflib import SequenceMatcher
                    gb_title = gb_info.get('title', '')
                    sim_ratio = SequenceMatcher(None, search_title.lower(), gb_title.lower()).ratio()
                    
                    # Eğer başlıklar %45'ten fazla benzerse veya biri diğerinin içinde geçiyorsa kabul et
                    is_match = sim_ratio >= 0.45 or search_title.lower() in gb_title.lower() or gb_title.lower() in search_title.lower()
                    
                    if is_match:
                        current_app.logger.info(f"[GoogleBooks] Match found! Overwriting metadata with Google Books data.")
                        if gb_info.get('title'):
                            meta['title'] = gb_info['title']
                        if gb_info.get('authors'):
                            meta['author'] = ", ".join(gb_info['authors'])
                        if gb_info.get('publisher'):
                            meta['publisher'] = gb_info['publisher']
                        if gb_info.get('description'):
                            meta['description'] = gb_info['description']
                        if gb_info.get('pageCount') and int(gb_info['pageCount']) > 0:
                            if not meta.get('pages') or int(meta['pages']) == 0:
                                meta['pages'] = gb_info['pageCount']
                        if gb_info.get('categories'):
                            meta['subject'] = " ".join(gb_info['categories'])
            except Exception as gb_err:
                current_app.logger.error(f"[GoogleBooks] Integration error: {gb_err}")

        # Otomatik kategori tespiti
        suggested_category = detect_category(
            meta.get("subject", ""),
            meta.get("title", ""),
            meta.get("description", "")
        )

        # Analiz bitti, geçici dosyayı (kitap dosyasını) sil
        try:
            os.remove(temp_path)
        except:
            pass

        # Kapak URL'si varsa ama extract_cover false ise kaldır
        if not extract_cover and meta.get("coverUrl"):
            meta["coverUrl"] = ""
            meta["coverFilename"] = ""

        return jsonify({
            'success': True,
            'metadata': meta,
            'hasCover': bool(meta.get("coverUrl")),
            'suggestedCategory': suggested_category
        })
    except Exception as e:
        current_app.logger.error(f"[LIBRARY] Analysis error: {e}")
        return jsonify({'error': str(e)}), 500


@library_bp.route('/api/library/admin/upload', methods=['POST'])
@require_admin
def upload_book():
    """
    Admin: Yeni kitap yükle
    multipart/form-data: file, title, author, category, description, language, pages
    """
    try:
        ensure_library_folder()

        if 'file' not in request.files:
            return jsonify({'error': 'No file uploaded'}), 400

        file = request.files['file']
        if file.filename == '':
            return jsonify({'error': 'Empty filename'}), 400

        if not allowed_file(file.filename):
            return jsonify({'error': 'Only EPUB and PDF files allowed'}), 400

        # Temel EPUB doğrulaması (Gerçek bir ZIP mi?)
        if file.filename.lower().endswith('.epub'):
            try:
                with zipfile.ZipFile(BytesIO(file.read()), 'r') as z:
                    if 'META-INF/container.xml' not in z.namelist():
                        return jsonify({'error': 'Geçersiz EPUB: container.xml bulunamadı'}), 400
                file.seek(0) # Başa dön
            except zipfile.BadZipFile:
                return jsonify({'error': 'Geçersiz EPUB: ZIP yapısı bozuk'}), 400
            except Exception as e:
                return jsonify({'error': f'EPUB doğrulama hatası: {str(e)}'}), 400

        # Dosya boyutu kontrolü
        file.seek(0, os.SEEK_END)
        file_size = file.tell()
        file.seek(0)

        if file_size > MAX_FILE_SIZE:
            return jsonify({'error': f'File too large. Max {MAX_FILE_SIZE // (1024*1024)} MB'}), 400

        # Benzersiz dosya adı oluştur
        ext = file.filename.rsplit('.', 1)[1].lower()
        book_id = str(uuid.uuid4())[:8]
        safe_filename = f"{book_id}.{ext}"

        # MD5 hash hesapla (Kayıttan önce mükerrer kontrolü için)
        md5 = hashlib.md5()
        for chunk in iter(lambda: file.read(8192), b''):
            md5.update(chunk)
        file.seek(0)
        file_md5 = md5.hexdigest()

        # Katalogda ara
        catalog = load_catalog()
        duplicate = next((b for b in catalog if b.get('md5') == file_md5), None)
        if duplicate:
            return jsonify({
                'success': False,
                'error': f'Bu kitap zaten yüklü: "{duplicate["title"]}"',
                'duplicate': duplicate['id']
            }), 400

        # Dosyayı kaydet
        file_path = os.path.join(LIBRARY_FOLDER, safe_filename)
        file.save(file_path)

        # Metadata (Temizlenmiş)
        title = clean_html(request.form.get('title', file.filename.rsplit('.', 1)[0]))
        author = clean_html(request.form.get('author', ''))
        category = request.form.get('category', 'genel')
        description = clean_html(request.form.get('description', ''))
        language = request.form.get('language', 'tr')
        pages = request.form.get('pages', '0')
        cover_color = request.form.get('coverColor', '#3B82F6')
        publisher = clean_html(request.form.get('publisher', ''))
        subject = clean_html(request.form.get('subject', ''))
        volume = request.form.get('volume', '')
        group_id = request.form.get('groupId', '').strip()
        
        if not group_id:
            group_id = str(uuid.uuid4())
        
        # Cover filename from previous upload step
        cover_filename = request.form.get('cover', '')
        cover_url = ''
        if cover_filename:
            # Save relative URL
            cover_url = f"/api/library/cover/{cover_filename}"
            unique_name = cover_filename
        else:
            unique_name = ""

        book_entry = {
            'id': book_id,
            'title': title,
            'author': author,
            'category': category if category in CATEGORIES else 'genel',
            'description': description,
            'language': language,
            'pages': int(pages) if pages.isdigit() else 0,
            'publisher': publisher,
            'subject': subject,
            'format': ext,
            'filename': safe_filename,
            'fileSize': file_size,
            'fileSizeFormatted': f"{file_size / (1024*1024):.1f} MB" if file_size > 1024*1024 else f"{file_size / 1024:.1f} KB",
            'md5': file_md5,
            'coverColor': cover_color,
            'coverUrl': cover_url,
            'coverFilename': unique_name,
            'downloadCount': 0,
            'featured': 0,
            'active': True,
            'groupId': group_id,
            'volume': int(volume) if volume and volume.isdigit() else 0,
            'totalVolumes': 1,
            'addedAt': int(time.time()),
            'updatedAt': int(time.time()),
        }

        # Kataloğa ekle
        catalog = load_catalog()
        
        # totalVolumes güncelle (aynı grubun tüm ciltleri için)
        group_books = [b for b in catalog if b.get('groupId') == group_id]
        new_total = len(group_books) + 1
        for b in group_books:
            b['totalVolumes'] = new_total
        book_entry['totalVolumes'] = new_total
            
        catalog.append(book_entry)
        save_catalog(catalog)

        current_app.logger.info(f"[LIBRARY] Book uploaded: {title} ({safe_filename})")

        return jsonify({
            'success': True,
            'message': f'"{title}" başarıyla yüklendi',
            'book': book_entry
        }), 201

    except Exception as e:
        current_app.logger.error(f"[LIBRARY] Upload error: {e}")
        return jsonify({'error': f'Upload failed: {str(e)}'}), 500


@library_bp.route('/api/library/admin/update/<book_id>', methods=['PUT'])
@require_admin
def update_book(book_id):
    """Admin: Kitap bilgilerini güncelle"""
    try:
        catalog = load_catalog()
        book = next((b for b in catalog if b['id'] == book_id), None)
        if not book:
            return jsonify({'error': 'Book not found'}), 404

        data = request.get_json() or {}

        updatable = ['title', 'author', 'category', 'description', 'language',
                      'pages', 'publisher', 'subject', 'coverColor', 'featured', 'active', 'volume', 'groupId', 'cover']
        for key in updatable:
            if key in data:
                val = data[key]
                if key in ['title', 'author', 'description', 'publisher', 'subject', 'groupId']:
                    val = clean_html(val) if key != 'groupId' else val.strip()
                book[key] = val

        # Eğer groupId değiştiyse veya volume durumu değiştiyse, tüm groupları recalculate et
        if 'groupId' in data or 'volume' in data:
            all_groups = set(b.get('groupId') for b in catalog if b.get('groupId'))
            for gid in all_groups:
                g_books = [b for b in catalog if b.get('groupId') == gid]
                for g in g_books:
                    g['totalVolumes'] = len(g_books)

        book['updatedAt'] = int(time.time())
        save_catalog(catalog)

        return jsonify({'success': True, 'book': book})

    except Exception as e:
        current_app.logger.error(f"[LIBRARY] Update error: {e}")
        return jsonify({'error': 'Update failed'}), 500


@library_bp.route('/api/library/admin/delete/<book_id>', methods=['DELETE'])
def delete_book(book_id):
    """Kitap sil"""
    auth_header = request.headers.get('Authorization')
    admin_key = request.headers.get('X-Admin-Key')
    
    if not admin_key and not auth_header:
         return jsonify({'success': False, 'error': 'Yetkisiz erişim'}), 401
    
    catalog = load_catalog()
    book = next((b for b in catalog if b['id'] == book_id), None)
    
    if not book:
        print(f"DEBUG: Delete failed - Book {book_id} not found in catalog")
        return jsonify({'success': False, 'error': 'Kitap bulunamadı'}), 404

    try:
        print(f"DEBUG: Deleting book {book['title']} ({book_id})")
        
        # Dosyayı sil
        if book.get('filename'):
            file_path = os.path.join(LIBRARY_FOLDER, book['filename'])
            if os.path.exists(file_path):
                try:
                    os.remove(file_path)
                    print(f"DEBUG: Deleted file {file_path}")
                except Exception as e:
                    print(f"ERROR: Failed to delete file {file_path}: {e}")
            else:
                 print(f"DEBUG: File not found at {file_path}, skipping delete")
            
        # Kapak varsa sil
        if book.get('coverFilename'):
             cover_path = os.path.join(LIBRARY_FOLDER, book['coverFilename'])
             if os.path.exists(cover_path):
                 try:
                    os.remove(cover_path)
                    print(f"DEBUG: Deleted cover {cover_path}")
                 except Exception as e:
                    print(f"ERROR: Failed to delete cover {cover_path}: {e}")

        # Katalogdan sil
        catalog = [b for b in catalog if b['id'] != book_id]
        save_catalog(catalog)
        print(f"DEBUG: Catalog updated, book {book_id} removed")
        
        return jsonify({'success': True})
    except Exception as e:
        print(f"ERROR: Delete operation failed: {e}")
        return jsonify({'success': False, 'error': str(e)}), 500


@library_bp.route('/api/library/admin/list', methods=['GET'])
@require_admin
def admin_list_books():
    """Admin: Tüm kitapları listele (aktif olmayan dahil)"""
    try:
        catalog = load_catalog()
        # URL'leri işle
        base_url = request.url_root
        books = [_process_book_urls(b, base_url) for b in catalog]
        
        return jsonify({
            'success': True,
            'books': books,
            'total': len(books),
            'categories': CATEGORIES
        })
    except Exception as e:
        return jsonify({'error': str(e)}), 500
@library_bp.route('/api/library/admin/book/<book_id>/reviews/<int:user_id>', methods=['DELETE'])
@require_admin
def admin_delete_review(book_id, user_id):
    """Admin: Herhangi bir yorumu sil"""
    try:
        all_reviews = load_reviews()
        if book_id not in all_reviews:
            return jsonify({'error': 'Yorum bulunamadı'}), 404

        original_len = len(all_reviews[book_id])
        all_reviews[book_id] = [r for r in all_reviews[book_id] if r.get('userId') != user_id]
        
        if len(all_reviews[book_id]) == original_len:
            return jsonify({'error': 'Yorum bulunamadı'}), 404

        save_reviews(all_reviews)
        return jsonify({'success': True, 'message': 'Yorum silindi'})
    except Exception as e:
        current_app.logger.error(f"[LIBRARY-ADMIN] Delete review error: {e}")
        return jsonify({'error': 'Yorum silinemedi'}), 500


@library_bp.route('/api/library/admin/recommendations/<rec_id>', methods=['DELETE'])
@require_admin
def admin_delete_recommendation(rec_id):
    """Admin: Herhangi bir öneriyi sil"""
    try:
        recs = load_recommendations()
        original_len = len(recs)
        recs = [r for r in recs if r.get('id') != rec_id]
        
        if len(recs) == original_len:
            return jsonify({'error': 'Öneri bulunamadı'}), 404

        save_recommendations(recs)
        return jsonify({'success': True, 'message': 'Öneri silindi'})
    except Exception as e:
        current_app.logger.error(f"[LIBRARY-ADMIN] Delete recommendation error: {e}")
        return jsonify({'error': 'Öneri silinemedi'}), 500
@library_bp.route('/api/library/admin/recommendations/<rec_id>/notify', methods=['POST'])
@require_admin
def admin_notify_recommendation(rec_id):
    """Admin: Öneri yapan kullanıcıya kitap eklendi bildirimi gönder"""
    try:
        recs = load_recommendations()
        rec = next((r for r in recs if r.get('id') == rec_id), None)
        
        if not rec:
            return jsonify({'error': 'Öneri bulunamadı'}), 404
            
        user_id = rec.get('userId')
        if not user_id:
            return jsonify({'error': 'Öneriyi yapan kullanıcı bilgisi bulunamadı'}), 400
            
        title = "Kitap Öneriniz Eklendi! 📚"
        message = f"Önerdiğiniz '{rec['title']}' kitabı kütüphaneye eklenmiştir. Kütüphaneden aratarak bulabilirsiniz."
        
        result = send_push_notification(
            user_id=user_id,
            title=title,
            body=message,
            data={'type': 'library', 'bookTitle': rec['title']}
        )
        
        if result['success']:
            return jsonify({
                'success': True,
                'message': 'Kullanıcıya bildirim gönderildi',
                'details': result
            })
        else:
            return jsonify({
                'success': False,
                'error': result.get('message', 'Bildirim gönderilemedi')
            }), 200 # Hata olsa da 200 dönüyoruz ki UI'da gösterelim, ama success: false
            
    except Exception as e:
        current_app.logger.error(f"[LIBRARY] Notify recommendation error: {e}")
        return jsonify({'error': str(e)}), 500
