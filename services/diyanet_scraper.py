# -*- coding: utf-8 -*-
"""
services/diyanet_scraper.py
============================
Diyanet'ten namaz vakitlerini çeker, DiyanetPrayerTime modeline kaydeder.

- Selenium gerektirmez (aylık tablo HTML içinde statik geliyor)
- Aylık tabloyu tek seferde çeker → 30 günlük veri DB'ye yazılır
- Scheduler: sync_diyanet_prayer_times()       → her pazar 00:00'da çalışır
- Blueprint:  get_or_fetch_city_prayer_times() → routes/prayer_times.py'den çağrılır
"""

import os
import re
import json
import time
import logging
from datetime import date, datetime, timedelta

import requests
from bs4 import BeautifulSoup

from backend.extensions import db
from backend.models.prayer_times import DiyanetPrayerTime

logger = logging.getLogger(__name__)

# ─── Şehir kodları JSON ──────────────────────────────────────────────────────

BASE_DIR        = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
CITY_CODES_FILE = os.path.join(BASE_DIR, "uploads", "sehirler_ilceler_kod.json")

TR_CITIES_JSON = {}
_DISTRICT_TO_PROVINCE = {}


def _rebuild_district_index():
    _DISTRICT_TO_PROVINCE.clear()
    for _prov, _dists in TR_CITIES_JSON.items():
        if isinstance(_dists, dict):
            for _dist, _code in _dists.items():
                _DISTRICT_TO_PROVINCE[_dist] = (_prov, _code)
        elif isinstance(_dists, int):
            _DISTRICT_TO_PROVINCE[_prov] = (_prov, _dists)


def load_tr_cities_json(force_remote: bool = False) -> dict:
    """Load Diyanet city codes from local uploads/ or autonomously fetch from Hugging Face/R2 CDN."""
    global TR_CITIES_JSON
    if TR_CITIES_JSON and not force_remote:
        return TR_CITIES_JSON

    if os.path.isfile(CITY_CODES_FILE) and not force_remote:
        try:
            with open(CITY_CODES_FILE, "r", encoding="utf-8") as f:
                TR_CITIES_JSON = json.load(f)
            _rebuild_district_index()
            return TR_CITIES_JSON
        except Exception as e:
            logger.error(f"Diyanet city codes JSON yerel okuma hatası: {e}")

    try:
        try:
            from backend.services.r2_storage import fetch_media_bytes
        except ImportError:
            from services.r2_storage import fetch_media_bytes

        raw = fetch_media_bytes("sehirler_ilceler_kod.json")
        if raw:
            TR_CITIES_JSON = json.loads(raw.decode("utf-8"))
            _rebuild_district_index()
            try:
                os.makedirs(os.path.dirname(CITY_CODES_FILE), exist_ok=True)
                with open(CITY_CODES_FILE, "wb") as f:
                    f.write(raw)
            except Exception:
                pass
            logger.info(f"✅ Diyanet city codes JSON Hugging Face/CDN üzerinden yüklendi ({len(TR_CITIES_JSON)} il)")
            return TR_CITIES_JSON
    except Exception as e:
        logger.error(f"Diyanet city codes JSON uzak kaynaktan yüklenemedi: {e}")

    logger.error(f"Diyanet city codes JSON yüklenemedi: {CITY_CODES_FILE} yerel veya uzak depoda bulunamadı")
    return TR_CITIES_JSON


load_tr_cities_json()

# ─── Sabitler ────────────────────────────────────────────────────────────────

BASE_URL = "https://namazvakitleri.diyanet.gov.tr/tr-TR/{kod}/{slug}-icin-namaz-vakti"
HEADERS  = {
    "User-Agent": (
        "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
        "AppleWebKit/537.36 (KHTML, like Gecko) "
        "Chrome/120.0.0.0 Safari/537.36"
    ),
    "Accept-Language": "tr-TR,tr;q=0.9",
}
TIMEOUT   = 15
DELAY_SEC = 1.5

