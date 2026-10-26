"""
Diyanet Namaz Vakitleri - Toplu Veri Çekici
=============================================
- Selenium GEREKTIRMEZ — aylık tablo doğrudan HTML içinde geliyor
- requests + BeautifulSoup kullanır (hızlı ve hafif)
- Veriler PostgreSQL'e kaydedilir
- Ayda 1 kez çalıştır, tüm ay verilerini DB'ye yazar

Kurulum:
  pip install requests beautifulsoup4 psycopg2-binary

Kullanım:
  python diyanet_bulk_scraper.py                  # Tüm şehirler
  python diyanet_bulk_scraper.py --sehir elazig   # Sadece bir şehir
"""

import json
import time
import argparse
import logging
from datetime import datetime
from pathlib import Path

import requests
from bs4 import BeautifulSoup
import psycopg2
from psycopg2.extras import execute_values

# ─── Ayarlar ───────────────────────────────────────────────────────────────

JSON_PATH = r"C:\Users\veysitasci\Desktop\backend\uploads\sehirler_ilceler_kod.json"

DB_CONFIG = {
    "host":     "localhost",
    "port":     5432,
    "dbname":   "fikir_db",       # ← kendi DB adını yaz
    "user":     "postgres",       # ← kendi kullanıcını yaz
    "password": "sifren",         # ← kendi şifreni yaz
}

BASE_URL   = "https://namazvakitleri.diyanet.gov.tr/tr-TR/{kod}/{slug}-icin-namaz-vakti"
HEADERS    = {"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36"}
DELAY_SEC  = 1.5   # İstekler arası bekleme (saniye) — rate-limit için
TIMEOUT    = 15    # Bağlantı zaman aşımı

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(message)s",
    handlers=[
        logging.StreamHandler(),
        logging.FileHandler("scraper.log", encoding="utf-8"),
    ],
)
log = logging.getLogger(__name__)

# ─── DB Kurulumu ────────────────────────────────────────────────────────────

CREATE_TABLE_SQL = """
CREATE TABLE IF NOT EXISTS namaz_vakitleri (
    id          SERIAL PRIMARY KEY,
    sehir       TEXT NOT NULL,
    ilce        TEXT NOT NULL,
    diyanet_kod INTEGER NOT NULL,
    miladi_tarih DATE NOT NULL,
    hicri_tarih TEXT,
    imsak       TIME NOT NULL,
    gunes       TIME NOT NULL,
    ogle        TIME NOT NULL,
    ikindi      TIME NOT NULL,
    aksam       TIME NOT NULL,
    yatsi       TIME NOT NULL,
    cekilis_tarihi TIMESTAMP DEFAULT NOW(),
    UNIQUE (diyanet_kod, miladi_tarih)
);

CREATE INDEX IF NOT EXISTS idx_namaz_tarih ON namaz_vakitleri (miladi_tarih);
CREATE INDEX IF NOT EXISTS idx_namaz_sehir ON namaz_vakitleri (sehir, ilce);
"""

def get_db_connection():
    return psycopg2.connect(**DB_CONFIG)

def init_db(conn):
    with conn.cursor() as cur:
        cur.execute(CREATE_TABLE_SQL)
    conn.commit()
    log.info("Veritabanı tablosu hazır.")

# ─── Veri Çekme ─────────────────────────────────────────────────────────────

def slug_from_name(name: str) -> str:
    """Şehir/ilçe adından URL slug'ı üretir: 'Elazığ' → 'elazig'"""
    tr_map = str.maketrans("şğüöçıŞĞÜÖÇİ", "sguo ci SGUOCI")
    return name.lower().translate(tr_map).replace(" ", "-")

def parse_time(t: str):
    """'05:18' → time nesnesi"""
    try:
        return datetime.strptime(t.strip(), "%H:%M").time()
    except ValueError:
        return None

def parse_date(d: str):
    """'08 Mart 2026 Pazar' → date nesnesi"""
    AYLAR = {
        "Ocak": 1, "Şubat": 2, "Mart": 3, "Nisan": 4,
        "Mayıs": 5, "Haziran": 6, "Temmuz": 7, "Ağustos": 8,
        "Eylül": 9, "Ekim": 10, "Kasım": 11, "Aralık": 12,
    }
    try:
        parts = d.strip().split()   # ['08', 'Mart', '2026', 'Pazar']
        gun, ay_str, yil = int(parts[0]), parts[1], int(parts[2])
        return datetime(yil, AYLAR[ay_str], gun).date()
    except (ValueError, KeyError, IndexError):
        return None

