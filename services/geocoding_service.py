# -*- coding: utf-8 -*-
"""
FİKİR Geocoding & Global Cities Service
- Reverse geocoding: Coordinates (lat, lon) -> Country, City, Country Code
- Global location search: Name -> Coordinates, Country, Timezone, Recommended Calculation Method
- Curated Islamic & World Metropolises directory
- In-memory thread-safe caching to minimize external API roundtrips
"""

import json
import logging
import threading
import time
import urllib.parse
import urllib.request
from typing import Dict, List, Optional, Any

logger = logging.getLogger(__name__)

# Method definitions from Aladhan / Fikir Prayer engine
METHOD_MAP = {
    1: "1 — University of Islamic Sciences, Karachi",
    2: "2 — Islamic Society of North America (ISNA)",
    3: "3 — Muslim World League (MWL)",
    4: "4 — Umm Al-Qura University, Makkah",
    5: "5 — Egyptian General Authority of Survey",
    7: "7 — Institute of Geophysics, University of Tehran",
    8: "8 — Gulf Region",
    9: "9 — Kuwait",
    10: "10 — Qatar",
    11: "11 — Majlis Ugama Islam Singapura",
    12: "12 — Union Organization Islamic de France",
    13: "13 — Diyanet İşleri Başkanlığı (Turkey)",
    14: "14 — Spiritual Administration of Muslims of Russia",
    15: "15 — Moonsighting Committee Worldwide",
}

# Country code -> Recommended prayer method ID
COUNTRY_METHOD_RECOMMENDATIONS = {
    'TR': 13, 'CY': 13, 'AZ': 13,
    'SA': 4,  'YE': 4,  'BH': 4,
    'EG': 5,  'LY': 5,  'SD': 5, 'SY': 5, 'JO': 5, 'LB': 5, 'PS': 5, 'IQ': 5,
    'US': 2,  'CA': 2,
    'PK': 1,  'IN': 1,  'BD': 1, 'AF': 1,
    'FR': 12, 'BE': 12, 'CH': 12,
    'RU': 14, 'KZ': 14, 'KG': 14, 'TJ': 14, 'UZ': 14,
    'SG': 11, 'MY': 11, 'ID': 11, 'BN': 11,
    'IR': 7,
    'KW': 9,
    'QA': 10,
    'AE': 8,  'OM': 8,
}