AYLAR = {
    "Ocak": 1, "Subat": 2, "Mart": 3, "Nisan": 4,
    "Mayis": 5, "Haziran": 6, "Temmuz": 7, "Agustos": 8,
    "Eylul": 9, "Ekim": 10, "Kasim": 11, "Aralik": 12,
    # Türkçe karakterli hali de destekle
    "Şubat": 2, "Mayıs": 5, "Ağustos": 8, "Eylül": 9, "Kasım": 11, "Aralık": 12,
}

# ─── Yardımcı ────────────────────────────────────────────────────────────────

def _slugify(name: str) -> str:
    tr_map = str.maketrans("şğüöçıŞĞÜÖÇİ", "sguociSGUOCI")
    return name.lower().translate(tr_map).replace(" ", "-")

def _normalize(name: str) -> str:
    # Türkçe karakterleri İngilizce karşılıklarına çevir
    tr_map = str.maketrans("ışğüöçâîûôêİIŞĞÜÖÇÂÎÛÔÊ", "isguocaiuoeIISGUOCAIUOE")
    return name.lower().translate(tr_map)

def _get_city_kod(city_name: str, district_name: str = None):
    if not TR_CITIES_JSON:
        load_tr_cities_json()
    city_key = _normalize(city_name)
    city_data = TR_CITIES_JSON.get(city_key)

    # İlçe olarak aranmış olabilir (örn. city_name="taslicay" -> province="agri")
    if not city_data:
        lookup = _DISTRICT_TO_PROVINCE.get(city_key)
        if lookup:
            prov, kod = lookup
            slug = _slugify(city_name)
            return kod, slug

        logger.warning(f"Şehir kodu bulunamadı: {city_name} (normalized: {city_key})")
        return None, None

    if district_name:
        dist_key = _normalize(district_name)
        kod  = city_data.get(dist_key)
        slug = _slugify(district_name)
    else:
        kod  = city_data.get(city_key) or (list(city_data.values())[0] if city_data else None)
        slug = _slugify(city_name)

    return kod, slug

def _parse_date(text: str):
    try:
        parts = text.strip().split()
        ay = AYLAR.get(parts[1])
        if not ay:
            return None
        return date(int(parts[2]), ay, int(parts[0]))
    except (ValueError, KeyError, IndexError):
        return None

def _parse_time(text: str):
    t = text.strip()
    return t if re.match(r"^\d{2}:\d{2}$", t) else None

# ─── Aylık tablo çekici ──────────────────────────────────────────────────────

def _fetch_monthly_rows(city_name: str, district_name: str = None) -> list:
    kod, slug = _get_city_kod(city_name, district_name)
    if not kod:
        return []

    url = BASE_URL.format(kod=kod, slug=slug)
    try:
        resp = requests.get(url, headers=HEADERS, timeout=TIMEOUT)
        resp.raise_for_status()
    except requests.RequestException as e:
        logger.error(f"Diyanet isteği başarısız [{url}]: {e}")
        return []

    soup = BeautifulSoup(resp.text, "html.parser")
    tab  = soup.find(id="tab-1")
    if not tab:
        logger.error(f"Aylık tablo bulunamadı: {url}")
        return []

    rows = []
    for tr in tab.select("tbody tr"):
        cells = [td.get_text(strip=True) for td in tr.find_all("td")]
        if len(cells) < 8:
            continue
        d = _parse_date(cells[0])
        if not d:
            continue
        rows.append({
            "date":   d,
            "hicri":  cells[1],
            "imsak":  _parse_time(cells[2]),
            "gunes":  _parse_time(cells[3]),
            "ogle":   _parse_time(cells[4]),
            "ikindi": _parse_time(cells[5]),
            "aksam":  _parse_time(cells[6]),
            "yatsi":  _parse_time(cells[7]),
        })

    logger.info(f"Çekildi: {city_name}/{district_name or '-'} → {len(rows)} gün")
    return rows

# ─── DB kaydet ───────────────────────────────────────────────────────────────

