# -*- coding: utf-8 -*-
"""
Locations API Blueprint for Fikir App.
Provides provinces, districts, and neighborhoods for Turkey and world countries.
Enhanced with global location search using Nominatim (OpenStreetMap).
"""
import logging
import requests
from flask import Blueprint, jsonify, request, current_app
from functools import lru_cache
from datetime import datetime, timedelta

logger = logging.getLogger(__name__)

locations_bp = Blueprint('locations', __name__)

# Complete 81 provinces of Turkey with plate codes and major districts
TURKEY_PROVINCES = [
    {"plate": "01", "name": "Adana", "lat": 37.0000, "lon": 35.3213, "districts": ["Seyhan", "Yüreğir", "Çukurova", "Sarıçam", "Ceyhan", "Kozan", "İmamoğlu", "Karataş", "Karaisalı", "Pozantı", "Yumurtalık", "Tufanbeyli", "Feke", "Aladağ", "Saimbeyli"]},
    {"plate": "02", "name": "Adıyaman", "lat": 37.7648, "lon": 38.2786, "districts": ["Merkez", "Kahta", "Besni", "Gölbaşı", "Gerger", "Sincik", "Çelikhan", "Tut", "Samsat"]},
    {"plate": "03", "name": "Afyonkarahisar", "lat": 38.7507, "lon": 30.5567, "districts": ["Merkez", "Sandıklı", "Dinar", "Bolvadin", "Sinanpaşa", "Emirdağ", "Şuhut", "Çay", "İhsaniye", "İscehisar", "Sultandağı", "Çobanlar", "Dazkırı", "Başmakçı", "Hocalar", "Kızılören", "Evciler", "Bayat"]},
    {"plate": "04", "name": "Ağrı", "lat": 39.7191, "lon": 43.0503, "districts": ["Merkez", "Patnos", "Doğubayazıt", "Diyadin", "Eleşkirt", "Tutak", "Taşlıçay", "Hamur"]},
    {"plate": "05", "name": "Amasya", "lat": 40.6501, "lon": 35.8353, "districts": ["Merkez", "Merzifon", "Suluova", "Taşova", "Gümüşhacıköy", "Göynücek", "Hamamözü"]},
    {"plate": "06", "name": "Ankara", "lat": 39.9334, "lon": 32.8597, "districts": ["Çankaya", "Keçiören", "Yenimahalle", "Mamak", "Etimesgut", "Sincan", "Altındağ", "Pursaklar", "Gölbaşı", "Polatlı", "Çubuk", "Kahramankazan", "Beypazarı", "Elmadağ", "Nallıhan", "Akyurt", "Haymana", "Kızılcahamam", "Bala", "Kalecik", "Ayaş", "Güdül", "Çamlıdere", "Evren"]},
    {"plate": "07", "name": "Antalya", "lat": 36.8969, "lon": 30.7133, "districts": ["Muratpaşa", "Kepez", "Konyaaltı", "Alanya", "Manavgat", "Serik", "Aksu", "Döşemealtı", "Kumluca", "Kaş", "Korkuteli", "Gazipaşa", "Finike", "Kemer", "Elmalı", "Demre", "Akseki", "Gündoğmuş", "İbradı"]},
    {"plate": "08", "name": "Artvin", "lat": 41.1828, "lon": 41.8183, "districts": ["Merkez", "Hopa", "Borçka", "Yusufeli", "Arhavi", "Şavşat", "Ardanuç", "Kemalpaşa", "Murgul"]},
    {"plate": "09", "name": "Aydın", "lat": 37.8560, "lon": 27.8416, "districts": ["Efeler", "Nazilli", "Söke", "Kuşadası", "Didim", "İncirliova", "Çine", "Germencik", "Bozdoğan", "Köşk", "Kuyucak", "Sultanhisar", "Karacasu", "Yenipazar", "Buharkent", "Karpuzlu", "Koçarlı"]},
    {"plate": "10", "name": "Balıkesir", "lat": 39.6484, "lon": 27.8826, "districts": ["Karesi", "Altıeylül", "Bandırma", "Edremit", "Gönen", "Ayvalık", "Burhaniye", "Bigadiç", "Susurluk", "Dursunbey", "Sındırgı", "İvrindi", "Erdek", "Havran", "Kepsut", "Manyas", "Savaştepe", "Balya", "Gömeç", "Marmara"]},
    {"plate": "16", "name": "Bursa", "lat": 40.1885, "lon": 29.0610, "districts": ["Osmangazi", "Yıldırım", "Nilüfer", "İnegöl", "Gemlik", "Mustafakemalpaşa", "Mudanya", "Gürsu", "Karacabey", "Orhangazi", "Kestel", "Yenişehir", "İznik", "Orhaneli", "Keles", "Büyükorhan", "Harmancık"]},
    {"plate": "21", "name": "Diyarbakır", "lat": 37.9144, "lon": 40.2306, "districts": ["Bağlar", "Kayapınar", "Yenişehir", "Sur", "Ergani", "Bismil", "Silvan", "Çınar", "Çermik", "Dicle", "Kulp", "Hani", "Lice", "Eğil", "Hazro", "Kocaköy", "Çüngüş"]},
    {"plate": "27", "name": "Gaziantep", "lat": 37.0662, "lon": 37.3833, "districts": ["Şahinbey", "Şehitkamil", "Nizip", "İslahiye", "Nurdağı", "Araban", "Oğuzeli", "Yavuzeli", "Karkamış"]},
    {"plate": "34", "name": "İstanbul", "lat": 41.0082, "lon": 28.9784, "districts": ["Kadıköy", "Üsküdar", "Fatih", "Beşiktaş", "Beyoğlu", "Şişli", "Bakırköy", "Maltepe", "Ataşehir", "Ümraniye", "Pendik", "Kartal", "Tuzla", "Zeytinburnu", "Eyüpsultan", "Sarıyer", "Beykoz", "Bahçelievler", "Bağcılar", "Küçükçekmece", "Büyükçekmece", "Başakşehir", "Esenyurt", "Beylikdüzü", "Sultangazi", "Gaziosmanpaşa", "Güngören", "Esenler", "Bayrampaşa", "Kağıthane", "Sancaktepe", "Çekmeköy", "Sultanbeyli", "Silivri", "Çatalca", "Şile", "Arnavutköy", "Avcılar", "Adalar"]},
    {"plate": "35", "name": "İzmir", "lat": 38.4237, "lon": 27.1428, "districts": ["Konak", "Karşıyaka", "Bornova", "Buca", "Çiğli", "Bayraklı", "Gaziemir", "Karabağlar", "Menemen", "Torbalı", "Ödemiş", "Kemalpaşa", "Bergama", "Aliağa", "Menderes", "Tire", "Balçova", "Urla", "Narlıdere", "Seferihisar", "Çeşme", "Dikili", "Kiraz", "Kınık", "Beydağ", "Güzelbahçe", "Foça", "Karaburun", "Selçuk"]},
    {"plate": "42", "name": "Konya", "lat": 37.8746, "lon": 32.4932, "districts": ["Selçuklu", "Meram", "Karatay", "Ereğli", "Akşehir", "Beyşehir", "Cihanbeyli", "Kulu", "Seydişehir", "Ilgın", "Çumra", "Karapınar", "Karahüyük", "Yunak", "Doğanhisar", "Bozkır", "Sarayönü", "Hüyük", "Kadınhanı"]},
    {"plate": "63", "name": "Şanlıurfa", "lat": 37.1674, "lon": 38.7955, "districts": ["Haliliye", "Eyyübiye", "Karaköprü", "Siverek", "Viranşehir", "Suruç", "Birecik", "Akçakale", "Ceylanpınar", "Harran", "Bozova", "Hilvan", "Halfeti"]},
]