# Curated major Islamic and global cities
CURATED_CITIES_RAW = [
    {"name_tr": "Mekke", "name_en": "Makkah", "name_ar": "مكة المكرمة", "country_tr": "Suudi Arabistan", "country_en": "Saudi Arabia", "country_ar": "المملكة العربية السعودية", "country_code": "SA", "flag": "🇸🇦", "lat": 21.4225, "lon": 39.8262, "tz": "Asia/Riyadh", "method": 4},
    {"name_tr": "Medine", "name_en": "Madinah", "name_ar": "المدينة المنورة", "country_tr": "Suudi Arabistan", "country_en": "Saudi Arabia", "country_ar": "المملكة العربية السعودية", "country_code": "SA", "flag": "🇸🇦", "lat": 24.4672, "lon": 39.6111, "tz": "Asia/Riyadh", "method": 4},
    {"name_tr": "Kudüs", "name_en": "Jerusalem", "name_ar": "القدس الشريف", "country_tr": "Filistin", "country_en": "Palestine", "country_ar": "فلسطين", "country_code": "PS", "flag": "🇵🇸", "lat": 31.7767, "lon": 35.2345, "tz": "Asia/Jerusalem", "method": 4},
    {"name_tr": "İstanbul", "name_en": "Istanbul", "name_ar": "إسطنبول", "country_tr": "Türkiye", "country_en": "Turkey", "country_ar": "تركيا", "country_code": "TR", "flag": "🇹🇷", "lat": 41.0082, "lon": 28.9784, "tz": "Europe/Istanbul", "method": 13},
    {"name_tr": "Ankara", "name_en": "Ankara", "name_ar": "أنقرة", "country_tr": "Türkiye", "country_en": "Turkey", "country_ar": "تركيا", "country_code": "TR", "flag": "🇹🇷", "lat": 39.9334, "lon": 32.8597, "tz": "Europe/Istanbul", "method": 13},
    {"name_tr": "Kahire", "name_en": "Cairo", "name_ar": "القاهرة", "country_tr": "Mısır", "country_en": "Egypt", "country_ar": "مصر", "country_code": "EG", "flag": "🇪🇬", "lat": 30.0444, "lon": 31.2357, "tz": "Africa/Cairo", "method": 5},
    {"name_tr": "Riyad", "name_en": "Riyadh", "name_ar": "الرياض", "country_tr": "Suudi Arabistan", "country_en": "Saudi Arabia", "country_ar": "المملكة العربية السعودية", "country_code": "SA", "flag": "🇸🇦", "lat": 24.7136, "lon": 46.6753, "tz": "Asia/Riyadh", "method": 4},
    {"name_tr": "Dubai", "name_en": "Dubai", "name_ar": "دبي", "country_tr": "Birleşik Arap Emirlikleri", "country_en": "United Arab Emirates", "country_ar": "الإمارات العربية المتحدة", "country_code": "AE", "flag": "🇦🇪", "lat": 25.2048, "lon": 55.2708, "tz": "Asia/Dubai", "method": 8},
    {"name_tr": "Doha", "name_en": "Doha", "name_ar": "الدوحة", "country_tr": "Katar", "country_en": "Qatar", "country_ar": "قطر", "country_code": "QA", "flag": "🇶🇦", "lat": 25.2854, "lon": 51.5310, "tz": "Asia/Qatar", "method": 10},
    {"name_tr": "Kuveyt", "name_en": "Kuwait City", "name_ar": "الكويت", "country_tr": "Kuveyt", "country_en": "Kuwait", "country_ar": "الكويت", "country_code": "KW", "flag": "🇰🇼", "lat": 29.3759, "lon": 47.9774, "tz": "Asia/Kuwait", "method": 9},
    {"name_tr": "Bağdat", "name_en": "Baghdad", "name_ar": "بغداد", "country_tr": "Irak", "country_en": "Iraq", "country_ar": "العراق", "country_code": "IQ", "flag": "🇮🇶", "lat": 33.3152, "lon": 44.3661, "tz": "Asia/Baghdad", "method": 5},
    {"name_tr": "Şam", "name_en": "Damascus", "name_ar": "دمشق", "country_tr": "Suriye", "country_en": "Syria", "country_ar": "سوريا", "country_code": "SY", "flag": "🇸🇾", "lat": 33.5138, "lon": 36.2765, "tz": "Asia/Damascus", "method": 5},
    {"name_tr": "Amman", "name_en": "Amman", "name_ar": "عمان", "country_tr": "Ürdün", "country_en": "Jordan", "country_ar": "الأردن", "country_code": "JO", "flag": "🇯🇴", "lat": 31.9454, "lon": 35.9284, "tz": "Asia/Amman", "method": 5},
    {"name_tr": "Beyrut", "name_en": "Beirut", "name_ar": "بيروت", "country_tr": "Lübnan", "country_en": "Lebanon", "country_ar": "لبنان", "country_code": "LB", "flag": "🇱🇧", "lat": 33.8938, "lon": 35.5018, "tz": "Asia/Beirut", "method": 5},
    {"name_tr": "Tahran", "name_en": "Tehran", "name_ar": "طهران", "country_tr": "İran", "country_en": "Iran", "country_ar": "إيران", "country_code": "IR", "flag": "🇮🇷", "lat": 35.6892, "lon": 51.3890, "tz": "Asia/Tehran", "method": 7},
    {"name_tr": "Bakü", "name_en": "Baku", "name_ar": "باكو", "country_tr": "Azerbaycan", "country_en": "Azerbaijan", "country_ar": "أذربيجان", "country_code": "AZ", "flag": "🇦🇿", "lat": 40.4093, "lon": 49.8671, "tz": "Asia/Baku", "method": 13},
    {"name_tr": "Taşkent", "name_en": "Tashkent", "name_ar": "طشقند", "country_tr": "Özbekistan", "country_en": "Uzbekistan", "country_ar": "أوزبكستان", "country_code": "UZ", "flag": "🇺🇿", "lat": 41.2995, "lon": 69.2401, "tz": "Asia/Tashkent", "method": 14},
    {"name_tr": "Saraybosna", "name_en": "Sarajevo", "name_ar": "سراييفو", "country_tr": "Bosna-Hersek", "country_en": "Bosnia and Herzegovina", "country_ar": "البوسنة والهرسك", "country_code": "BA", "flag": "🇧🇦", "lat": 43.8563, "lon": 18.4131, "tz": "Europe/Sarajevo", "method": 13},
    {"name_tr": "Cakarta", "name_en": "Jakarta", "name_ar": "جاكرتا", "country_tr": "Endonezya", "country_en": "Indonesia", "country_ar": "إندونيسيا", "country_code": "ID", "flag": "🇮🇩", "lat": -6.2088, "lon": 106.8456, "tz": "Asia/Jakarta", "method": 11},
    {"name_tr": "Kuala Lumpur", "name_en": "Kuala Lumpur", "name_ar": "كوالالمبور", "country_tr": "Malezya", "country_en": "Malaysia", "country_ar": "ماليزيا", "country_code": "MY", "flag": "🇲🇾", "lat": 3.1390, "lon": 101.6869, "tz": "Asia/Kuala_Lumpur", "method": 11},
    {"name_tr": "İslamabad", "name_en": "Islamabad", "name_ar": "إسلام آباد", "country_tr": "Pakistan", "country_en": "Pakistan", "country_ar": "باكستان", "country_code": "PK", "flag": "🇵🇰", "lat": 33.6844, "lon": 73.0479, "tz": "Asia/Karachi", "method": 1},
    {"name_tr": "Karaçi", "name_en": "Karachi", "name_ar": "كراتشي", "country_tr": "Pakistan", "country_en": "Pakistan", "country_ar": "باكستان", "country_code": "PK", "flag": "🇵🇰", "lat": 24.8607, "lon": 67.0011, "tz": "Asia/Karachi", "method": 1},
    {"name_tr": "Londra", "name_en": "London", "name_ar": "لندن", "country_tr": "Birleşik Krallık", "country_en": "United Kingdom", "country_ar": "المملكة المتحدة", "country_code": "GB", "flag": "🇬🇧", "lat": 51.5074, "lon": -0.1278, "tz": "Europe/London", "method": 3},
    {"name_tr": "Paris", "name_en": "Paris", "name_ar": "باريس", "country_tr": "Fransa", "country_en": "France", "country_ar": "فرنسا", "country_code": "FR", "flag": "🇫🇷", "lat": 48.8566, "lon": 2.3522, "tz": "Europe/Paris", "method": 12},
    {"name_tr": "Berlin", "name_en": "Berlin", "name_ar": "برلين", "country_tr": "Almanya", "country_en": "Germany", "country_ar": "ألمانيا", "country_code": "DE", "flag": "🇩🇪", "lat": 52.5200, "lon": 13.4050, "tz": "Europe/Berlin", "method": 3},
    {"name_tr": "New York", "name_en": "New York", "name_ar": "نيويورك", "country_tr": "Amerika Birleşik Devletleri", "country_en": "United States", "country_ar": "الولايات المتحدة", "country_code": "US", "flag": "🇺🇸", "lat": 40.7128, "lon": -74.0060, "tz": "America/New_York", "method": 2},
    {"name_tr": "Toronto", "name_en": "Toronto", "name_ar": "تورونتو", "country_tr": "Kanada", "country_en": "Canada", "country_ar": "كندا", "country_code": "CA", "flag": "🇨🇦", "lat": 43.6532, "lon": -79.3832, "tz": "America/Toronto", "method": 2},
    {"name_tr": "Tokyo", "name_en": "Tokyo", "name_ar": "طوكيو", "country_tr": "Japonya", "country_en": "Japan", "country_ar": "اليابان", "country_code": "JP", "flag": "🇯🇵", "lat": 35.6762, "lon": 139.6503, "tz": "Asia/Tokyo", "method": 3},
    {"name_tr": "Moskova", "name_en": "Moscow", "name_ar": "موسكو", "country_tr": "Rusya", "country_en": "Russia", "country_ar": "روسيا", "country_code": "RU", "flag": "🇷🇺", "lat": 55.7558, "lon": 37.6173, "tz": "Europe/Moscow", "method": 14},
    {"name_tr": "Kazablanka", "name_en": "Casablanca", "name_ar": "الدار البيضاء", "country_tr": "Fas", "country_en": "Morocco", "country_ar": "المغرب", "country_code": "MA", "flag": "🇲🇦", "lat": 33.5731, "lon": -7.5898, "tz": "Africa/Casablanca", "method": 3},
    {"name_tr": "Tunus", "name_en": "Tunis", "name_ar": "تونس", "country_tr": "Tunus", "country_en": "Tunisia", "country_ar": "تونس", "country_code": "TN", "flag": "🇹🇳", "lat": 36.8065, "lon": 10.1815, "tz": "Africa/Tunis", "method": 3},
    {"name_tr": "Cezayir", "name_en": "Algiers", "name_ar": "الجزائر", "country_tr": "Cezayir", "country_en": "Algeria", "country_ar": "الجزائر", "country_code": "DZ", "flag": "🇩🇿", "lat": 36.7538, "lon": 3.0588, "tz": "Africa/Algiers", "method": 3},
]


