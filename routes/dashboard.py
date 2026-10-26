# -*- coding: utf-8 -*-
from flask import Blueprint, jsonify, request
from datetime import datetime, timedelta
import random
import os
import json
from backend.utils.hijri_calc import HijriConverter

dashboard_bp = Blueprint('dashboard', __name__, url_prefix='/api/dashboard')

@dashboard_bp.route('/content', methods=['GET'])
def get_dashboard_content():
    """Haftanın konusu, özel gün, günün sözü, günün ayeti (Tamamen JSON Tabanlı)"""
    
    base_uploads_dir = os.path.join(os.path.dirname(os.path.dirname(__file__)), 'uploads')
    content_file_path = os.path.join(base_uploads_dir, 'content', 'dashboard_content.json')
    
    try:
        with open(content_file_path, 'r', encoding='utf-8') as f:
            data = json.load(f)
    except Exception as e:
        data = {
            "weekly_topics": [{"title": "Hoşgeldiniz", "content": "İçerik yüklenemedi."}],
            "special_days": []
        }

    today = datetime.utcnow().date()
    today_str = today.strftime('%Y-%m-%d')
    daily_random = random.Random(today_str)

    # 1. Haftanın Konusu (Rastgele veya ilk)
    topics = data.get('weekly_topics', [])
    if topics:
        topic_data = daily_random.choice(topics)
    else:
        topic_data = {
            "title": {
                "tr": "Sabır ve Şükür", "en": "Patience and Gratitude", "ar": "الصبر والشكر", "fr": "Patience et Gratitude", "de": "Geduld und Dankbarkeit"
            },
            "content": {
                "tr": "Hayatın her anında sabır ve şükür...", "en": "Being patient...", "ar": "...", "fr": "...", "de": "..."
            }
        }

    # 2. Özel Gün (Takvim Motoru ile Senkronize)
    
    takvim_path = os.path.join(base_uploads_dir, 'takvim', 'calendar.json')
    takvim_data = {}
    if os.path.exists(takvim_path):
        with open(takvim_path, 'r', encoding='utf-8') as f:
            takvim_data = json.load(f)
            
    hy, hm, hd = HijriConverter.convert_gregorian_to_hijri(today.year, today.month, today.day)
    
    all_special_days = takvim_data.get('special_days', [])
    current_special_day = None
    
    # Bugünün özel bir gün olup olmadığını kontrol et
    for sd in all_special_days:
        if sd.get('type') == 'fixed':
            if sd.get('month') == hm and sd.get('day') == hd:
                current_special_day = sd
                break
        elif sd.get('type') == 'calculated' and sd.get('rule') == 'first_thursday':
            # Regaib Kandili vb. hesaplanan günler
            if sd.get('month') == hm and hd <= 7 and today.weekday() == 3: # Perşembe
                current_special_day = sd
                break

    special_day_data = None
    
    if current_special_day:
        sd_name_tr = current_special_day.get('names', {}).get('tr', '')
        
        # Look for this special day in our dashboard_content.json
        content_sd = next((sd for sd in data.get('special_days', []) if sd.get('name', {}).get('tr') == sd_name_tr), None)
        
        if content_sd:
            special_day_data = {
                "name": content_sd.get("name"),
                "date": today_str,
                "message": content_sd.get("message")
            }
            if "topic" in content_sd:
                topic_data = content_sd["topic"]
            if "quote" in content_sd:
                quote_data = content_sd["quote"]
            if "verse" in content_sd:
                verse_data = content_sd["verse"]
        else:
            special_day_data = {
                "name": current_special_day.get('names', {}),
                "date": today_str,
                "message": current_special_day.get('descriptions', {})
            }
    elif today.weekday() == 4: # Bugün Cuma mı? (0=Pazartesi, 4=Cuma)
        content_sd = next((sd for sd in data.get('special_days', []) if sd.get('name', {}).get('tr') == "Cuma Günü"), None)
        if content_sd:
            special_day_data = {
                "name": content_sd.get("name"),
                "date": today_str,
                "message": content_sd.get("message")
            }
            if "topic" in content_sd:
                topic_data = content_sd["topic"]
            if "quote" in content_sd:
                quote_data = content_sd["quote"]
            if "verse" in content_sd:
                verse_data = content_sd["verse"]
        else:
            special_day_data = {
                "name": {"tr": "Cuma Günü", "en": "Friday", "ar": "يوم الجمعة", "fr": "Vendredi", "de": "Freitag"},
                "date": today_str,
                "message": {"tr": "Cumanız mübarek olsun", "en": "Have a blessed Friday", "ar": "جمعة مباركة", "fr": "Bon vendredi", "de": "Einen gesegneten Freitag"}
            }
    else:
        # Ne özel gün ne de Cuma ise, gelecekteki ilk özel günü bul
        upcoming_sd = None
        for sd in all_special_days:
            sm = sd.get('month', 0)
            sd_day = sd.get('day', 0)
            if sm > hm or (sm == hm and sd_day > hd):
                upcoming_sd = sd
                break
        
        if not upcoming_sd and all_special_days:
            upcoming_sd = all_special_days[0] # Gelecek yılın ilki
            
        if upcoming_sd:
            # Yaklaşan özel günün miladi tarihini hesapla
            uy, um, ud = HijriConverter.convert_hijri_to_gregorian(hy if upcoming_sd.get('month', 0) >= hm else hy + 1, upcoming_sd.get('month', 1), upcoming_sd.get('day', 1))
            upcoming_date = f"{uy}-{um:02d}-{ud:02d}"
            
            special_day_data = {
                "name": upcoming_sd.get('names', {}),
                "date": upcoming_date,
                "message": upcoming_sd.get('descriptions', {})
            }
        else:
            # Fallback
            name_str = current_special_day.get("name", "") if current_special_day else ""
            msg_str = current_special_day.get("message", "") if current_special_day else ""
            
            special_day_data = {
                "name": {"tr": name_str or "İslamiyet", "en": name_str or "Islam", "ar": name_str or "الإسلام", "fr": name_str or "L'islam", "de": name_str or "Der Islam"},
                "date": today_str,
                "message": {"tr": msg_str or "Allah'ın rahmeti ve bereketi üzerinize olsun.", "en": msg_str or "May Allah's mercy and blessings be upon you.", "ar": msg_str or "رحمة الله وبركاته عليكم", "fr": msg_str or "Que la miséricorde d'Allah soit sur vous.", "de": msg_str or "Möge Allahs Barmherzigkeit mit euch sein."},
                "isSpecial": current_special_day is not None
            }

    # 3. Günün Sözü (Hadith Data klasöründen)
    quote_data = {"text": {"tr": "Söz bulunamadı.", "en": "Quote not found."}, "author": {"tr": "-", "en": "-"}}
    try:
        tr_hadith_text, ar_hadith_text = "", ""
        en_hadith_text = ""
        
        # Load TR/AR from Riyazus Salihin
        tr_hadith_file = os.path.join(base_uploads_dir, 'hadith_data', 'tr', 'riyazus_salihin.json')
        if os.path.exists(tr_hadith_file):
            with open(tr_hadith_file, 'r', encoding='utf-8') as f:
                hadiths = json.load(f)
                if hadiths:
                    random_hadith = daily_random.choice(hadiths)
                    tr_text = random_hadith.get('turkish', '').replace('<p>', '').replace('</p>', '').replace('<br>', '').replace('<strong>', '').replace('</strong>', '').strip()
                    ar_text = random_hadith.get('arabic', '').replace('<p>', '').replace('</p>', '').replace('<br>', '').replace('<strong>', '').replace('</strong>', '').strip()
                    tr_hadith_text = tr_text[:300] + '...' if len(tr_text) > 300 else tr_text
                    ar_hadith_text = ar_text[:300] + '...' if len(ar_text) > 300 else ar_text
                    
        # Load EN from Nawawi
        en_hadith_file = os.path.join(base_uploads_dir, 'hadith_data', 'en', 'nawawi.json')
        if os.path.exists(en_hadith_file):
            with open(en_hadith_file, 'r', encoding='utf-8') as f:
                nawawi = json.load(f)
                if 'hadiths' in nawawi and nawawi['hadiths']:
                    rh_en = daily_random.choice(nawawi['hadiths'])
                    en_text = rh_en.get('text', '').strip()
                    en_hadith_text = en_text[:300] + '...' if len(en_text) > 300 else en_text
                    
        quote_data = {
            "text": {
                "tr": tr_hadith_text or "Söz bulunamadı.",
                "ar": ar_hadith_text or "لم يتم العثور على اقتباس",
                "en": en_hadith_text or "Quote not found.",
                "de": en_hadith_text or "Zitat nicht gefunden.",
                "fr": en_hadith_text or "Citation introuvable."
            },
            "author": {
                "tr": "Riyâzu's Sâlihîn",
                "ar": "رياض الصالحين",
                "en": "An-Nawawi",
                "de": "An-Nawawi",
                "fr": "An-Nawawi"
            }
        }
    except Exception as e:
        pass

    # 4. Günün Ayeti (Quran Data klasöründen)
    verse_data = {
        "surah": 1, 
        "verse": 1, 
        "text": {
            "tr": "Rahmân ve Rahîm olan Allah'ın adıyla.",
            "en": "In the name of Allah, the Entirely Merciful, the Especially Merciful.",
            "ar": "بِسْمِ ٱللَّهِ ٱلرَّحْمَٰنِ ٱلرَّحِيمِ",
            "de": "Im Namen Allahs, des Allerbarmers, des Barmherzigen.",
            "fr": "Au nom d'Allah, le Tout Miséricordieux, le Très Miséricordieux."
        }
    }
    try:
        quran_dir_tr = os.path.join(base_uploads_dir, 'quran_data', 'tr', 'diyanet', 'text')
        quran_dir_en = os.path.join(base_uploads_dir, 'quran_data', 'en', 'sahih', 'text')
        quran_dir_ar = os.path.join(base_uploads_dir, 'quran_data', 'ar', 'quran-uthmani', 'text')
        quran_dir_fr = os.path.join(base_uploads_dir, 'quran_data', 'fr', 'hamidullah', 'text')
        quran_dir_de = os.path.join(base_uploads_dir, 'quran_data', 'de', 'bubenheim', 'text')
        
        if os.path.exists(quran_dir_tr):
            random_surah = daily_random.randint(1, 114)
            tr_file = os.path.join(quran_dir_tr, f"{random_surah}.json")
            en_file = os.path.join(quran_dir_en, f"{random_surah}.json")
            ar_file = os.path.join(quran_dir_ar, f"{random_surah}.json")
            fr_file = os.path.join(quran_dir_fr, f"{random_surah}.json")
            de_file = os.path.join(quran_dir_de, f"{random_surah}.json")
            
            if os.path.exists(tr_file):
                with open(tr_file, 'r', encoding='utf-8') as f:
                    surah_info = json.load(f)
                    ayahs = surah_info.get('ayahs', [])
                    if ayahs:
                        random_ayah = daily_random.choice(ayahs)
                        verse_no = random_ayah.get('numberInSurah', 1)
                        
                        tr_text = random_ayah.get('text', '')
                        en_text, ar_text, fr_text, de_text = tr_text, tr_text, tr_text, tr_text # fallbacks
                        
                        # Load EN Ayah
                        if os.path.exists(en_file):
                            with open(en_file, 'r', encoding='utf-8') as ef:
                                en_ayahs = json.load(ef).get('ayahs', [])
                                if verse_no - 1 < len(en_ayahs):
                                    en_text = en_ayahs[verse_no - 1].get('text', tr_text)
                        
                        # Load AR Ayah
                        if os.path.exists(ar_file):
                            with open(ar_file, 'r', encoding='utf-8') as af:
                                ar_ayahs = json.load(af).get('ayahs', [])
                                if verse_no - 1 < len(ar_ayahs):
                                    ar_text = ar_ayahs[verse_no - 1].get('text', tr_text)
                                    
                        # Load FR Ayah
                        if os.path.exists(fr_file):
                            with open(fr_file, 'r', encoding='utf-8') as frf:
                                fr_ayahs = json.load(frf).get('ayahs', [])
                                if verse_no - 1 < len(fr_ayahs):
                                    fr_text = fr_ayahs[verse_no - 1].get('text', tr_text)
                                    
                        # Load DE Ayah
                        if os.path.exists(de_file):
                            with open(de_file, 'r', encoding='utf-8') as defile:
                                de_ayahs = json.load(defile).get('ayahs', [])
                                if verse_no - 1 < len(de_ayahs):
                                    de_text = de_ayahs[verse_no - 1].get('text', tr_text)

                        verse_data = {
                            "surah": random_surah,
                            "verse": verse_no,
                            "text": {
                                "tr": tr_text,
                                "en": en_text,
                                "ar": ar_text,
                                "fr": fr_text,
                                "de": de_text
                            }
                        }
    except Exception as e:
        pass

    response_data = {}
    req_type = request.args.get('type')
    req_lang = request.args.get('lang')

    if not req_type or req_type == 'weekly_topic':
        response_data['weekly_topic'] = topic_data
    if not req_type or req_type == 'special_day':
        response_data['special_day'] = special_day_data
    if not req_type or req_type == 'quote_of_the_day':
        response_data['quote_of_the_day'] = quote_data
    if not req_type or req_type == 'verse_of_the_day':
        response_data['verse_of_the_day'] = verse_data

    # Helper function to recursively filter lang
    def filter_lang(obj, lang):
        if isinstance(obj, dict):
            # Check if this dict looks like a multilingual object
            if "tr" in obj and "en" in obj:
                return obj.get(lang, obj.get('en', obj.get('tr')))
            return {k: filter_lang(v, lang) for k, v in obj.items()}
        elif isinstance(obj, list):
            return [filter_lang(item, lang) for item in obj]
        return obj

    if req_lang:
        response_data = filter_lang(response_data, req_lang)

    return jsonify({
        "status": "success",
        "data": response_data
    })
