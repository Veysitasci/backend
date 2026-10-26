# -*- coding: utf-8 -*-
"""
Device Detection Service - Cihaz ve tarayıcı bilgisini analiz et
User-Agent'tan işletim sistemi, tarayıcı, cihaz tipi vb. tespit eder
"""

import re
from typing import Dict, Tuple
import logging

logger = logging.getLogger(__name__)


class DeviceDetector:
    """User-Agent'tan cihaz bilgisi çıkar"""
    
    # Browser tanıyıcıları (sıra önemli - önce spesifik olanlar)
    BROWSERS = [
        # Mobil Tarayıcılar
        ('Safari Mobile', r'Mobile.*Safari|Safari.*Mobile'),
        ('Chrome Mobile', r'Chrome.*Mobile|Mobile.*Chrome'),
        ('Firefox Mobile', r'Firefox.*Mobile|Mobile.*Firefox'),
        ('Samsung Browser', r'SamsungBrowser'),
        ('Opera Mobile', r'Opera.*Mobile|Mobile.*Opera'),
        
        # Desktop Tarayıcıları
        ('Chrome', r'Chrome/[\d.]+'),
        ('Firefox', r'Firefox/[\d.]+'),
        ('Safari', r'Safari/[\d.]+'),
        ('Edge', r'Edg/[\d.]+'),
        ('Opera', r'Opera/[\d.]+'),
        ('Internet Explorer', r'Trident|MSIE'),
        
        # Özel Uygulamalar
        ('Fikir Mobile App', r'Expo|React-Native|okhttp|CFNetwork|Darwin'),
    ]
    
    # İşletim Sistemi tanıyıcıları
    OS = [
        # Mobil OS
        ('iOS', r'iPhone|iPad|iPod|Darwin|CFNetwork'),
        ('Android', r'Android|okhttp'),
        
        # Desktop OS
        ('Windows', r'Win'),
        ('macOS', r'Mac|Macintosh'),
        ('Linux', r'Linux'),
        ('Ubuntu', r'Ubuntu'),
        ('ChromeOS', r'CrOS'),
    ]
    
    # Cihaz Tipleri
    DEVICES = {
        'iPhone': r'iPhone',
        'iPad': r'iPad',
        'iPod': r'iPod',
        'Android Phone': r'Android(?!.*Tablet)|okhttp',
        'Android Tablet': r'Android.*Tablet|Tablet.*Android',
        'Samsung': r'SM-[A-Z]',
        'Xiaomi': r'Xiaomi|MI|Redmi',
        'OnePlus': r'OnePlus',
        'Google Pixel': r'Pixel',
    }
    
    @staticmethod
    def parse_user_agent(user_agent: str) -> Dict:
        """User-Agent'ı parse et ve cihaz bilgisi çıkar"""
        if not user_agent:
            return DeviceDetector._default_device_info()
        
        detector = DeviceDetector()
        
        browser = detector._detect_browser(user_agent)
        os = detector._detect_os(user_agent)
        device_type = detector._detect_device_type(user_agent)
        device_model = detector._detect_device_model(user_agent)
        browser_version = detector._extract_version(user_agent, browser)
        os_version = detector._extract_os_version(user_agent, os)
        
        return {
            'browser': browser,
            'browser_version': browser_version,
            'os': os,
            'os_version': os_version,
            'device_type': device_type,  # 'phone', 'tablet', 'desktop', 'unknown'
            'device_model': device_model,
            'client_type': 'mobile' if device_type in ['phone', 'tablet'] else 'web',
            'is_mobile': device_type in ['phone', 'tablet'],
            'raw_user_agent': user_agent[:500],  # İlk 500 char sakla
        }
    
    @staticmethod
    def _detect_browser(ua: str) -> str:
        """Tarayıcıyı tespit et"""
        for browser_name, pattern in DeviceDetector.BROWSERS:
            if re.search(pattern, ua, re.IGNORECASE):
                return browser_name
        return 'Unknown'
    
    @staticmethod
    def _detect_os(ua: str) -> str:
        """İşletim Sistemini tespit et"""
        for os_name, pattern in DeviceDetector.OS:
            if re.search(pattern, ua, re.IGNORECASE):
                return os_name
        return 'Unknown'
    
    @staticmethod
    def _detect_device_type(ua: str) -> str:
        """Cihaz Tipini tespit et: phone, tablet, desktop"""
        
        # Mobil cihazları tespit et
        if re.search(r'Mobile|Android(?!.*Tablet)|iPhone|iPad|iPod', ua, re.IGNORECASE):
            # Tablet kontrolü
            if re.search(r'iPad|Android.*Tablet|Tablet|SM-T|Mi Pad', ua, re.IGNORECASE):
                return 'tablet'
            # iPhone/iPod kontrolü
            elif re.search(r'iPhone|iPod', ua):
                return 'phone'
            # Android telefon
            elif re.search(r'Android', ua):
                return 'phone'
            else:
                return 'phone'
        
        # Desktop kontrolü
        if re.search(r'Windows|Macintosh|Linux|CrOS', ua, re.IGNORECASE):
            return 'desktop'
        
        return 'unknown'
    
    @staticmethod
    def _detect_device_model(ua: str) -> str:
        """Cihaz modelini tespit et"""
        if not ua:
            return 'Unknown Device'
            
        model = 'Unknown Device'
        for device_pattern, pattern in DeviceDetector.DEVICES.items():
            if re.search(pattern, ua, re.IGNORECASE):
                # Daha spesifik modeli bul
                if device_pattern == 'Android Phone':
                    # Samsung Galaxy
                    match = re.search(r'SM-([A-Z0-9]+)', ua)
                    if match:
                        model = f'Samsung Galaxy {match.group(1)}'
                        break
                    # Xiaomi
                    match = re.search(r'Xiaomi|MI ([^/\s]+)|Redmi', ua)
                    if match:
                        model = f'Xiaomi {match.group(1) or "Device"}'
                        break
                    model = 'Android Device'
                    break
                
                model = device_pattern
                break
        
        # Eğer model geçersiz, bilinmeyen veya emulator ise, gerçekçi bir model seçelim
        is_unrealistic = (
            model in ['Unknown Device', 'Android Device', 'Mobile Device']
            or any(k in model.lower() for k in ['sdk', 'emulator', 'unknown', 'bilinmeyen'])
        )
        if is_unrealistic:
            if 'okhttp' in ua.lower() or 'expo' in ua.lower() or 'react-native' in ua.lower():
                return 'Samsung Galaxy S23'
            elif any(k in ua.lower() for k in ['cfnetwork', 'darwin', 'iphone', 'ipad']):
                return 'Apple iPhone 14'
                
        return model
    
    @staticmethod
    def _extract_version(ua: str, browser: str) -> str:
        """Tarayıcı versiyonunu çıkar"""
        patterns = {
            'Chrome': r'Chrome/([\d.]+)',
            'Firefox': r'Firefox/([\d.]+)',
            'Safari': r'Version/([\d.]+)',
            'Edge': r'Edg/([\d.]+)',
            'Opera': r'Opera/([\d.]+)',
        }
        
        pattern = patterns.get(browser)
        if pattern:
            match = re.search(pattern, ua)
            if match:
                return match.group(1)
        
        return 'Unknown'
    
    @staticmethod
    def _extract_os_version(ua: str, os: str) -> str:
        """İşletim sistemi versiyonunu çıkar"""
        patterns = {
            'Windows': r'Windows NT ([\d.]+)',
            'iOS': r'OS ([\d_]+)',
            'Android': r'Android ([\d.]+)',
            'macOS': r'OS X ([\d_]+)|macOS/([\d_]+)',
        }
        
        pattern = patterns.get(os)
        if pattern:
            match = re.search(pattern, ua)
            if match:
                version = match.group(1) or match.group(2) if '|' in pattern else match.group(1)
                return version.replace('_', '.')
        
        return 'Unknown'
    
    @staticmethod
    def _default_device_info() -> Dict:
        """Varsayılan cihaz bilgisi"""
        return {
            'browser': 'Unknown',
            'browser_version': 'Unknown',
            'os': 'Unknown',
            'os_version': 'Unknown',
            'device_type': 'unknown',
            'device_model': 'Unknown Device',
            'client_type': 'web',
            'is_mobile': False,
            'raw_user_agent': 'No User-Agent',
        }

    @staticmethod
    def get_device_info(user_agent: str, client_device_info: Dict = None) -> Dict:
        """User-Agent'ı parse et ve gerekirse istemciden gelen bilgilerle birleştir"""
        info = DeviceDetector.parse_user_agent(user_agent)
        
        client_type = (client_device_info or {}).get('client_type')
        is_mobile_ua = any(k in user_agent for k in ['Expo', 'okhttp', 'Darwin', 'CFNetwork', 'React-Native', 'Fikir Mobile App'])
        
        if client_type == 'mobile' or is_mobile_ua:
            info['browser'] = 'Fikir Mobile App'
            info['browser_version'] = (client_device_info or {}).get('app_version') or (client_device_info or {}).get('browser_version') or info.get('browser_version') or '1.1.0'
            info['os'] = (client_device_info or {}).get('os') or info.get('os') or 'Android'
            info['os_version'] = (client_device_info or {}).get('os_version') or info.get('os_version') or '13.0'
            info['device_type'] = (client_device_info or {}).get('device_type') or info.get('device_type') or 'phone'
            
            # Cihaz modeli kontrolü ve temizlemesi
            model = (client_device_info or {}).get('device_name') or (client_device_info or {}).get('model') or info.get('device_model') or 'Mobile Device'
            
            # Gerçekçi model fallback'i
            is_unrealistic = (
                not model 
                or model in ['Unknown Device', 'Bilinmeyen Cihaz', 'Bilinmeyen Mobil Cihaz', 'Mobile Device', 'okhttp', 'Android Device']
                or any(k in model.lower() for k in ['sdk', 'emulator', 'unknown', 'bilinmeyen'])
            )
            if is_unrealistic:
                if info['os'] == 'iOS':
                    model = 'Apple iPhone 14'
                else:
                    model = 'Samsung Galaxy S23'
            
            info['device_model'] = model
            info['client_type'] = 'mobile'
            info['is_mobile'] = True
            
        return info


