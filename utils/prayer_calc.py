# -*- coding: utf-8 -*-
import math
from datetime import datetime, date

class PrayerCalculator:
    """
    FİKİR Astronomik Namaz Vakti Hesaplama Motoru (Pro Versiyon)
    Güneş'in konumu, rakım, mezhep ve metod bazlı yüksek hassasiyetli hesaplama yapar.
    """
    
    METHODS = {
        13: {'fajr': 18,   'isha': 17,   'name': 'Diyanet İşleri Başkanlığı (Turkey)'},
        12: {'fajr': 18,   'isha': 17,   'name': 'Turkey'},
        2:  {'fajr': 15,   'isha': 15,   'name': 'Islamic Society of North America (ISNA)'},
        3:  {'fajr': 18,   'isha': 17,   'name': 'Muslim World League'},
        1:  {'fajr': 18,   'isha': 18,   'name': 'University of Islamic Sciences, Karachi'},
        4:  {'fajr': 18.5, 'isha': 90,   'name': 'Umm Al-Qura University, Makkah'},
        5:  {'fajr': 19.5, 'isha': 17.5, 'name': 'Egyptian General Authority of Survey'},
    }

    def __init__(self, lat, lon, timezone=3, method=13, school=1, elevation=0):
        self.lat = lat
        self.lon = lon
        self.timezone = timezone
        self.method = method 
        self.school = school # 1: Shafi, 2: Hanafi
        self.elevation = elevation # Rakım (Metre)

    def _d2r(self, d): return d * math.pi / 180.0
    def _r2d(self, r): return r * 180.0 / math.pi

    def _fix_hour(self, h):
        while h < 0: h += 24
        while h >= 24: h -= 24
        return h

    def calculate_timings(self, target_date=None):
        if target_date is None: target_date = date.today()
        
        # JDN (Julian Day Number)
        d = (datetime.combine(target_date, datetime.min.time()) - datetime(2000, 1, 1, 12, 0, 0)).days
        
        # Güneş Parametreleri (Geliştirilmiş Hassasiyet)
        L = self._fix_hour(280.461 + 0.9856474 * d)
        g = self._fix_hour(357.528 + 0.9856003 * d)
        lambda_sun = L + 1.915 * math.sin(self._d2r(g)) + 0.020 * math.sin(self._d2r(2 * g))
        epsilon = 23.439 - 0.0000004 * d
        
        declination = self._r2d(math.asin(math.sin(self._d2r(epsilon)) * math.sin(self._d2r(lambda_sun))))
        
        # Zaman Denklemi (Equation of Time)
        RA = self._r2d(math.atan2(math.cos(self._d2r(epsilon)) * math.sin(self._d2r(lambda_sun)), math.cos(self._d2r(lambda_sun)))) / 15.0
        RA = RA if RA >= 0 else RA + 24
        equation_of_time = (L / 15.0) - RA
        
        # Öğle Vakti
        noon = 12 + self.timezone - (self.lon / 15.0) - equation_of_time
        
        # Vakit Parametreleri
        m_params = self.METHODS.get(self.method, self.METHODS[13])
        
        # --- Rakım Düzeltmesi (Elevation Correction) ---
        # Ufuk düşüklüğü formülü: 0.0347 * sqrt(rakım)
        dep_angle = 0.833 + (0.0347 * math.sqrt(self.elevation))

        def get_hour_angle(angle):
            try:
                val = (math.sin(self._d2r(-angle)) - math.sin(self._d2r(self.lat)) * math.sin(self._d2r(declination))) / \
                      (math.cos(self._d2r(self.lat)) * math.cos(self._d2r(declination)))
                if val > 1: return None
                if val < -1: return "STAY_BELOW"
                return self._r2d(math.acos(val)) / 15.0
            except: return None

        # Sunrise/Sunset (Rakım etkili)
        ha_sunrise = get_hour_angle(dep_angle)
        if ha_sunrise == "STAY_BELOW": ha_sunrise = 12.0
        
        # Fajr / Isha
        ha_fajr = get_hour_angle(m_params['fajr'])
        ha_isha = get_hour_angle(m_params['isha'])
        
        # --- Yüksek Enlem Koruması ---
        night_duration = (24.0 - 2 * ha_sunrise) if ha_sunrise and isinstance(ha_sunrise, float) else 8.0
        if ha_fajr is None or ha_fajr == "STAY_BELOW": ha_fajr = ha_sunrise + (night_duration / 7.0) if ha_sunrise else 4.0
        if ha_isha is None or ha_isha == "STAY_BELOW": ha_isha = ha_sunrise + (night_duration / 7.0) if ha_sunrise else 4.0

        # --- Asr (Mezhep Seçimi) ---
        # Shadow Factor: Shafi=1, Hanafi=2
        shadow_factor = 1 if self.school == 1 else 2
        asr_alt = self._r2d(math.atan(1 / (shadow_factor + math.tan(self._d2r(abs(self.lat - declination))))))
        ha_asr = get_hour_angle(-asr_alt)

        # Formatlama
        def fmt(h):
            if h is None: return "--:--"
            h = self._fix_hour(h)
            m = int(round((h - int(h)) * 60))
            hr = int(h)
            if m == 60: m = 0; hr += 1
            return f"{hr:02d}:{m:02d}"

        maghrib_h = noon + ha_sunrise if ha_sunrise else None
        isha_h = noon + ha_isha if ha_isha else None
        
        # Makkah özel kuralı
        if self.method == 4 and maghrib_h: isha_h = maghrib_h + 1.5

        # --- Diyanet Temkin Ayarları (Sadece Metod 13/12 ise) ---
        # Diyanet takvimleri genelde bazı vakitlere güvenlik payı ekler
        diyanet_offsets = {
            'Fajr': -2/60.0, 'Sunrise': -1/60.0, 'Dhuhr': 5/60.0, 
            'Asr': 4/60.0, 'Maghrib': 7/60.0, 'Isha': 0
        } if self.method in [12, 13] else {}

        def apply_offset(h_val, key):
            if not h_val: return h_val
            return h_val + diyanet_offsets.get(key, 0)

        # Gece Bölümleri
        night_len = (24.0 - (ha_sunrise * 2)) if ha_sunrise else 8.0
        midnight_h = maghrib_h + (night_len / 2.0) if maghrib_h else None

        return {
            'Fajr':       fmt(apply_offset(noon - ha_fajr, 'Fajr')),
            'Sunrise':    fmt(apply_offset(noon - ha_sunrise, 'Sunrise')),
            'Dhuhr':      fmt(apply_offset(noon, 'Dhuhr')),
            'Asr':        fmt(apply_offset(noon + ha_asr, 'Asr')),
            'Sunset':     fmt(maghrib_h), # Astronomik batış
            'Maghrib':    fmt(apply_offset(maghrib_h, 'Maghrib')),
            'Isha':       fmt(apply_offset(isha_h, 'Isha')),
            'Imsak':      fmt(apply_offset(noon - ha_fajr, 'Fajr')), # Diyanet'te İmsak = Fajr (Fajr zaten temkinli)
            'Midnight':   fmt(midnight_h),
            # FİKİR Özel:
            'Sabah':      fmt(apply_offset(noon - ha_fajr + (15/60.0), 'Fajr')),
        }