def _save_rows(city_name: str, district_name, rows: list) -> int:
    """
    PostgreSQL & SQLite destekli upsert (ON CONFLICT DO UPDATE).
    """
    if not rows:
        return 0

    from datetime import datetime as _dt

    # Önce geçerli satırları filtrele
    valid_payloads = []
    now = _dt.utcnow()
    for row in rows:
        if not all([row["imsak"], row["gunes"], row["ogle"],
                    row["ikindi"], row["aksam"], row["yatsi"]]):
            continue
        valid_payloads.append({
            "city": city_name,
            "district": district_name,
            "date_str": row["date"].isoformat(),
            "imsak": row["imsak"],
            "gunes": row["gunes"],
            "ogle": row["ogle"],
            "ikindi": row["ikindi"],
            "aksam": row["aksam"],
            "yatsi": row["yatsi"],
            "created_at": now,
            "updated_at": now,
        })

    if not valid_payloads:
        return 0

    try:
        engine_dialect = db.engine.dialect.name
        if engine_dialect == 'sqlite':
            from sqlalchemy.dialects.sqlite import insert as sqlite_insert
            stmt = sqlite_insert(DiyanetPrayerTime.__table__).values(valid_payloads)
            stmt = stmt.on_conflict_do_update(
                index_elements=['city', 'district', 'date_str'],
                set_={
                    'imsak': stmt.excluded.imsak,
                    'gunes': stmt.excluded.gunes,
                    'ogle': stmt.excluded.ogle,
                    'ikindi': stmt.excluded.ikindi,
                    'aksam': stmt.excluded.aksam,
                    'yatsi': stmt.excluded.yatsi,
                    'updated_at': stmt.excluded.updated_at,
                }
            )
        else:
            from sqlalchemy.dialects.postgresql import insert as pg_insert
            stmt = pg_insert(DiyanetPrayerTime.__table__).values(valid_payloads)
            stmt = stmt.on_conflict_do_update(
                constraint='uix_city_district_date',
                set_={
                    'imsak': stmt.excluded.imsak,
                    'gunes': stmt.excluded.gunes,
                    'ogle': stmt.excluded.ogle,
                    'ikindi': stmt.excluded.ikindi,
                    'aksam': stmt.excluded.aksam,
                    'yatsi': stmt.excluded.yatsi,
                    'updated_at': stmt.excluded.updated_at,
                }
            )
        db.session.execute(stmt)
        db.session.commit()
        return len(valid_payloads)
    except Exception as e:
        logger.error(f"DB upsert hatası ({city_name}/{district_name}): {e}")
        db.session.rollback()
        return 0

# ─── Public API ──────────────────────────────────────────────────────────────

def get_or_fetch_city_prayer_times(city_name: str, district_name: str = None):
    """
    Bugünün vakitlerini DB'den döner.
    DB'de yoksa aylık tabloyu çekip 30 günü kaydeder, sonra bugünü döner.
    """
    today_str = date.today().isoformat()
    city_name = city_name.strip()
    dist_val  = district_name.strip() if district_name else None

    # Eğer city_name bir ilçe ise (örn: taslicay), ilini bulup normalize et
    city_key = _normalize(city_name)
    if city_key not in TR_CITIES_JSON and city_key in _DISTRICT_TO_PROVINCE:
        prov, _ = _DISTRICT_TO_PROVINCE[city_key]
        if not dist_val:
            city_name = prov
            dist_val = city_key

    existing = DiyanetPrayerTime.query.filter_by(
        city=city_name, district=dist_val, date_str=today_str
    ).first()

    # İlçe eşleşmezse il bazında kontrol et
    if not existing and dist_val:
        existing = DiyanetPrayerTime.query.filter_by(
            city=city_name, district=None, date_str=today_str
        ).first()

    if existing:
        return existing.to_dict()

    logger.info(f"Cache miss: {city_name}/{dist_val} - {today_str}. Çekiliyor...")
    rows  = _fetch_monthly_rows(city_name, dist_val)
    count = _save_rows(city_name, dist_val, rows)
    logger.info(f"{count} gün kaydedildi.")

    record = DiyanetPrayerTime.query.filter_by(
        city=city_name, district=dist_val, date_str=today_str
    ).first()

    if not record and dist_val:
        record = DiyanetPrayerTime.query.filter_by(
            city=city_name, district=None, date_str=today_str
        ).first()

    return record.to_dict() if record else None

# ─── Scheduler görevi ────────────────────────────────────────────────────────

