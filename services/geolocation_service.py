# -*- coding: utf-8 -*-
"""
Geolocation Service - IP adresinden konum bilgisi al (Geliştirilmiş)

Birden fazla sağlayıcı ile çapraz doğrulama yaparak
ISP merkez adresi yerine gerçek kullanıcı konumunu tespit eder.

Sağlayıcılar:
  1. ip-api.com (ücretsiz, 45 req/dk, district desteği)
  2. ipwhois.app (ücretsiz, anahtar gerektirmez, Türkiye'de iyi doğruluk)
  3. ipinfo.io  (ücretsiz tier)

Strateji:
  - İlk sağlayıcı sonuç döndürürse ikinci sağlayıcı ile çapraz doğrula.
  - Şehirler farklıysa ve birisi ISP adıyla örtüşüyorsa diğerini tercih et.
  - Her iki sonuç aynıysa doğrudan kabul et.
"""

import logging
import os
import requests
from typing import Dict, Optional, List
from datetime import datetime, timedelta
import json
from pathlib import Path

logger = logging.getLogger(__name__)

# Basit in-memory cache (production'da Redis kullanılmalı)
GEOLOCATION_CACHE = {}
CACHE_DURATION = timedelta(hours=24)

# Türkiye'deki ISP merkezlerinin bulunduğu şehirler
# Bu şehirler ISP kayıt adresi olarak sıkça döner ama kullanıcının gerçek şehri olmayabilir
KNOWN_ISP_HUB_CITIES = {
    'diyarbakır', 'diyarbakir', 'ankara', 'istanbul', 'izmir',
    'mersin', 'adana', 'kocaeli', 'antalya',
}

# Bilinen ISP anahtar kelimeleri
ISP_KEYWORDS = [
    'telekom', 'vodafone', 'turkcell', 'superonline', 'türk telekom',
    'turk telekom', 'ttnet', 'millenicom', 'kablonet', 'turknet',
    'doruk', 'netspeed', 'pttnet', 'borusan', 'as', 'inc', 'llc', 'co.',
    'iletişim', 'iletisim', 'telekomünikasyon', 'telekomunikasyon',
]