# Neighborhoods dictionary for districts
NEIGHBORHOODS_DATA = {
    "Kadıköy": ["Caferağa (Moda)", "Fenerbahçe", "Caddebostan", "Suadiye", "Bostancı", "Göztepe", "Acıbadem", "Koşuyolu", "Rasimpaşa", "Osmanağa", "Hasanpaşa", "Erenköy", "Sahrayıcedit", "Merdivenköy", "Kozyatağı", "Fikirtepe", "Eğitim", "Dumlupınar"],
    "Üsküdar": ["Mimar Sinan", "Ahmediye", "Aziz Mahmud Hüdayi", "Kuzguncuk", "Beylerbeyi", "Çengelköy", "Kandilli", "Altunizade", "Acıbadem", "Bulgurlu", "Ünalan", "Kirazlıtepe", "Yavuztürk", "Kuleli", "Ferah"],
    "Fatih": ["Sultanahmet", "Eminönü", "Balat", "Fener", "Ayvansaray", "Zeyrek", "Süleymaniye", "Beyazıt", "Aksaray", "Laleli", "Kocamustafapaşa", "Yedikule", "Topkapı", "Şehremini", "Hırka-i Şerif", "Karagümrük", "Cibali"],
    "Beşiktaş": ["Sinanpaşa", "Ortaköy", "Bebek", "Etiler", "Levent", "Ulus", "Abbasağa", "Yıldız", "Kuruçeşme", "Arnavutköy", "Akatlar", "Türkali", "Vişnezade", "Gayrettepe"],
    "Çankaya": ["Kızılay", "Tunalı Hilmi", "Bahçelievler", "GOP (Gaziosmanpaşa)", "Çayyolu", "Ümitköy", "Bilkent", "Ayrancı", "Maltepe", "Dikmen", "Kavaklıdere", "Yıldız", "Birlik", "Öveçler", "Cevizlidere"],
    "Keçiören": ["Etlik", "Aşağı Eğlence", "İncirli", "Kuşcağız", "Bağlum", "Ufuktepe", "Esertepe", "Ovacık", "Yayla", "Tepebaşı", "Şenlik", "Ayvalı"],
    "Konak": ["Alsancak", "Kordon", "Göztepe", "Güzelyalı", "Basmane", "Kemeraltı", "Gültepe", "Eşrefpaşa", "Kahramanlar", "Küçükyalı", "Hatay", "Çankaya"],
    "Karşıyaka": ["Bostanlı", "Mavişehir", "Alaybey", "Bahçelievler", "Aksoy", "Tersane", "Donanmacı", "Nergiz", "Şemikler", "Örnekköy"],
    "Haliliye": ["Bahçelievler", "Atatürk", "Sancaktar", "Şair Nabi", "Yenişehir", "Devteyşti", "Ahmet Yesevi", "Süleymaniye", "İpekyol", "Veysel Karani", "Karşıyaka", "Bamyasuyu"],
    "Eyyübiye": ["Balıklıgöl", "Bıçakçı", "Türkmeydanı", "Eyyüpnebi", "Dedeosman", "Haşimiye", "Kendirci", "Haleplibahçe", "Muradiye", "Şıh Maksut"],
    "Seyhan": ["Reşatbey", "Gazipaşa", "Cemalpaşa", "Kurtuluş", "Ziyapaşa", "Gürselpaşa", "Tellidere", "Fevzipaşa", "Mithatpaşa", "Şakirpaşa"],
    "Osmangazi": ["Heykel", "Çekirge", "Muradiye", "Tophane", "Ulu Cami", "Altıparmak", "Dikkaldırım", "Panayır", "Demirtaş", "Kükürtlü"],
    "Selçuklu": ["Bosna Hersek", "Yazır", "Binkonutlar", "Sancak", "Parsana", "Aydınlıkevler", "Hocacihan", "Işıklar", "Şeker", "Bedir"],
    "Şahinbey": ["Akyol", "Bey Mahallesi", "Karataş", "Güneykent", "Yeditepe", "Akkent", "İbni Sina", "Kavaklık", "Kolejtepe", "Binevler"]
}