def _country_code_to_flag(country_code: str) -> str:
    """ISO 3166-1 alpha-2 kodunu emoji bayrağa çevirir"""
    if not country_code or len(country_code) != 2:
        return "🌐"
    try:
        return "".join(chr(127397 + ord(c.upper())) for c in country_code)
    except Exception:
        return "🌐"


class GeocodingService:
    """Konum arama, küresel şehirler ve ters geocoding (koordinattan adres çıkarma) servisi"""

    _cache_lock = threading.Lock()
    _reverse_cache: Dict[str, Dict[str, Any]] = {}
    _search_cache: Dict[str, Dict[str, Any]] = {}

    @classmethod
    def get_recommended_method(cls, country_code: str) -> int:
        """Ülke koduna göre en uygun İslami namaz hesaplama metodunu döner"""
        code = (country_code or '').strip().upper()
        return COUNTRY_METHOD_RECOMMENDATIONS.get(code, 3) # Varsayılan: 3 (MWL)

    @classmethod
    def get_method_name(cls, method_id: int) -> str:
        return METHOD_MAP.get(method_id, f"{method_id} — Custom Method")

    @classmethod
    def reverse_geocode(cls, lat: float, lon: float, lang: str = 'tr') -> Dict[str, Any]:
        """
        Enlem ve boylam koordinatlarından ülke, şehir ve il/bölge adını tespit eder.
        
        Öncelikli Sağlayıcı: BigDataCloud Reverse Geocoding Client (Hızlı, anahtar gerektirmez)
        Yedek Sağlayıcı: OpenStreetMap Nominatim
        
        Returns:
            {
                "country": "Türkiye",
                "city": "İstanbul",
                "country_code": "TR",
                "flag": "🇹🇷",
                "latitude": 41.01,
                "longitude": 28.97,
                "recommended_method": 13,
                "recommended_method_name": "13 — Diyanet İşleri Başkanlığı (Turkey)",
                "source": "bigdatacloud" | "nominatim" | "cache" | "fallback"
            }
        """
        lang = (lang or 'tr').strip().lower()
        if lang not in ['tr', 'en', 'ar']:
            lang = 'tr'

        # Yaklaşık koordinat anahtarı (3 ondalık hane ~ 110 metre)
        cache_key = f"{round(lat, 3)}:{round(lon, 3)}:{lang}"
        with cls._cache_lock:
            cached = cls._reverse_cache.get(cache_key)
            if cached and time.time() - cached.get('_cached_at', 0) < 86400: # 24 saat
                return {k: v for k, v in cached.items() if not k.startswith('_')}

        # 1. Deneme: BigDataCloud Reverse Geocode API
        try:
            req_lang = 'ar' if lang == 'ar' else ('en' if lang == 'en' else 'tr')
            url = f"https://api.bigdatacloud.net/data/reverse-geocode-client?latitude={lat}&longitude={lon}&localityLanguage={req_lang}"
            req = urllib.request.Request(url, headers={'User-Agent': 'FikirIslamicApi/1.0'})
            with urllib.request.urlopen(req, timeout=4) as response:
                if response.status == 200:
                    data = json.loads(response.read().decode('utf-8'))
                    country = data.get('countryName') or ''
                    city = data.get('city') or data.get('locality') or data.get('principalSubdivision') or ''
                    country_code = (data.get('countryCode') or '').upper()

                    if country or city:
                        method_id = cls.get_recommended_method(country_code)
                        is_ocean = any(w in (city or '').lower() for w in ['okyanus', 'ocean', 'deniz', 'sea']) or not country
                        default_country = "Uluslararası Sular" if lang == 'tr' else ("المياه الدولية" if lang == 'ar' else "International Waters")
                        resolved_country = country or (default_country if is_ocean else ("Bilinmeyen Ülke" if lang == 'tr' else "Unknown Country"))
                        res = {
                            "country": resolved_country,
                            "city": city or resolved_country,
                            "country_code": country_code,
                            "flag": _country_code_to_flag(country_code) if country_code else ("🌊" if is_ocean else "🌐"),
                            "flag_url": f"https://flagcdn.com/w40/{country_code.lower()}.png" if country_code and len(country_code) == 2 else "",
                            "latitude": lat,
                            "longitude": lon,
                            "recommended_method": method_id,
                            "recommended_method_name": cls.get_method_name(method_id),
                            "source": "bigdatacloud"
                        }
                        with cls._cache_lock:
                            cls._reverse_cache[cache_key] = {**res, '_cached_at': time.time()}
                        return res
        except Exception as e:
            logger.debug(f"BigDataCloud reverse geocode error: {e}")

        # 2. Deneme: Nominatim OpenStreetMap
        try:
            nom_lang = 'ar' if lang == 'ar' else ('en' if lang == 'en' else 'tr')
            url = f"https://nominatim.openstreetmap.org/reverse?lat={lat}&lon={lon}&format=json&accept-language={nom_lang}"
            req = urllib.request.Request(url, headers={'User-Agent': 'FikirIslamicApi/1.0 (contact: info@fikirogrencitoplulugu.org.tr)'})
            with urllib.request.urlopen(req, timeout=4) as response:
                if response.status == 200:
                    data = json.loads(response.read().decode('utf-8'))
                    addr = data.get('address', {})
                    country = addr.get('country') or ''
                    city = addr.get('city') or addr.get('town') or addr.get('state') or addr.get('county') or ''
                    country_code = (addr.get('country_code') or '').upper()

                    if country or city:
                        method_id = cls.get_recommended_method(country_code)
                        is_ocean = any(w in (city or '').lower() for w in ['okyanus', 'ocean', 'deniz', 'sea']) or not country
                        default_country = "Uluslararası Sular" if lang == 'tr' else ("المياه الدولية" if lang == 'ar' else "International Waters")
                        resolved_country = country or (default_country if is_ocean else ("Bilinmeyen Ülke" if lang == 'tr' else "Unknown Country"))
                        res = {
                            "country": resolved_country,
                            "city": city or resolved_country,
                            "country_code": country_code,
                            "flag": _country_code_to_flag(country_code) if country_code else ("🌊" if is_ocean else "🌐"),
                            "flag_url": f"https://flagcdn.com/w40/{country_code.lower()}.png" if country_code and len(country_code) == 2 else "",
                            "latitude": lat,
                            "longitude": lon,
                            "recommended_method": method_id,
                            "recommended_method_name": cls.get_method_name(method_id),
                            "source": "nominatim"
                        }
                        with cls._cache_lock:
                            cls._reverse_cache[cache_key] = {**res, '_cached_at': time.time()}
                        return res
        except Exception as e:
            logger.debug(f"Nominatim reverse geocode error: {e}")

        # Fallback (Açık deniz veya servis erişilemezse)
        method_id = 3
        fallback_res = {
            "country": "Uluslararası Sular" if lang == 'tr' else ("المياه الدولية" if lang == 'ar' else "International Waters"),
            "city": f"Koordinat ({lat:.2f}, {lon:.2f})",
            "country_code": "",
            "flag": "🌊",
            "flag_url": "",
            "latitude": lat,
            "longitude": lon,
            "recommended_method": method_id,
            "recommended_method_name": cls.get_method_name(method_id),
            "source": "fallback"
        }
        return fallback_res

    @classmethod
    def _load_world_cities(cls) -> List[Dict[str, Any]]:
        """backend/data/world_cities.json dosyasını yükler, yoksa CURATED_CITIES_RAW kullanır"""
        import os
        try:
            curr_dir = os.path.dirname(os.path.abspath(__file__))
            backend_root = os.path.dirname(curr_dir)
            json_path = os.path.join(backend_root, 'data', 'world_cities.json')
            if os.path.exists(json_path):
                with open(json_path, 'r', encoding='utf-8') as f:
                    data = json.load(f)
                    if isinstance(data, list) and len(data) > 0:
                        return data
        except Exception as e:
            logger.debug(f"Error loading world_cities.json: {e}")
        return CURATED_CITIES_RAW

    @classmethod
    def get_curated_cities(cls, lang: str = 'tr') -> List[Dict[str, Any]]:
        """Küratörlüğü yapılmış dünya ve İslam merkezlerini döner (260+ şehir)"""
        lang = (lang or 'tr').strip().lower()
        items = []
        raw_list = cls._load_world_cities()
        for c in raw_list:
            name = c.get(f'name_{lang}') or c.get('name_tr') or c.get('name_en')
            country = c.get(f'country_{lang}') or c.get('country_tr') or c.get('country_en')
            method_id = c.get('method', 3)
            cc = c.get('country_code', '')
            items.append({
                "name": name,
                "country": country,
                "country_code": cc,
                "flag": c.get('flag') or _country_code_to_flag(cc),
                "flag_url": f"https://flagcdn.com/w40/{cc.lower()}.png" if cc and len(cc) == 2 else "",
                "latitude": c.get('lat'),
                "longitude": c.get('lon'),
                "timezone": c.get('tz') or '',
                "region": c.get('region') or '',
                "recommended_method": method_id,
                "recommended_method_name": cls.get_method_name(method_id)
            })
        return items

    @classmethod
    def _search_nominatim(cls, query: str, lang: str = 'tr') -> List[Dict[str, Any]]:
        """OpenStreetMap Nominatim üzerinden köy, mahalle, ilçe ve küresel adres araması yapar."""
        results = []
        try:
            encoded_query = urllib.parse.quote(query)
            api_lang = lang if lang in ['tr', 'en', 'ar', 'ru', 'fr'] else 'tr'
            url = f"https://nominatim.openstreetmap.org/search?q={encoded_query}&format=json&limit=10&addressdetails=1&accept-language={api_lang}"
            req = urllib.request.Request(url, headers={
                'User-Agent': 'FikirIslamicApi/1.0 (contact: info@fikirogrencitoplulugu.org.tr)'
            })
            with urllib.request.urlopen(req, timeout=5) as response:
                if response.status == 200:
                    data = json.loads(response.read().decode('utf-8'))
                    for item in data:
                        addr = item.get('address', {})
                        village = addr.get('village') or addr.get('suburb') or addr.get('neighbourhood') or addr.get('hamlet')
                        town = addr.get('town') or addr.get('county') or addr.get('district') or addr.get('city_district')
                        city = addr.get('city') or addr.get('municipality')
                        province = addr.get('province') or addr.get('state')
                        country = addr.get('country') or ''
                        country_code = (addr.get('country_code') or '').upper()

                        if village:
                            if town and town.lower() != village.lower():
                                display_name = f"{village}, {town}"
                            elif province:
                                display_name = f"{village}, {province}"
                            else:
                                display_name = village
                        elif town:
                            if province and province.lower() != town.lower():
                                display_name = f"{town}, {province}"
                            else:
                                display_name = town
                        elif city:
                            display_name = city
                        else:
                            display_name = item.get('name') or (item.get('display_name', '').split(',')[0])

                        method_id = cls.get_recommended_method(country_code)
                        try:
                            lat_val = float(item.get('lat', 0))
                            lon_val = float(item.get('lon', 0))
                        except (ValueError, TypeError):
                            continue

                        results.append({
                            "id": item.get('place_id'),
                            "name": display_name,
                            "country": country,
                            "country_code": country_code,
                            "flag": _country_code_to_flag(country_code),
                            "flag_url": f"https://flagcdn.com/w40/{country_code.lower()}.png" if country_code and len(country_code) == 2 else "",
                            "latitude": lat_val,
                            "longitude": lon_val,
                            "timezone": "",
                            "admin1": province or '',
                            "recommended_method": method_id,
                            "recommended_method_name": cls.get_method_name(method_id)
                        })
        except Exception as e:
            logger.debug(f"Nominatim search error for '{query}': {e}")
        return results

    @classmethod
    def _search_open_meteo(cls, query: str, lang: str = 'tr') -> List[Dict[str, Any]]:
        """Open-Meteo Geocoding motoru üzerinden şehir araması yapar."""
        results = []
        try:
            encoded_query = urllib.parse.quote(query)
            api_lang = lang if lang in ['tr', 'en', 'ar', 'ru', 'fr'] else 'tr'
            url = f"https://geocoding-api.open-meteo.com/v1/search?name={encoded_query}&count=15&language={api_lang}&format=json"
            req = urllib.request.Request(url, headers={'User-Agent': 'FikirIslamicApi/1.0'})
            with urllib.request.urlopen(req, timeout=5) as response:
                if response.status == 200:
                    data = json.loads(response.read().decode('utf-8'))
                    raw_results = data.get('results', [])
                    for item in raw_results:
                        country_code = (item.get('country_code') or '').upper()
                        method_id = cls.get_recommended_method(country_code)
                        results.append({
                            "id": item.get('id'),
                            "name": item.get('name'),
                            "country": item.get('country') or '',
                            "country_code": country_code,
                            "flag": _country_code_to_flag(country_code),
                            "flag_url": f"https://flagcdn.com/w40/{country_code.lower()}.png" if country_code and len(country_code) == 2 else "",
                            "latitude": item.get('latitude'),
                            "longitude": item.get('longitude'),
                            "timezone": item.get('timezone') or '',
                            "admin1": item.get('admin1') or '',
                            "recommended_method": method_id,
                            "recommended_method_name": cls.get_method_name(method_id)
                        })
        except Exception as e:
            logger.debug(f"Open-Meteo location search error for '{query}': {e}")
        return results

    @classmethod
    def search_locations(cls, query: str, lang: str = 'tr', limit: int = 300) -> List[Dict[str, Any]]:
        """
        Dünya genelinde şehir, ilçe, belde ve köy araması yapar.
        - Nominatim OpenStreetMap (Türkiye köyleri ve mahalleleri dahil detaylı harita)
        - Open-Meteo canlı dünya metropolleri geocoding motoru
        - Kademeli arama (Örn: 'ağrı taşlıçay samanyolu' -> bulunamazsa ilçe/il bazlı fallback)
        """
        q = (query or '').strip()
        if not q:
            return cls.get_curated_cities(lang=lang)[:limit]

        lang = (lang or 'tr').strip().lower()
        if lang not in ['tr', 'en', 'ar', 'ru', 'fr']:
            lang = 'tr'

        cache_key = f"{q.lower()}:{lang}:{limit}"
        with cls._cache_lock:
            cached = cls._search_cache.get(cache_key)
            if cached and time.time() - cached.get('_cached_at', 0) < 7200: # 2 saat
                return cached.get('results', [])

        # 1. Yerel zengin dünya veritabanında ara
        local_matches = [
            c for c in cls.get_curated_cities(lang=lang)
            if q.lower() in c['name'].lower() or q.lower() in c['country'].lower() or q.lower() == c.get('country_code', '').lower()
        ]

        # 2. Nominatim canlı arama (Köy, mahalle ve detaylı yerleşimleri kapsar)
        nom_results = cls._search_nominatim(q, lang=lang)

        # 3. Open-Meteo canlı arama
        meteo_results = cls._search_open_meteo(q, lang=lang)

        # 4. Kademeli Fallback (Eğer çok kelimeli bir arama yapıldıysa ve sonuç yoksa)
        fallback_results = []
        if not nom_results and not meteo_results and not local_matches:
            tokens = q.split()
            if len(tokens) >= 2:
                # Örn: 'ağrı taşlıçay samanyolu' için 'samanyolu' bulunamazsa 'ağrı taşlıçay' ara
                broader_q = " ".join(tokens[:-1])
                sub_nom = cls._search_nominatim(broader_q, lang=lang)
                if not sub_nom:
                    sub_nom = cls._search_open_meteo(broader_q, lang=lang)
                
                for item in sub_nom:
                    fallback_item = dict(item)
                    fallback_item["name"] = f"{fallback_item['name']} (En Yakın İlçe/Merkez)"
                    fallback_results.append(fallback_item)

                # Hala sonuç yoksa ilk kelimeyi (genelde il adı) dene
                if not fallback_results and len(tokens) >= 3:
                    top_q = tokens[0]
                    top_nom = cls._search_nominatim(top_q, lang=lang) or cls._search_open_meteo(top_q, lang=lang)
                    for item in top_nom:
                        fallback_item = dict(item)
                        fallback_item["name"] = f"{fallback_item['name']} (İl Merkezi)"
                        fallback_results.append(fallback_item)

        # Birleştir ve koordinatlara göre tekrarları ayıkla
        combined = []
        seen_coords = set()

        for c in nom_results + local_matches + meteo_results + fallback_results:
            coord_key = (round(c['latitude'], 2), round(c['longitude'], 2))
            if coord_key not in seen_coords:
                seen_coords.add(coord_key)
                combined.append(c)

        with cls._cache_lock:
            cls._search_cache[cache_key] = {'results': combined[:limit], '_cached_at': time.time()}

        return combined[:limit]