class GeolocationService:
    """IP'den konum bilgisi çıkar — Çapraz doğrulama ile"""
    
    @staticmethod
    def get_location_from_ip(ip_address: str) -> Optional[Dict]:
        """
        IP adresinden konum bilgisi al (çapraz doğrulamalı).
        
        Strateji:
        1. Cache kontrol et
        2. ip-api.com'dan al (district dahil)
        3. ipwhois.app ile çapraz doğrula
        4. Sonuçları karşılaştır, en doğru olanı seç
        
        Returns:
            {
                'country': 'Türkiye',
                'country_code': 'TR',
                'city': 'Elazığ',
                'district': 'Merkez',
                'region': 'Elazığ',
                'latitude': 38.6748,
                'longitude': 39.2225,
                'timezone': 'Europe/Istanbul',
                'isp': 'Türk Telekom',
                'is_vpn': False,
                'is_proxy': False,
                'is_mobile': False,
                'location_source': 'ip',
                'source': 'ip-api.com+ipwhois.app',
            }
        """
        
        # 0.0.0.0 veya localhost ise skip
        if ip_address in ['0.0.0.0', 'localhost', '127.0.0.1', '::1']:
            return GeolocationService._get_default_location()
        
        # Cache'i kontrol et
        cached = GeolocationService._get_cached_location(ip_address)
        if cached:
            logger.debug(f"✅ Geolocation cache hit: {ip_address} -> {cached.get('city')}")
            return cached
        
        # ===== ÇAPRAZ DOĞRULAMALI KONUM TESPİTİ =====
        results: List[Dict] = []
        
        # 1. ip-api.com (district dahil genişletilmiş alanlar)
        result_ip_api = GeolocationService._query_ip_api(ip_address)
        if result_ip_api:
            results.append(result_ip_api)
        
        # 2. ipwhois.app (Türkiye'de genelde daha iyi sonuç verir)
        result_ipwhois = GeolocationService._query_ipwhois(ip_address)
        if result_ipwhois:
            results.append(result_ipwhois)
        
        # 3. Hiçbiri başarısızsa ipinfo.io dene
        if not results:
            result_ipinfo = GeolocationService._query_ipinfo(ip_address)
            if result_ipinfo:
                results.append(result_ipinfo)
        
        # ===== SONUÇLARI BİRLEŞTİR VE EN DOĞRUSUNU SEÇ =====
        if not results:
            logger.warning(f"⚠️ Geolocation başarısız: {ip_address} — hiçbir sağlayıcıdan sonuç alınamadı")
            return None
        
        # Tek sonuç varsa onu kullan
        if len(results) == 1:
            location = results[0]
        else:
            # Çapraz doğrulama
            location = GeolocationService._cross_validate(results, ip_address)
        
        # Cache'e kaydet
        GeolocationService._cache_location(ip_address, location)
        logger.info(f"✅ Geolocation: {ip_address} -> {location.get('city')}, {location.get('country')} "
                     f"[kaynak: {location.get('source', '?')}]")
        return location
    
    # ==================================================================
    # SAĞLAYICI SORGU FONKSİYONLARI
    # ==================================================================
    
    @staticmethod
    def _query_ip_api(ip_address: str) -> Optional[Dict]:
        """
        ip-api.com'dan konum al (45 req/dk - ücretsiz tier).
        Genişletilmiş alanlar: district, proxy, mobile, hosting.
        """
        try:
            fields = 'status,message,country,countryCode,region,regionName,city,district,zip,lat,lon,timezone,isp,org,as,proxy,hosting,mobile,query'
            url = f"http://ip-api.com/json/{ip_address}?fields={fields}&lang=tr"
            
            response = requests.get(url, timeout=5)
            response.raise_for_status()
            data = response.json()
            
            if data.get('status') == 'success':
                return {
                    'country': data.get('country', 'Unknown'),
                    'country_code': data.get('countryCode'),
                    'city': data.get('city', 'Unknown'),
                    'district': data.get('district', ''),
                    'region': data.get('regionName', ''),
                    'latitude': data.get('lat'),
                    'longitude': data.get('lon'),
                    'timezone': data.get('timezone'),
                    'isp': data.get('isp'),
                    'org': data.get('org', ''),
                    'is_vpn': data.get('proxy', False) or data.get('hosting', False),
                    'is_proxy': data.get('proxy', False),
                    'is_mobile': data.get('mobile', False),
                    'location_source': 'ip',
                    'source': 'ip-api.com',
                }
            
            return None
            
        except requests.Timeout:
            logger.warning(f"⏱️ ip-api.com timeout: {ip_address}")
            return None
        except Exception as e:
            logger.warning(f"⚠️ ip-api.com hata: {e}")
            return None
    
    @staticmethod
    def _query_ipwhois(ip_address: str) -> Optional[Dict]:
        """
        ipwhois.app'den konum al (ücretsiz, anahtar gerektirmez).
        Türkiye'deki IP'ler için genelde ip-api'den daha doğru sonuç verir.
        """
        try:
            url = f"https://ipwhois.app/json/{ip_address}?lang=tr"
            
            response = requests.get(url, timeout=5)
            response.raise_for_status()
            data = response.json()
            
            if data.get('success') is True or data.get('country'):
                return {
                    'country': data.get('country', 'Unknown'),
                    'country_code': data.get('country_code'),
                    'city': data.get('city', 'Unknown'),
                    'district': data.get('district', '') or data.get('region', ''),
                    'region': data.get('region', ''),
                    'latitude': data.get('latitude'),
                    'longitude': data.get('longitude'),
                    'timezone': data.get('timezone'),
                    'isp': data.get('isp'),
                    'org': data.get('org', ''),
                    'is_vpn': data.get('security', {}).get('vpn', False) if isinstance(data.get('security'), dict) else False,
                    'is_proxy': data.get('security', {}).get('proxy', False) if isinstance(data.get('security'), dict) else False,
                    'is_mobile': False,
                    'location_source': 'ip',
                    'source': 'ipwhois.app',
                }
            
            return None
            
        except requests.Timeout:
            logger.warning(f"⏱️ ipwhois.app timeout: {ip_address}")
            return None
        except Exception as e:
            logger.warning(f"⚠️ ipwhois.app hata: {e}")
            return None
    
    @staticmethod
    def _query_ipinfo(ip_address: str) -> Optional[Dict]:
        """ipinfo.io'dan konum al (free tier - yedek sağlayıcı)"""
        try:
            url = f"https://ipinfo.io/{ip_address}/json"
            
            response = requests.get(url, timeout=5)
            response.raise_for_status()
            data = response.json()
            
            if 'country' in data:
                loc_parts = data.get('loc', '0,0').split(',')
                return {
                    'country': GeolocationService._get_country_name(data.get('country')),
                    'country_code': data.get('country'),
                    'city': data.get('city', 'Unknown'),
                    'district': '',
                    'region': data.get('region', ''),
                    'latitude': float(loc_parts[0]) if len(loc_parts) > 0 else None,
                    'longitude': float(loc_parts[1]) if len(loc_parts) > 1 else None,
                    'timezone': data.get('timezone'),
                    'isp': data.get('org', '').replace('AS', ''),
                    'org': data.get('org', ''),
                    'is_vpn': False,
                    'is_proxy': False,
                    'is_mobile': False,
                    'location_source': 'ip',
                    'source': 'ipinfo.io',
                }
            
            return None
            
        except requests.Timeout:
            logger.warning(f"⏱️ ipinfo.io timeout: {ip_address}")
            return None
        except Exception as e:
            logger.warning(f"⚠️ ipinfo.io hata: {e}")
            return None
    
    # ==================================================================
    # ÇAPRAZ DOĞRULAMA
    # ==================================================================
    
    @staticmethod
    def _cross_validate(results: List[Dict], ip_address: str) -> Dict:
        """
        Birden fazla sağlayıcının sonuçlarını karşılaştır.
        ISP merkez adresini tespit edip gerçek konumu seç.
        
        Kurallar:
        1. Her iki sağlayıcı aynı şehri döndürüyorsa → güvenle kabul et
        2. Farklı şehirler geliyorsa:
           a. Bir şehir ISP adıyla örtüşüyorsa → diğerini tercih et
           b. Bir şehir bilinen ISP hub şehirlerinden biriyse → diğerini tercih et
           c. Aksi halde ipwhois sonucunu tercih et (Türkiye için genelde daha doğru)
        """
        if len(results) < 2:
            return results[0]
        
        primary = results[0]   # ip-api.com
        secondary = results[1]  # ipwhois.app
        
        city_a = (primary.get('city') or '').strip().lower()
        city_b = (secondary.get('city') or '').strip().lower()
        isp_a = (primary.get('isp') or '').strip().lower()
        isp_b = (secondary.get('isp') or '').strip().lower()
        
        # 1. Aynı şehir → güvenle kabul et (primary'yi al, district bilgisi daha zengin)
        if city_a and city_b and city_a == city_b:
            # İki sonucu birleştir: district bilgisini en iyisini al
            merged = primary.copy()
            if not merged.get('district') and secondary.get('district'):
                merged['district'] = secondary['district']
            merged['source'] = f"{primary.get('source')}+{secondary.get('source')}"
            logger.debug(f"✅ Çapraz doğrulama: {ip_address} → Her iki sağlayıcı da '{city_a}' dedi")
            return merged
        
        # 2. Farklı şehirler → ISP hub tespiti yap
        a_looks_like_isp = GeolocationService._is_isp_hub_city(city_a, isp_a)
        b_looks_like_isp = GeolocationService._is_isp_hub_city(city_b, isp_b)
        
        if a_looks_like_isp and not b_looks_like_isp:
            # A, ISP hub şehri; B gerçek konum
            logger.info(f"🔍 Çapraz doğrulama: {ip_address} → '{city_a}' ISP hub gibi görünüyor, "
                        f"'{city_b}' tercih ediliyor [{secondary.get('source')}]")
            secondary['source'] = f"{secondary.get('source')} (çapraz doğrulanmış, {primary.get('source')} reddedildi)"
            return secondary
        
        if b_looks_like_isp and not a_looks_like_isp:
            # B, ISP hub şehri; A gerçek konum
            logger.info(f"🔍 Çapraz doğrulama: {ip_address} → '{city_b}' ISP hub gibi görünüyor, "
                        f"'{city_a}' tercih ediliyor [{primary.get('source')}]")
            primary['source'] = f"{primary.get('source')} (çapraz doğrulanmış, {secondary.get('source')} reddedildi)"
            return primary
        
        # 3. Her ikisi de ISP hub'a benzemiyor veya her ikisi de benziyor
        #    → Region/koordinat karşılaştırması yap
        lat_a, lon_a = primary.get('latitude'), primary.get('longitude')
        lat_b, lon_b = secondary.get('latitude'), secondary.get('longitude')
        
        if lat_a and lon_a and lat_b and lon_b:
            # İki konum arasındaki yaklaşık mesafe (km)
            distance = GeolocationService._approx_distance(lat_a, lon_a, lat_b, lon_b)
            if distance < 50:
                # 50 km'den yakın → muhtemelen aynı şehrin farklı isimleri
                logger.debug(f"🔍 Çapraz doğrulama: {ip_address} → Şehirler farklı ({city_a} vs {city_b}) "
                            f"ama {distance:.0f}km yakın, primary tercih ediliyor")
                primary['source'] = f"{primary.get('source')}+{secondary.get('source')} (~{distance:.0f}km)"
                return primary
        
        # 4. Varsayılan: ipwhois.app Türkiye'de genelde daha doğru
        logger.info(f"🔍 Çapraz doğrulama: {ip_address} → Şehirler farklı ({city_a} vs {city_b}), "
                    f"ipwhois tercih ediliyor")
        secondary['source'] = f"{secondary.get('source')} (tercih edildi vs {primary.get('source')})"
        return secondary
    
    @staticmethod
    def _is_isp_hub_city(city: str, isp: str) -> bool:
        """
        Verilen şehrin ISP merkez adresi olup olmadığını tespit et.
        
        Kontroller:
        1. Şehir bilinen ISP hub şehirlerinden biri mi?
        2. ISP adı şehir adını içeriyor mu? (ör: "Vodafone Diyarbakır Merkezi")
        3. Şehir adı ISP anahtar kelimelerine benziyor mu?
        """
        if not city:
            return False
        
        city_lower = city.strip().lower()
        isp_lower = (isp or '').strip().lower()
        
        # ISP adı şehri içeriyorsa → ISP'nin kayıtlı adresi
        if city_lower and isp_lower:
            if city_lower in isp_lower:
                return True
        
        # ISP anahtar kelimelerinin şehir adında olması
        for keyword in ISP_KEYWORDS:
            if keyword in city_lower:
                return True
        
        # Not: KNOWN_ISP_HUB_CITIES listesini tek başına kullanmıyoruz
        # çünkü İstanbul'da gerçekten olan biri de olabilir.
        # Bu listeyi sadece ISP adıyla birlikte değerlendiriyoruz:
        # Eğer şehir bilinen hub'lardan biriyse VE ISP bir telekom şirketiyse → muhtemelen hub
        if city_lower in KNOWN_ISP_HUB_CITIES:
            is_telecom = any(kw in isp_lower for kw in ISP_KEYWORDS if len(kw) > 3)
            if is_telecom:
                return True
        
        return False
    
    @staticmethod
    def _approx_distance(lat1: float, lon1: float, lat2: float, lon2: float) -> float:
        """İki nokta arasındaki yaklaşık mesafe (km) — Haversine benzeri basit hesap"""
        import math
        R = 6371  # Dünya yarıçapı (km)
        
        dlat = math.radians(lat2 - lat1)
        dlon = math.radians(lon2 - lon1)
        a = (math.sin(dlat / 2) ** 2 +
             math.cos(math.radians(lat1)) * math.cos(math.radians(lat2)) *
             math.sin(dlon / 2) ** 2)
        c = 2 * math.atan2(math.sqrt(a), math.sqrt(1 - a))
        return R * c
    
    # ==================================================================
    # CACHE
    # ==================================================================
    
    @staticmethod
    def _get_cached_location(ip_address: str) -> Optional[Dict]:
        """Cache'den konum al"""
        if ip_address in GEOLOCATION_CACHE:
            cached_time, location = GEOLOCATION_CACHE[ip_address]
            if datetime.now() - cached_time < CACHE_DURATION:
                return location
            else:
                # Eski cache'i sil
                del GEOLOCATION_CACHE[ip_address]
        return None
    
    @staticmethod
    def _cache_location(ip_address: str, location: Dict):
        """Cache'e konum kaydet"""
        GEOLOCATION_CACHE[ip_address] = (datetime.now(), location)
    
    # ==================================================================
    # YARDIMCI FONKSİYONLAR
    # ==================================================================
    
    @staticmethod
    def _get_country_name(country_code: str) -> str:
        """Ülke kodundan ülke adı al"""
        countries = {
            'TR': 'Türkiye',
            'US': 'Amerika Birleşik Devletleri',
            'GB': 'İngiltere',
            'DE': 'Almanya',
            'FR': 'Fransa',
            'IT': 'İtalya',
            'ES': 'İspanya',
            'NL': 'Hollanda',
            'BE': 'Belçika',
            'CH': 'İsviçre',
            'AT': 'Avusturya',
            'PL': 'Polonya',
            'RU': 'Rusya',
            'UA': 'Ukrayna',
            'GR': 'Yunanistan',
            'PT': 'Portekiz',
            'SE': 'İsveç',
            'NO': 'Norveç',
            'DK': 'Danimarka',
            'FI': 'Finlandiya',
            'CZ': 'Çek Cumhuriyeti',
            'HU': 'Macaristan',
            'RO': 'Romanya',
            'BG': 'Bulgaristan',
            'HR': 'Hırvatistan',
            'SR': 'Sırbistan',
            'GE': 'Gürcistan',
            'AZ': 'Azerbaycan',
            'SA': 'Suudi Arabistan',
            'AE': 'Birleşik Arap Emirlikleri',
            'EG': 'Mısır',
            'IQ': 'Irak',
            'IR': 'İran',
            'SY': 'Suriye',
            'JO': 'Ürdün',
            'LB': 'Lübnan',
            'PS': 'Filistin',
            'CN': 'Çin',
            'JP': 'Japonya',
            'IN': 'Hindistan',
            'BR': 'Brezilya',
            'MX': 'Meksika',
            'CA': 'Kanada',
            'AU': 'Avustralya',
            'NZ': 'Yeni Zelanda',
        }
        return countries.get(country_code, country_code or 'Bilinmiyor')
    
    @staticmethod
    def _get_default_location() -> Optional[Dict]:
        """Varsayılan konum (localhost vb. için)"""
        return {
            'country': 'Yerel',
            'country_code': 'LOCAL',
            'city': 'Localhost',
            'district': '',
            'region': '',
            'latitude': None,
            'longitude': None,
            'timezone': 'UTC',
            'isp': 'Local Network',
            'is_vpn': False,
            'is_proxy': False,
            'is_mobile': False,
            'location_source': 'default',
            'source': 'default',
        }


