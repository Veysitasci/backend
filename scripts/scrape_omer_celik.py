import os
import json
import re
import requests
from bs4 import BeautifulSoup
import time
from concurrent.futures import ThreadPoolExecutor
import threading

def scrape_omer_celik_tafsir():
    output_dir = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'uploads', 'tefsir', 'tr', 'omer_celik', 'text')
    os.makedirs(output_dir, exist_ok=True)
    
    AYAH_COUNTS = [
        7, 286, 200, 176, 120, 165, 206, 75, 129, 109, 123, 111, 43, 52, 99, 128, 111, 110, 98, 135,
        112, 78, 118, 64, 77, 227, 93, 88, 69, 60, 34, 30, 73, 54, 45, 83, 182, 88, 75, 85,
        54, 53, 89, 59, 37, 35, 38, 29, 18, 45, 60, 49, 62, 55, 78, 96, 29, 22, 24, 13,
        14, 11, 11, 18, 12, 12, 30, 52, 52, 44, 28, 28, 20, 56, 40, 31, 50, 40, 46, 42,
        29, 19, 36, 25, 22, 17, 19, 26, 30, 20, 15, 21, 11, 8, 8, 19, 5, 8, 8, 11,
        11, 8, 3, 9, 5, 4, 7, 3, 6, 3, 5, 4, 5, 6
    ]

    SURAH_SLUGS = {
        1: "fatiha", 2: "bakara", 3: "aliimran", 4: "nisa", 5: "maide", 6: "enam",
        7: "araf", 8: "enfal", 9: "tevbe", 10: "yunus", 11: "hud", 12: "yusuf",
        13: "rad", 14: "ibrahim", 15: "hicr", 16: "nahl", 17: "isra", 18: "kehf",
        19: "meryem", 20: "taha", 21: "enbiya", 22: "hac", 23: "muminun", 24: "nur",
        25: "furkan", 26: "suara", 27: "neml", 28: "kasas", 29: "ankebut", 30: "rum",
        31: "lokman", 32: "secde", 33: "ahzab", 34: "sebe", 35: "fatir", 36: "yasin",
        37: "saffat", 38: "sad", 39: "zumer", 40: "mumin", 41: "fussilet", 42: "sura",
        43: "zuhruf", 44: "duhan", 45: "casiye", 46: "ahkaf", 47: "muhammed", 48: "fetih",
        49: "hucurat", 50: "kaf", 51: "zariyat", 52: "tur", 53: "necm", 54: "kamer",
        55: "rahman", 56: "vakia", 57: "hadid", 58: "mucadele", 59: "hasr", 60: "mumtehine",
        61: "saf", 62: "cuma", 63: "munafikun", 64: "tegabun", 65: "talak", 66: "tahrim",
        67: "mulk", 68: "kalem", 69: "hakka", 70: "mearic", 71: "nuh", 72: "cin",
        73: "muzzemmil", 74: "muddessir", 75: "kiyamet", 76: "insan", 77: "murselat", 78: "nebe",
        79: "naziat", 80: "abese", 81: "tekvir", 82: "infitar", 83: "mutaffifin", 84: "insikak",
        85: "buruc", 86: "tarik", 87: "ala", 88: "gasiye", 89: "fecr", 90: "beled",
        91: "sems", 92: "leyl", 93: "duha", 94: "insirah", 95: "tin", 96: "alak",
        97: "kadir", 98: "beyyine", 99: "zilzal", 100: "adiyat", 101: "karia", 102: "tekasur",
        103: "asr", 104: "humeze", 105: "fil", 106: "kureys", 107: "maun", 108: "kevser",
        109: "kafirun", 110: "nasr", 111: "tebbet", 112: "ihlas", 113: "felak", 114: "nas"
    }

    headers = {
        'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36',
        'Accept-Language': 'tr-TR,tr;q=0.9',
        'Referer': 'https://www.kuranvemeali.com/tefsir_bul',
    }

    map_file = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'uploads', 'tefsir', 'tr', 'omer_celik', 'page_map.json')
    
    page_map = {}
    if os.path.exists(map_file):
        try:
            with open(map_file, 'r', encoding='utf-8') as f:
                page_map = json.load(f)
        except Exception as e:
            print(f"page_map.json okunamadı: {e}")
            page_map = {}
            
    print_lock = threading.Lock()
    page_map_lock = threading.Lock()

    print("=" * 60)
    print("Ömer Çelik Tefsiri Scraper v1 (5 Parallel Workers)")
    print("kuranvemeali.com üzerinde çoklu iş parçacıklı tarama")
    print("=" * 60)
    
    # Yerel meal klasör yolu
    meal_dir = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'uploads', 'quran_data', 'tr', 'diyanet', 'text')

    def normalize_string(s):
        s = s.lower()
        replacements = {
            'â': 'a', 'î': 'i', 'ı': 'i', 'ş': 's', 'ç': 'c', 'ğ': 'g', 'ü': 'u', 'ö': 'o'
        }
        for k, v in replacements.items():
            s = s.replace(k, v)
        return re.sub(r'[^a-z0-9]', '', s)

    def download_tafsir_for_surah(surah):
        surah_key = str(surah)
        slug = SURAH_SLUGS[surah]
        total_ayahs = AYAH_COUNTS[surah - 1]
        out_file = os.path.join(output_dir, f"{surah}.json")

        # Yerel meal verilerini yükle (tefsir boş çıkarsa meal ile doldurmak için)
        meal_path = os.path.join(meal_dir, f"{surah}.json")
        meals = {}
        if os.path.exists(meal_path):
            try:
                with open(meal_path, 'r', encoding='utf-8') as f:
                    meal_data = json.load(f)
                    for item in meal_data.get('ayahs', []):
                        num = item.get('numberInSurah')
                        txt = item.get('text')
                        if num is not None and txt:
                            meals[int(num)] = txt.strip()
            except Exception as e:
                with print_lock:
                    print(f"  ⚠ Sure {surah} meal dosyası yüklenemedi: {e}")

        surah_data = {}
        
        # Varsa mevcut tefsir verilerini yükle (kaldığı yerden devam etme desteği)
        if os.path.exists(out_file):
            try:
                with open(out_file, 'r', encoding='utf-8') as f:
                    existing = json.load(f)
                    for item in existing.get('ayahs', []):
                        surah_data[item['ayah']] = item
            except:
                pass

        # Tamamlanmışsa doğrudan atla
        if len(surah_data) >= total_ayahs:
            with print_lock:
                print(f"✓ Sure {surah} tamamlanmış, atlanıyor...")
            return

        with print_lock:
            print(f"▶ Sure {surah} ({slug}) başlatıldı — {len(surah_data)}/{total_ayahs} ayet mevcut")

        session = requests.Session()
        session.headers.update(headers)
        
        page = 1
        consecutive_empty_pages = 0
        surah_page_map = []
        max_page = 999
        first_page_loaded = False
        
        while page <= max_page and len(surah_data) < total_ayahs:
            if consecutive_empty_pages >= 3:
                with print_lock:
                    print(f"  ⚠ Sure {surah}: 3 ardışık boş sayfa alındı, arama sonlandırılıyor.")
                break
                
            url = f"https://www.kuranvemeali.com/tefsir_bul?sure={slug}&ayet=&limit=15&sayfa={page}"
            
            try:
                resp = session.get(url, timeout=20)
                if resp.status_code != 200:
                    with print_lock:
                        print(f"  ✗ Sure {surah} Sayfa {page}: HTTP {resp.status_code} hatası")
                    time.sleep(1)
                    continue
                    
                soup = BeautifulSoup(resp.content, 'html.parser')
                
                # İlk sayfada toplam kayıt sayısını çekerek sayfa sınırını hesapla
                if not first_page_loaded:
                    first_page_loaded = True
                    text_content = soup.get_text()
                    match = re.search(r'(\d+)\s+kayıt\s+bulundu', text_content)
                    if match:
                        total_records = int(match.group(1))
                        max_page = (total_records + 14) // 15
                        with print_lock:
                            print(f"  ℹ Sure {surah}: Toplam {total_records} kayıt bulundu. Maksimum sayfa: {max_page}")
                
                table = soup.find('table', class_='tefsir')
                if not table:
                    consecutive_empty_pages += 1
                    page += 1
                    time.sleep(0.5)
                    continue
                    
                rows = table.find_all('tr')
                if not rows:
                    consecutive_empty_pages += 1
                    page += 1
                    time.sleep(0.5)
                    continue
                    
                consecutive_empty_pages = 0
                matching_rows_in_page = 0
                
                for row in rows:
                    cols = row.find_all('td')
                    if len(cols) < 2:
                        continue
                    
                    td_10 = cols[0]
                    td_90 = cols[1]
                    
                    a_tag = td_10.find('a')
                    if not a_tag:
                        continue
                    
                    detail_url = a_tag.get('href', '').strip()
                    label_text = a_tag.get_text(strip=True)
                    
                    # Ayet numarasını/aralığını ayıkla
                    parts = label_text.split('/')
                    if len(parts) != 2:
                        continue
                    
                    row_surah_name = parts[0].strip()
                    norm_row_surah = normalize_string(row_surah_name)
                    norm_current_slug = normalize_string(slug)
                    
                    # Satırın gerçekten mevcut sureye ait olup olmadığını doğrula
                    if norm_current_slug not in norm_row_surah and norm_row_surah not in norm_current_slug:
                        continue
                        
                    matching_rows_in_page += 1
                    
                    ayah_part = parts[1].strip()
                    if '-' in ayah_part:
                        try:
                            start_str, end_str = ayah_part.split('-')
                            ayahs = list(range(int(start_str.strip()), int(end_str.strip()) + 1))
                        except:
                            continue
                    else:
                        try:
                            ayahs = [int(ayah_part)]
                        except:
                            continue
                    
                    # Tefsir metnini ayıkla
                    paragraphs = [p.get_text(strip=True) for p in td_90.find_all('p') if p.get_text(strip=True)]
                    if paragraphs:
                        text_content = "\n\n".join(paragraphs)
                    else:
                        text_content = td_90.get_text(strip=True)
                    
                    text_content = text_content.strip()
                    
                    # Her bir ayet için kaydet
                    for ayah in ayahs:
                        if ayah not in surah_data:
                            final_text = text_content
                            if not final_text:
                                final_text = meals.get(ayah, "")
                            surah_data[ayah] = {
                                "ayah": ayah,
                                "surah": surah,
                                "text": final_text
                            }
                    
                    # Sayfa haritasına ekle
                    surah_page_map.append([ayahs, detail_url])
                
                # Bu sayfada bu sureye ait eşleşen satır bulunamadıysa tefsir bitmiştir
                if matching_rows_in_page == 0:
                    with print_lock:
                        print(f"  ℹ Sure {surah}: Sayfa {page} üzerinde eşleşen ayet bulunamadı, arama sonlandırılıyor.")
                    break
                
                # Atomik yazma işlemi
                temp_file = out_file + ".tmp"
                with open(temp_file, 'w', encoding='utf-8') as f:
                    json.dump({"ayahs": sorted(list(surah_data.values()), key=lambda x: x['ayah'])}, f, ensure_ascii=False, indent=4)
                os.replace(temp_file, out_file)
                
                with print_lock:
                    print(f"  ✓ Sure {surah} Sayfa {page} işlendi ({len(surah_data)}/{total_ayahs} ayet tamamlandı)")
                
                page += 1
                time.sleep(0.5)
            except Exception as e:
                with print_lock:
                    print(f"  ✗ Sure {surah} Sayfa {page} Hatası: {e}")
                time.sleep(1)

        # Eksik kalan veya tefsiri sitede bulunmayan ayetleri mealle doldur
        missing_filled = 0
        for ayah in range(1, total_ayahs + 1):
            if ayah not in surah_data:
                meal_txt = meals.get(ayah, "")
                surah_data[ayah] = {
                    "ayah": ayah,
                    "surah": surah,
                    "text": meal_txt
                }
                missing_filled += 1
                
        if missing_filled > 0:
            with print_lock:
                print(f"  ✓ Sure {surah}: Sitede bulunmayan {missing_filled} ayet meal ile dolduruldu.")
            temp_file = out_file + ".tmp"
            with open(temp_file, 'w', encoding='utf-8') as f:
                json.dump({"ayahs": sorted(list(surah_data.values()), key=lambda x: x['ayah'])}, f, ensure_ascii=False, indent=4)
            os.replace(temp_file, out_file)

        # page_map.json güncelle
        with page_map_lock:
            page_map[surah_key] = surah_page_map
            with open(map_file, 'w', encoding='utf-8') as f:
                json.dump(page_map, f, ensure_ascii=False, indent=2)
                
        with print_lock:
            print(f"  ── Sure {surah} BİTTİ: {len(surah_data)}/{total_ayahs} ayet tamamlandı")

    # 114 Sureyi 10 paralel thread ile indir
    with ThreadPoolExecutor(max_workers=10) as executor:
        executor.map(download_tafsir_for_surah, range(1, 115))

    # Adım 3: main.json dosyasını oluştur / güncelle
    print("\n📋 main.json metadata dosyası oluşturuluyor...")
    diyanet_main_path = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'uploads', 'tefsir', 'tr', 'diyanet_kuranyolu', 'main.json')
    omer_main_path = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'uploads', 'tefsir', 'tr', 'omer_celik', 'main.json')
    
    if os.path.exists(diyanet_main_path):
        try:
            with open(diyanet_main_path, 'r', encoding='utf-8') as f:
                data = json.load(f)
            
            data["source"] = "Prof. Dr. Ömer Çelik - Tefsirül Kur'an"
            data["authors"] = ["Prof. Dr. Ömer Çelik"]
            data["edition"] = "omer_celik"
            data["base_url"] = "https://www.kuranvemeali.com/tefsir_bul"
            
            for surah in data.get("surahs", []):
                surah_id = surah.get("id")
                if surah_id in SURAH_SLUGS:
                    surah["slug"] = SURAH_SLUGS[surah_id]
            
            with open(omer_main_path, 'w', encoding='utf-8') as f:
                json.dump(data, f, ensure_ascii=False, indent=4)
            print("✓ main.json başarıyla oluşturuldu.")
        except Exception as e:
            print(f"⚠ main.json oluşturulurken hata: {e}")
    else:
        print("⚠ diyanet_kuranyolu/main.json bulunamadı, main.json oluşturulamadı!")

if __name__ == "__main__":
    scrape_omer_celik_tafsir()