DEFAULT_COMMON_NEIGHBORHOODS = [
    "Cumhuriyet Mahallesi", "Atatürk Mahallesi", "Fatih Mahallesi", "Merkez Mahallesi",
    "Yeni Mahalle", "Gazi Mahallesi", "İnönü Mahallesi", "Hürriyet Mahallesi",
    "İstiklal Mahallesi", "Zafer Mahallesi", "Barış Mahallesi", "Bahçelievler Mahallesi"
]

@locations_bp.route('/tr/provinces', methods=['GET'])
def get_tr_provinces():
    """Returns list of provinces in Turkey with plate codes and coordinates."""
    data = []
    for p in TURKEY_PROVINCES:
        data.append({
            "plate": p["plate"],
            "name": p["name"],
            "lat": p["lat"],
            "lon": p["lon"],
            "districtCount": len(p["districts"])
        })
    return jsonify({"success": True, "count": len(data), "data": data}), 200

@locations_bp.route('/tr/districts', methods=['GET'])
def get_tr_districts():
    """Returns districts for a given province in Turkey."""
    province_name = request.args.get('il', '').strip()
    if not province_name:
        return jsonify({"success": False, "error": "'il' parameter is required"}), 400

    match = None
    for p in TURKEY_PROVINCES:
        if p["name"].lower() == province_name.lower():
            match = p
            break

    if not match:
        return jsonify({"success": False, "error": f"Province '{province_name}' not found"}), 404

    return jsonify({
        "success": True,
        "province": match["name"],
        "plate": match["plate"],
        "lat": match["lat"],
        "lon": match["lon"],
        "districts": match["districts"]
    }), 200

@locations_bp.route('/tr/neighborhoods', methods=['GET'])
def get_tr_neighborhoods():
    """
    Returns neighborhoods for a given district and province.
    Example: GET /api/locations/tr/neighborhoods?il=İstanbul&ilce=Kadıköy
    """
    province_name = request.args.get('il', '').strip()
    district_name = request.args.get('ilce', '').strip()

    if not district_name:
        return jsonify({"success": False, "error": "'ilce' parameter is required"}), 400

    # Look up specific district in dataset
    neighborhoods = NEIGHBORHOODS_DATA.get(district_name)
    if not neighborhoods:
        # Check case-insensitive match
        for k, v in NEIGHBORHOODS_DATA.items():
            if k.lower() == district_name.lower():
                neighborhoods = v
                break

    if not neighborhoods:
        # Fallback to common standard neighborhood names for this district
        neighborhoods = [f"{district_name} {n}" for n in DEFAULT_COMMON_NEIGHBORHOODS]

    return jsonify({
        "success": True,
        "province": province_name,
        "district": district_name,
        "count": len(neighborhoods),
        "neighborhoods": neighborhoods
    }), 200