def fetch_monthly_table(kod: int, slug: str):
    """
    Diyanet sayfasını çeker, aylık tabloyu parse eder.
    Geri döner: list of dict (her satır bir gün)
    """
    url = BASE_URL.format(kod=kod, slug=slug)
    try:
        resp = requests.get(url, headers=HEADERS, timeout=TIMEOUT)
        resp.raise_for_status()
    except requests.RequestException as e:
        log.warning(f"  İstek hatası [{url}]: {e}")
        return []

    soup = BeautifulSoup(resp.text, "html.parser")

    # Aylık tablo: id="tab-1" içindeki .vakit-table
    tab = soup.find("div", id="tab-1")
    if not tab:
        log.warning(f"  Aylık tablo bulunamadı: {url}")
        return []

    rows = tab.select("tbody tr")
    if not rows:
        log.warning(f"  Tablo satırı yok: {url}")
        return []

    records = []
    for row in rows:
        cells = [td.get_text(strip=True) for td in row.find_all("td")]
        if len(cells) < 8:
            continue
        miladi = parse_date(cells[0])
        if not miladi:
            continue
        records.append({
            "miladi_tarih": miladi,
            "hicri_tarih":  cells[1],
            "imsak":        parse_time(cells[2]),
            "gunes":        parse_time(cells[3]),
            "ogle":         parse_time(cells[4]),
            "ikindi":       parse_time(cells[5]),
            "aksam":        parse_time(cells[6]),
            "yatsi":        parse_time(cells[7]),
        })
    return records

# ─── Kaydetme ───────────────────────────────────────────────────────────────

UPSERT_SQL = """
INSERT INTO namaz_vakitleri
    (sehir, ilce, diyanet_kod, miladi_tarih, hicri_tarih,
     imsak, gunes, ogle, ikindi, aksam, yatsi)
VALUES %s
ON CONFLICT (diyanet_kod, miladi_tarih) DO UPDATE SET
    hicri_tarih    = EXCLUDED.hicri_tarih,
    imsak          = EXCLUDED.imsak,
    gunes          = EXCLUDED.gunes,
    ogle           = EXCLUDED.ogle,
    ikindi         = EXCLUDED.ikindi,
    aksam          = EXCLUDED.aksam,
    yatsi          = EXCLUDED.yatsi,
    cekilis_tarihi = NOW();
"""

def save_records(conn, sehir, ilce, kod, records):
    if not records:
        return 0
    rows = [
        (
            sehir, ilce, kod,
            r["miladi_tarih"], r["hicri_tarih"],
            r["imsak"], r["gunes"], r["ogle"],
            r["ikindi"], r["aksam"], r["yatsi"],
        )
        for r in records
        if all([r["imsak"], r["gunes"], r["ogle"], r["ikindi"], r["aksam"], r["yatsi"]])
    ]
    with conn.cursor() as cur:
        execute_values(cur, UPSERT_SQL, rows)
    conn.commit()
    return len(rows)

# ─── Ana Döngü ──────────────────────────────────────────────────────────────

def load_city_data(json_path: str, filtre_sehir: str = None):
    with open(json_path, encoding="utf-8") as f:
        data = json.load(f)

    locations = []
    for sehir, ilceler in data.items():
        if filtre_sehir and sehir.lower() != filtre_sehir.lower():
            continue
        for ilce, kod in ilceler.items():
            locations.append((sehir, ilce, kod))
    return locations

def run(filtre_sehir=None):
    log.info("=== Diyanet Namaz Vakitleri Çekici Başladı ===")
    locations = load_city_data(JSON_PATH, filtre_sehir)
    log.info(f"Toplam lokasyon: {len(locations)}")

    conn = get_db_connection()
    init_db(conn)

    toplam_kayit = 0
    basarili = 0
    hatali   = 0

    for i, (sehir, ilce, kod) in enumerate(locations, 1):
        slug = slug_from_name(ilce)
        log.info(f"[{i}/{len(locations)}] {sehir} / {ilce} (kod={kod})")

        records = fetch_monthly_table(kod, slug)
        if records:
            n = save_records(conn, sehir, ilce, kod, records)
            toplam_kayit += n
            basarili += 1
            log.info(f"  ✓ {n} gün kaydedildi")
        else:
            hatali += 1
            log.warning(f"  ✗ Veri alınamadı")

        time.sleep(DELAY_SEC)

    conn.close()
    log.info(f"=== Bitti: {basarili} başarılı / {hatali} hatalı / {toplam_kayit} toplam kayıt ===")

# ─── Flask API Yardımcısı ────────────────────────────────────────────────────

def get_prayer_times_from_db(conn, sehir: str, ilce: str, tarih=None):
    """
    Flask route'larından çağrılabilir.
    tarih: datetime.date nesnesi (None ise bugün)
    """
    if tarih is None:
        tarih = datetime.now().date()

    with conn.cursor() as cur:
        cur.execute("""
            SELECT miladi_tarih, hicri_tarih,
                   imsak, gunes, ogle, ikindi, aksam, yatsi
            FROM namaz_vakitleri
            WHERE sehir = %s AND ilce = %s AND miladi_tarih = %s
        """, (sehir.lower(), ilce.lower(), tarih))
        row = cur.fetchone()

    if not row:
        return None

    return {
        "tarih":       str(row[0]),
        "hicri":       row[1],
        "imsak":       str(row[2])[:5],
        "gunes":       str(row[3])[:5],
        "ogle":        str(row[4])[:5],
        "ikindi":      str(row[5])[:5],
        "aksam":       str(row[6])[:5],
        "yatsi":       str(row[7])[:5],
    }

# ─── Entry Point ─────────────────────────────────────────────────────────────

if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Diyanet namaz vakitleri çekici")
    parser.add_argument("--sehir", type=str, default=None,
                        help="Sadece belirli bir şehri çek (örn: elazig)")
    args = parser.parse_args()
    run(filtre_sehir=args.sehir)