def sync_diyanet_prayer_times():
    """
    Her pazar 00:00'da çalışır (scheduler_service.py tarafından tetiklenir).
    DB'deki unique şehirleri tarar, eksik günleri aylık tablo ile doldurur.
    7 günden eski kayıtları siler.
    """
    logger.info("=== Diyanet Haftalık Senkronizasyon Başladı ===")
    today_str = date.today().isoformat()
    week_ago  = (date.today() - timedelta(days=7)).isoformat()

    try:
        # İlk çalıştırmada popüler şehirler için veri çek
        popular_cities = [
            'istanbul', 'ankara', 'izmir', 'bursa', 'antalya', 'adana', 'konya', 
            'gaziantep', 'mersin', 'diyarbakir', 'kayseri', 'eskisehir', 'sanliurfa',
            'malatya', 'erzurum', 'van', 'batman', 'elazig', 'trabzon', 'ordu'
        ]
        
        # Mevcut kayıtları kontrol et
        existing_cities = set()
        try:
            distinct = db.session.query(
                DiyanetPrayerTime.city,
                DiyanetPrayerTime.district
            ).distinct().all()
            existing_cities = {city.lower() for city, district in distinct if city}
        except Exception as e:
            logger.warning(f"Existing cities query failed: {e}")
        
        # Popüler şehirler için veri çek (eğer yoksa)
        cities_processed = 0
        for city in popular_cities:
            if city not in existing_cities:
                try:
                    logger.info(f"🏙️ İlk senkronizasyon: {city} şehri için veri çekiliyor...")
                    rows = _fetch_monthly_rows(city)
                    count = _save_rows(city, None, rows)
                    if count > 0:
                        logger.info(f"✅ {city}: {count} gün kaydedildi")
                        cities_processed += 1
                    else:
                        logger.warning(f"⚠️ {city}: Veri çekilemedi veya kaydedilemedi")
                    time.sleep(DELAY_SEC)  # Rate limiting
                except Exception as e:
                    logger.error(f"❌ {city} senkronizasyon hatası: {e}")
            else:
                logger.info(f"ℹ️ {city}: Zaten mevcut, atlanıyor")
        
        logger.info(f"🏙️ Popüler şehirler: {cities_processed}/{len(popular_cities)} yeni şehir işlendi")
        
        districts_processed = 0
        # Tüm il ve ilçeleri çek (JSON'dan) - SYNC_ALL_DISTRICTS=true ise çalışır
        sync_all = os.getenv('SYNC_ALL_DISTRICTS', 'false').lower() == 'true'
        if TR_CITIES_JSON and sync_all:
            logger.info("🏛️ Tüm il ve ilçeler için veri çekiliyor...")
            total_districts = 0
            
            for province, districts in TR_CITIES_JSON.items():
                for district in districts.keys():
                    total_districts += 1
                    
                    # Bu il-ilçe kombinasyonu var mı kontrol et
                    exists = DiyanetPrayerTime.query.filter_by(
                        city=province, district=district, date_str=today_str
                    ).first()
                    
                    if not exists:
                        try:
                            logger.info(f"🏘️ {province}/{district} için veri çekiliyor...")
                            rows = _fetch_monthly_rows(province, district)
                            count = _save_rows(province, district, rows)
                            if count > 0:
                                districts_processed += 1
                                logger.info(f"✅ {province}/{district}: {count} gün kaydedildi")
                            time.sleep(DELAY_SEC)  # Rate limiting
                        except Exception as e:
                            logger.error(f"❌ {province}/{district} hatası: {e}")
            
            logger.info(f"🏛️ İl/İlçe işlemi: {districts_processed}/{total_districts} yeni kayıt")
        
        # Eski kayıtları temizle
        deleted = DiyanetPrayerTime.query.filter(
            DiyanetPrayerTime.date_str < week_ago
        ).delete()
        db.session.commit()

        logger.info(
            f"=== Senkronizasyon Tamamlandı: "
            f"{districts_processed} yeni kayıt, "
            f"{deleted} eski kayıt silindi ==="
        )

    except Exception as e:
        logger.error(f"Diyanet günlük sync hatası: {e}")
        db.session.rollback()