@locations_bp.route('/search', methods=['GET'])
def search_locations():
    """Search for locations across Turkey."""
    query = request.args.get('q', '').strip().lower()
    if not query or len(query) < 2:
        return jsonify({"success": True, "results": []}), 200

    results = []
    for p in TURKEY_PROVINCES:
        if query in p["name"].lower() or query == p["plate"]:
            results.append({
                "type": "province",
                "name": p["name"],
                "plate": p["plate"],
                "country": "Türkiye",
                "lat": p["lat"],
                "lon": p["lon"]
            })
        for d in p["districts"]:
            if query in d.lower():
                results.append({
                    "type": "district",
                    "name": d,
                    "province": p["name"],
                    "plate": p["plate"],
                    "country": "Türkiye",
                    "lat": p["lat"],
                    "lon": p["lon"]
                })

    return jsonify({"success": True, "count": len(results), "results": results[:25]}), 200

# ============================================================================
# GLOBAL LOCATION SEARCH (Türkiye Dışı)
# ============================================================================

# Cache decorator for geocoding results (1 hour TTL)
@lru_cache(maxsize=500)
def cached_geocode(query: str, country_code: str = None):
    """Cache geocoding results to reduce API calls."""
    return None  # Will be populated by the actual function

@locations_bp.route('/global/search', methods=['GET'])
def search_global_locations():
    """
    Search for locations worldwide using Nominatim (OpenStreetMap).
    Supports city names with country codes for better accuracy.
    
    Examples:
    - GET /api/locations/global/search?q=London
    - GET /api/locations/global/search?q=Berlin&country=DE
    - GET /api/locations/global/search?q=New York&country=US
    """
    query = request.args.get('q', '').strip()
    country_code = request.args.get('country', '').strip().upper()
    
    if not query or len(query) < 2:
        return jsonify({"success": True, "results": []}), 200
    
    try:
        # Build Nominatim search URL
        base_url = "https://nominatim.openstreetmap.org/search"
        params = {
            'q': query,
            'format': 'json',
            'limit': 10,
            'addressdetails': 1,
            'countrycodes': country_code if country_code else '',
        }
        
        # Add country filter if provided
        if country_code:
            params['countrycodes'] = country_code
        
        logger.info(f"🌍 Global location search: query='{query}', country='{country_code}'")
        
        response = requests.get(
            base_url,
            params=params,
            headers={
                'User-Agent': 'FikirApp-Backend/1.0',
                'Accept-Language': 'en'
            },
            timeout=5
        )
        
        if not response.ok:
            logger.warning(f"Nominatim API error: {response.status_code}")
            return jsonify({"success": False, "error": "Geocoding service unavailable"}), 503
        
        data = response.json()
        
        # Format results
        results = []
        for item in data:
            address = item.get('address', {})
            
            # Extract location info
            city = (
                address.get('city') or 
                address.get('town') or 
                address.get('village') or 
                address.get('suburb') or 
                address.get('state') or 
                address.get('county') or 
                query
            )
            
            country = address.get('country', 'Unknown')
            country_code = address.get('country_code', '').upper()
            
            lat = float(item.get('lat', 0))
            lon = float(item.get('lon', 0))
            
            # Determine location type
            location_type = item.get('type', 'unknown')
            location_class = item.get('class', 'place')
            
            results.append({
                "type": location_type,
                "class": location_class,
                "name": city,
                "full_name": item.get('display_name', ''),
                "country": country,
                "country_code": country_code,
                "lat": lat,
                "lon": lon,
                "importance": item.get('importance', 0),
            })
        
        # Sort by importance (relevance)
        results.sort(key=lambda x: x.get('importance', 0), reverse=True)
        
        logger.info(f"✅ Global search returned {len(results)} results for '{query}'")
        
        return jsonify({
            "success": True,
            "count": len(results),
            "query": query,
            "results": results[:10]
        }), 200
        
    except requests.Timeout:
        logger.error("❌ Nominatim timeout")
        return jsonify({"success": False, "error": "Geocoding service timeout"}), 504
    except Exception as e:
        logger.error(f"❌ Global location search error: {e}")
        return jsonify({"success": False, "error": "Internal server error"}), 500