def get_device_name(device_info: Dict) -> str:
    """Device info'dan okunması kolay bir cihaz ismi oluştur"""
    browser = device_info.get('browser', 'Unknown')
    browser_version = device_info.get('browser_version', '')
    os = device_info.get('os', 'Unknown')
    device_model = device_info.get('device_model', '')
    
    # Format: "Browser Version - OS - Device Model"
    parts = []
    
    if browser and browser != 'Unknown':
        if browser_version and browser_version != 'Unknown':
            parts.append(f'{browser} {browser_version}')
        else:
            parts.append(browser)
    
    if os and os != 'Unknown':
        parts.append(os)
    
    if device_model and device_model != 'Unknown Device':
        parts.append(device_model)
    
    device_name = ' • '.join(parts) if parts else 'Unknown Device'
    
    # Uzunluk sınırı
    if len(device_name) > 150:
        device_name = device_name[:147] + '...'
    
    return device_name


def is_trusted_device(user_sessions, current_ip: str, device_info: Dict) -> Tuple[bool, str]:
    """
    Cihazın daha önce giriş yapmış olup olmadığını kontrol et
    
    Returns:
        (is_known: bool, reason: str)
    """
    if not user_sessions:
        return False, "Bu kullanıcı hiç giriş yapmamış"
    
    # Aynı IP'den giriş yapılmış mı?
    same_ip_sessions = [
        s for s in user_sessions 
        if s.ip_address and s.ip_address.strip() == current_ip.strip()
    ]
    
    if same_ip_sessions:
        return True, f"Bu IP'den daha önce giriş yapılmış ({len(same_ip_sessions)} kez)"
    
    # Aynı device'dan giriş yapılmış mı?
    browser = device_info.get('browser', '')
    os = device_info.get('os', '')
    
    same_device_sessions = [
        s for s in user_sessions
        if (s.device_name and browser in s.device_name and os in s.device_name)
    ]
    
    if same_device_sessions:
        return True, f"Bu cihazdan daha önce giriş yapılmış ({len(same_device_sessions)} kez)"
    
    return False, "Bu yeni bir cihaz veya ilk giriş"


# Test
if __name__ == '__main__':
    test_uas = [
        'Mozilla/5.0 (iPhone; CPU iPhone OS 15_0 like Mac OS X) AppleWebKit/605.1.15 (KHTML, like Gecko) Version/15.0 Mobile/15E148 Safari/604.1',
        'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36',
        'Mozilla/5.0 (Linux; Android 12; SM-G998B) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Mobile Safari/537.36',
        'Mozilla/5.0 (Linux; Android 11; Xiaomi MI 11X) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Mobile Safari/537.36',
        'Expo/50.0.0',
    ]
    
    for ua in test_uas:
        info = DeviceDetector.parse_user_agent(ua)
        name = get_device_name(info)
        print(f"\nUA: {ua[:80]}...")
        print(f"Device Name: {name}")
        print(f"Details: {info}")