def format_location_display(location: Optional[Dict]) -> str:
    """
    Konum bilgisini kullanıcı-dostu formata çevir.
    
    Öncelik: District > City > Region > Country
    ISP adına benzeyen şehirleri filtreleyerek gerçek konum gösterir.
    
    Örnekler:
      - "Keçiören, Ankara • Türkiye"
      - "Elazığ • Türkiye"  
      - "İstanbul • Türkiye"
      - Bilinmeyen konum -> "Bilinmeyen Konum"
    """
    if not location:
        return "Bilinmeyen Konum"

    def _clean(text: str) -> str:
        return (text or '').strip()

    parts = []
    
    district = _clean(location.get('district'))
    city = _clean(location.get('city'))
    region = _clean(location.get('region'))
    country = _clean(location.get('country'))
    isp = _clean(location.get('isp'))

    # ISP'ye benzeyen değerleri filtrele
    def _looks_like_isp(value: str) -> bool:
        if not value or not isp:
            return False
        v = value.lower()
        i = isp.lower()
        if v in i or i in v:
            return True
        for kw in ISP_KEYWORDS:
            if kw in v:
                return True
        return False

    # District ekle (eğer gerçek bir semt/ilçe adıysa)
    if district and district.lower() != 'unknown' and district != city and not _looks_like_isp(district):
        parts.append(district)

    # City ekle (ISP'ye benzemiyorsa)
    if city and city.lower() != 'unknown' and not _looks_like_isp(city):
        # District ile aynıysa ekleme
        if city not in parts:
            parts.append(city)

    # Region (sadece farklıysa ve anlamlıysa)
    if region and region.lower() != 'unknown' and region != city and region not in parts and not _looks_like_isp(region):
        # Türkiye'de region genellikle şehirle aynı, farklıysa ekle
        if city and region.lower() != city.lower():
            parts.append(region)

    # Ülke
    if country and country.lower() != 'unknown':
        parts.append(country)

    if parts:
        return ' • '.join(parts)

    # Hiçbir şey yoksa ülke + ISP
    if country:
        if isp:
            return f"{country} ({isp})"
        return country

    return "Bilinmeyen Konum"


# Test
if __name__ == '__main__':
    # Test IP'ler
    test_ips = [
        '8.8.8.8',      # Google (USA)
        '1.1.1.1',      # Cloudflare (USA)
        '212.74.97.0',  # Turkey sample
        '85.105.0.0',   # Türk Telekom sample
    ]
    
    print("=" * 80)
    print("🌍 Geolocation Service Test (Çapraz Doğrulama)")
    print("=" * 80)
    
    for ip in test_ips:
        print(f"\n📍 Testing: {ip}")
        location = GeolocationService.get_location_from_ip(ip)
        if location:
            display = format_location_display(location)
            print(f"   ✅ Display: {display}")
            print(f"   📊 City: {location.get('city')}")
            print(f"   📊 District: {location.get('district')}")
            print(f"   📊 ISP: {location.get('isp')}")
            print(f"   📊 Source: {location.get('source')}")
            print(f"   📊 Coords: {location.get('latitude')}, {location.get('longitude')}")
        else:
            print(f"   ❌ Konum bulunamadı")
    
    print("\n" + "=" * 80)