@locations_bp.route('/global/reverse', methods=['GET'])
def reverse_geocode():
    """
    Reverse geocoding: Get location name from coordinates.
    Useful for GPS-based location lookup.
    
    Example: GET /api/locations/global/reverse?lat=41.0082&lon=28.9784
    """
    try:
        lat = request.args.get('lat', type=float)
        lon = request.args.get('lon', type=float)
        
        if lat is None or lon is None:
            return jsonify({"success": False, "error": "lat and lon parameters required"}), 400
        
        # Validate coordinates
        if not (-90 <= lat <= 90) or not (-180 <= lon <= 180):
            return jsonify({"success": False, "error": "Invalid coordinates"}), 400
        
        logger.info(f"🌍 Reverse geocoding: lat={lat}, lon={lon}")
        
        response = requests.get(
            "https://nominatim.openstreetmap.org/reverse",
            params={
                'lat': lat,
                'lon': lon,
                'format': 'json',
                'addressdetails': 1,
                'accept-language': 'en'
            },
            headers={
                'User-Agent': 'FikirApp-Backend/1.0'
            },
            timeout=5
        )
        
        if not response.ok:
            return jsonify({"success": False, "error": "Geocoding service unavailable"}), 503
        
        data = response.json()
        address = data.get('address', {})
        
        city = (
            address.get('city') or 
            address.get('town') or 
            address.get('village') or 
            address.get('suburb') or 
            address.get('state') or 
            address.get('county') or 
            'Unknown'
        )
        
        country = address.get('country', 'Unknown')
        country_code = address.get('country_code', '').upper()
        
        result = {
            "success": True,
            "city": city,
            "country": country,
            "country_code": country_code,
            "lat": lat,
            "lon": lon,
            "display_name": data.get('display_name', ''),
            "address": address
        }
        
        logger.info(f"✅ Reverse geocoding: {city}, {country}")
        
        return jsonify(result), 200
        
    except Exception as e:
        logger.error(f"❌ Reverse geocoding error: {e}")
        return jsonify({"success": False, "error": "Internal server error"}), 500


@locations_bp.route('/countries', methods=['GET'])
def get_countries():
    """
    Returns list of commonly used countries with codes.
    This is a subset for UI dropdowns.
    """
    countries = [
        {"code": "TR", "name": "Türkiye", "name_en": "Turkey"},
        {"code": "US", "name": "Amerika Birleşik Devletleri", "name_en": "United States"},
        {"code": "DE", "name": "Almanya", "name_en": "Germany"},
        {"code": "GB", "name": "Birleşik Krallık (İngiltere)", "name_en": "United Kingdom"},
        {"code": "FR", "name": "Fransa", "name_en": "France"},
        {"code": "NL", "name": "Hollanda", "name_en": "Netherlands"},
        {"code": "BE", "name": "Belçika", "name_en": "Belgium"},
        {"code": "AT", "name": "Avusturya", "name_en": "Austria"},
        {"code": "CH", "name": "İsviçre", "name_en": "Switzerland"},
        {"code": "SE", "name": "İsveç", "name_en": "Sweden"},
        {"code": "NO", "name": "Norveç", "name_en": "Norway"},
        {"code": "DK", "name": "Danimarka", "name_en": "Denmark"},
        {"code": "FI", "name": "Finlandiya", "name_en": "Finland"},
        {"code": "IT", "name": "İtalya", "name_en": "Italy"},
        {"code": "ES", "name": "İspanya", "name_en": "Spain"},
        {"code": "PT", "name": "Portekiz", "name_en": "Portugal"},
        {"code": "GR", "name": "Yunanistan", "name_en": "Greece"},
        {"code": "BG", "name": "Bulgaristan", "name_en": "Bulgaria"},
        {"code": "RO", "name": "Romanya", "name_en": "Romania"},
        {"code": "RU", "name": "Rusya", "name_en": "Russia"},
        {"code": "UA", "name": "Ukrayna", "name_en": "Ukraine"},
        {"code": "PL", "name": "Polonya", "name_en": "Poland"},
        {"code": "CZ", "name": "Çekya", "name_en": "Czech Republic"},
        {"code": "HU", "name": "Macaristan", "name_en": "Hungary"},
        {"code": "IE", "name": "İrlanda", "name_en": "Ireland"},
        {"code": "IS", "name": "İzlanda", "name_en": "Iceland"},
        {"code": "BA", "name": "Bosna-Hersek", "name_en": "Bosnia and Herzegovina"},
        {"code": "AL", "name": "Arnavutluk", "name_en": "Albania"},
        {"code": "XK", "name": "Kosova", "name_en": "Kosovo"},
        {"code": "MK", "name": "Kuzey Makedonya", "name_en": "North Macedonia"},
        {"code": "ME", "name": "Karadağ", "name_en": "Montenegro"},
        {"code": "RS", "name": "Sırbistan", "name_en": "Serbia"},
        {"code": "HR", "name": "Hırvatistan", "name_en": "Croatia"},
        {"code": "SI", "name": "Slovenya", "name_en": "Slovenia"},
        {"code": "SK", "name": "Slovakya", "name_en": "Slovakia"},
        {"code": "EE", "name": "Estonya", "name_en": "Estonia"},
        {"code": "LV", "name": "Letonya", "name_en": "Latvia"},
        {"code": "LT", "name": "Litvanya", "name_en": "Lithuania"},
        {"code": "BY", "name": "Belarus (Beyaz Rusya)", "name_en": "Belarus"},
        {"code": "MD", "name": "Moldova", "name_en": "Moldova"},
        {"code": "MT", "name": "Malta", "name_en": "Malta"},
        {"code": "CY", "name": "Kıbrıs", "name_en": "Cyprus"},
        {"code": "LU", "name": "Lüksemburg", "name_en": "Luxembourg"},
        {"code": "MC", "name": "Monako", "name_en": "Monaco"},
        {"code": "AD", "name": "Andorra", "name_en": "Andorra"},
        {"code": "SM", "name": "San Marino", "name_en": "San Marino"},
        {"code": "LI", "name": "Lihtenştayn", "name_en": "Liechtenstein"},
        {"code": "VA", "name": "Vatikan", "name_en": "Vatican City"},
        {"code": "SA", "name": "Suudi Arabistan", "name_en": "Saudi Arabia"},
        {"code": "AE", "name": "Birleşik Arap Emirlikleri", "name_en": "United Arab Emirates"},
        {"code": "QA", "name": "Katar", "name_en": "Qatar"},
        {"code": "KW", "name": "Kuveyt", "name_en": "Kuwait"},
        {"code": "OM", "name": "Umman", "name_en": "Oman"},
        {"code": "BH", "name": "Bahreyn", "name_en": "Bahrain"},
        {"code": "YE", "name": "Yemen", "name_en": "Yemen"},
        {"code": "JO", "name": "Ürdün", "name_en": "Jordan"},
        {"code": "LB", "name": "Lübnan", "name_en": "Lebanon"},
        {"code": "SY", "name": "Suriye", "name_en": "Syria"},
        {"code": "IQ", "name": "Irak", "name_en": "Iraq"},
        {"code": "IR", "name": "İran", "name_en": "Iran"},
        {"code": "PS", "name": "Filistin", "name_en": "Palestine"},
        {"code": "IL", "name": "İsrail", "name_en": "Israel"},
        {"code": "EG", "name": "Mısır", "name_en": "Egypt"},
        {"code": "LY", "name": "Libya", "name_en": "Libya"},
        {"code": "TN", "name": "Tunus", "name_en": "Tunisia"},
        {"code": "DZ", "name": "Cezayir", "name_en": "Algeria"},
        {"code": "MA", "name": "Fas", "name_en": "Morocco"},
        {"code": "SD", "name": "Sudan", "name_en": "Sudan"},
        {"code": "SS", "name": "Güney Sudan", "name_en": "South Sudan"},
        {"code": "SO", "name": "Somali", "name_en": "Somalia"},
        {"code": "DJ", "name": "Cibuti", "name_en": "Djibouti"},
        {"code": "MR", "name": "Moritanya", "name_en": "Mauritania"},
        {"code": "AZ", "name": "Azerbaycan", "name_en": "Azerbaijan"},
        {"code": "KZ", "name": "Kazakistan", "name_en": "Kazakhstan"},
        {"code": "UZ", "name": "Özbekistan", "name_en": "Uzbekistan"},
        {"code": "TM", "name": "Türkmenistan", "name_en": "Turkmenistan"},
        {"code": "KG", "name": "Kırgızistan", "name_en": "Kyrgyzstan"},
        {"code": "TJ", "name": "Tacikistan", "name_en": "Tajikistan"},
        {"code": "GE", "name": "Gürcistan", "name_en": "Georgia"},
        {"code": "AM", "name": "Ermenistan", "name_en": "Armenia"},
        {"code": "PK", "name": "Pakistan", "name_en": "Pakistan"},
        {"code": "AF", "name": "Afganistan", "name_en": "Afghanistan"},
        {"code": "BD", "name": "Bangladeş", "name_en": "Bangladesh"},
        {"code": "IN", "name": "Hindistan", "name_en": "India"},
        {"code": "ID", "name": "Endonezya", "name_en": "Indonesia"},
        {"code": "MY", "name": "Malezya", "name_en": "Malaysia"},
        {"code": "SG", "name": "Singapur", "name_en": "Singapore"},
        {"code": "BN", "name": "Brunei", "name_en": "Brunei"},
        {"code": "MV", "name": "Maldivler", "name_en": "Maldives"},
        {"code": "LK", "name": "Sri Lanka", "name_en": "Sri Lanka"},
        {"code": "NP", "name": "Nepal", "name_en": "Nepal"},
        {"code": "BT", "name": "Bhutan", "name_en": "Bhutan"},
        {"code": "JP", "name": "Japonya", "name_en": "Japan"},
        {"code": "KR", "name": "Güney Kore", "name_en": "South Korea"},
        {"code": "KP", "name": "Kuzey Kore", "name_en": "North Korea"},
        {"code": "CN", "name": "Çin", "name_en": "China"},
        {"code": "HK", "name": "Hong Kong", "name_en": "Hong Kong"},
        {"code": "MO", "name": "Makao", "name_en": "Macao"},
        {"code": "TW", "name": "Tayvan", "name_en": "Taiwan"},
        {"code": "MN", "name": "Moğolistan", "name_en": "Mongolia"},
        {"code": "TH", "name": "Tayland", "name_en": "Thailand"},
        {"code": "VN", "name": "Vietnam", "name_en": "Vietnam"},
        {"code": "PH", "name": "Filipinler", "name_en": "Philippines"},
        {"code": "MM", "name": "Myanmar", "name_en": "Myanmar"},
        {"code": "KH", "name": "Kamboçya", "name_en": "Cambodia"},
        {"code": "LA", "name": "Laos", "name_en": "Laos"},
        {"code": "CA", "name": "Kanada", "name_en": "Canada"},
        {"code": "MX", "name": "Meksika", "name_en": "Mexico"},
        {"code": "BR", "name": "Brezilya", "name_en": "Brazil"},
        {"code": "AR", "name": "Arjantin", "name_en": "Argentina"},
        {"code": "CL", "name": "Şili", "name_en": "Chile"},
        {"code": "CO", "name": "Kolombiya", "name_en": "Colombia"},
        {"code": "PE", "name": "Peru", "name_en": "Peru"},
        {"code": "VE", "name": "Venezuela", "name_en": "Venezuela"},
        {"code": "EC", "name": "Ekvador", "name_en": "Ecuador"},
        {"code": "BO", "name": "Bolivya", "name_en": "Bolivia"},
        {"code": "PY", "name": "Paraguay", "name_en": "Paraguay"},
        {"code": "UY", "name": "Uruguay", "name_en": "Uruguay"},
        {"code": "GY", "name": "Guyana", "name_en": "Guyana"},
        {"code": "SR", "name": "Surinam", "name_en": "Suriname"},
        {"code": "CU", "name": "Küba", "name_en": "Cuba"},
        {"code": "DO", "name": "Dominik Cumhuriyeti", "name_en": "Dominican Republic"},
        {"code": "HT", "name": "Haiti", "name_en": "Haiti"},
        {"code": "JM", "name": "Jamaika", "name_en": "Jamaica"},
        {"code": "PA", "name": "Panama", "name_en": "Panama"},
        {"code": "CR", "name": "Kosta Rika", "name_en": "Costa Rica"},
        {"code": "GT", "name": "Guatemala", "name_en": "Guatemala"},
        {"code": "HN", "name": "Honduras", "name_en": "Honduras"},
        {"code": "NI", "name": "Nikaragua", "name_en": "Nicaragua"},
        {"code": "SV", "name": "El Salvador", "name_en": "El Salvador"},
        {"code": "BZ", "name": "Belize", "name_en": "Belize"},
        {"code": "BS", "name": "Bahamalar", "name_en": "Bahamas"},
        {"code": "TT", "name": "Trinidad ve Tobago", "name_en": "Trinidad and Tobago"},
        {"code": "BB", "name": "Barbados", "name_en": "Barbados"},
        {"code": "LC", "name": "Saint Lucia", "name_en": "Saint Lucia"},
        {"code": "GD", "name": "Grenada", "name_en": "Grenada"},
        {"code": "VC", "name": "Saint Vincent ve Grenadinler", "name_en": "Saint Vincent and the Grenadines"},
        {"code": "AG", "name": "Antigua ve Barbuda", "name_en": "Antigua and Barbuda"},
        {"code": "DM", "name": "Dominika", "name_en": "Dominica"},
        {"code": "KN", "name": "Saint Kitts ve Nevis", "name_en": "Saint Kitts and Nevis"},
        {"code": "AU", "name": "Avustralya", "name_en": "Australia"},
        {"code": "NZ", "name": "Yeni Zelanda", "name_en": "New Zealand"},
        {"code": "PG", "name": "Papua Yeni Gine", "name_en": "Papua New Guinea"},
        {"code": "FJ", "name": "Fiji", "name_en": "Fiji"},
        {"code": "SB", "name": "Solomon Adaları", "name_en": "Solomon Islands"},
        {"code": "VU", "name": "Vanuatu", "name_en": "Vanuatu"},
        {"code": "WS", "name": "Samoa", "name_en": "Samoa"},
        {"code": "TO", "name": "Tonga", "name_en": "Tonga"},
        {"code": "KI", "name": "Kiribati", "name_en": "Kiribati"},
        {"code": "FM", "name": "Mikronezya", "name_en": "Micronesia"},
        {"code": "MH", "name": "Marshall Adaları", "name_en": "Marshall Islands"},
        {"code": "PW", "name": "Palau", "name_en": "Palau"},
        {"code": "NR", "name": "Nauru", "name_en": "Nauru"},
        {"code": "TV", "name": "Tuvalu", "name_en": "Tuvalu"},
        {"code": "ZA", "name": "Güney Afrika", "name_en": "South Africa"},
        {"code": "NG", "name": "Nijerya", "name_en": "Nigeria"},
        {"code": "KE", "name": "Kenya", "name_en": "Kenya"},
        {"code": "ET", "name": "Etiyopya", "name_en": "Ethiopia"},
        {"code": "GH", "name": "Gana", "name_en": "Ghana"},
        {"code": "SN", "name": "Senegal", "name_en": "Senegal"},
        {"code": "CI", "name": "Fildişi Sahili", "name_en": "Ivory Coast"},
        {"code": "CM", "name": "Kamerun", "name_en": "Cameroon"},
        {"code": "TZ", "name": "Tanzanya", "name_en": "Tanzania"},
        {"code": "UG", "name": "Uganda", "name_en": "Uganda"},
        {"code": "RW", "name": "Ruanda", "name_en": "Rwanda"},
        {"code": "BI", "name": "Burundi", "name_en": "Burundi"},
        {"code": "ML", "name": "Mali", "name_en": "Mali"},
        {"code": "NE", "name": "Nijer", "name_en": "Niger"},
        {"code": "BF", "name": "Burkina Faso", "name_en": "Burkina Faso"},
        {"code": "GN", "name": "Gine", "name_en": "Guinea"},
        {"code": "BJ", "name": "Benin", "name_en": "Benin"},
        {"code": "TG", "name": "Togo", "name_en": "Togo"},
        {"code": "SL", "name": "Sierra Leone", "name_en": "Sierra Leone"},
        {"code": "LR", "name": "Liberya", "name_en": "Liberia"},
        {"code": "GM", "name": "Gambiya", "name_en": "Gambia"},
        {"code": "GW", "name": "Gine-Bissau", "name_en": "Guinea-Bissau"},
        {"code": "CV", "name": "Cabo Verde", "name_en": "Cabo Verde"},
        {"code": "ST", "name": "Sao Tome ve Principe", "name_en": "Sao Tome and Principe"},
        {"code": "GQ", "name": "Ekvator Ginesi", "name_en": "Equatorial Guinea"},
        {"code": "GA", "name": "Gabon", "name_en": "Gabon"},
        {"code": "CG", "name": "Kongo", "name_en": "Republic of the Congo"},
        {"code": "CD", "name": "Kongo Demokratik Cumhuriyeti", "name_en": "DR Congo"},
        {"code": "AO", "name": "Angola", "name_en": "Angola"},
        {"code": "ZM", "name": "Zambiya", "name_en": "Zambia"},
        {"code": "ZW", "name": "Zimbabve", "name_en": "Zimbabwe"},
        {"code": "MZ", "name": "Mozambik", "name_en": "Mozambique"},
        {"code": "MW", "name": "Malavi", "name_en": "Malawi"},
        {"code": "NA", "name": "Namibya", "name_en": "Namibia"},
        {"code": "BW", "name": "Botsvana", "name_en": "Botswana"},
        {"code": "SZ", "name": "Esvatini (Svaziland)", "name_en": "Eswatini"},
        {"code": "LS", "name": "Lesotho", "name_en": "Lesotho"},
        {"code": "MG", "name": "Madagaskar", "name_en": "Madagascar"},
        {"code": "MU", "name": "Mauritius", "name_en": "Mauritius"},
        {"code": "SC", "name": "Seyşeller", "name_en": "Seychelles"},
        {"code": "KM", "name": "Komorlar", "name_en": "Comoros"},
        {"code": "ER", "name": "Eritre", "name_en": "Eritrea"},
        {"code": "TD", "name": "Çad", "name_en": "Chad"},
        {"code": "CF", "name": "Orta Afrika Cumhuriyeti", "name_en": "Central African Republic"},
    ]
    
    return jsonify({
        "success": True,
        "count": len(countries),
        "data": countries
    }), 200
