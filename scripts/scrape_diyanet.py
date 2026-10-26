import os
import json
import re
import requests
from bs4 import BeautifulSoup
import time
from concurrent.futures import ThreadPoolExecutor
import threading

def scrape_diyanet_tafsir():
    output_dir = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'uploads', 'tefsir', 'tr', 'diyanet_kuranyolu', 'text')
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
        1: "1-fatiha-suresi", 2: "2-bakara-suresi", 3: "3-al-i-mran-suresi",
        4: "4-nisa-suresi", 5: "5-maide-suresi", 6: "6-enam-suresi",
        7: "7-araf-suresi", 8: "8-enfal-suresi", 9: "9-tevbe-suresi",
        10: "10-yunus-suresi", 11: "11-hud-suresi", 12: "12-yusuf-suresi",
        13: "13-rad-suresi", 14: "14-brahim-suresi", 15: "15-hicr-suresi",
        16: "16-nahl-suresi", 17: "17-sra-suresi", 18: "18-kehf-suresi",
        19: "19-meryem-suresi", 20: "20-taha-suresi", 21: "21-enbiya-suresi",
        22: "22-hac-suresi", 23: "23-muminun-suresi", 24: "24-nur-suresi",
        25: "25-furkan-suresi", 26: "26-suara-suresi", 27: "27-neml-suresi",
        28: "28-kasas-suresi", 29: "29-ankebut-suresi", 30: "30-rum-suresi",
        31: "31-lokman-suresi", 32: "32-secde-suresi", 33: "33-ahzab-suresi",
        34: "34-sebe-suresi", 35: "35-fatir-suresi", 36: "36-yasin-suresi",
        37: "37-saffat-suresi", 38: "38-sad-suresi", 39: "39-zumer-suresi",
        40: "40-mumin-suresi", 41: "41-fussilet-suresi", 42: "42-sura-suresi",
        43: "43-zuhruf-suresi", 44: "44-duhan-suresi", 45: "45-casiye-suresi",
        46: "46-ahkaf-suresi", 47: "47-muhammed-suresi", 48: "48-fetih-suresi",
        49: "49-hucurat-suresi", 50: "50-kaf-suresi", 51: "51-zariyat-suresi",
        52: "52-tur-suresi", 53: "53-necm-suresi", 54: "54-kamer-suresi",
        55: "55-rahman-suresi", 56: "56-vakia-suresi", 57: "57-hadid-suresi",
        58: "58-mucadele-suresi", 59: "59-hasr-suresi", 60: "60-mumtehine-suresi",
        61: "61-saff-suresi", 62: "62-cuma-suresi", 63: "63-munafikun-suresi",
        64: "64-tegabun-suresi", 65: "65-talak-suresi", 66: "66-tahrim-suresi",
        67: "67-mulk-suresi", 68: "68-kalem-suresi", 69: "69-hakka-suresi",
        70: "70-mearic-suresi", 71: "71-nuh-suresi", 72: "72-cin-suresi",
        73: "73-muzzemmil-suresi", 74: "74-muddessir-suresi", 75: "75-kiyamet-suresi",
        76: "76-nsan-suresi", 77: "77-murselat-suresi", 78: "78-nebe-suresi",
        79: "79-naziat-suresi", 80: "80-abese-suresi", 81: "81-tekvir-suresi",
        82: "82-nfitar-suresi", 83: "83-mutaffifin-suresi", 84: "84-nsikak-suresi",
        85: "85-buruc-suresi", 86: "86-tarik-suresi", 87: "87-ala-suresi",
        88: "88-gasiye-suresi", 89: "89-fecr-suresi", 90: "90-beled-suresi",
        91: "91-sems-suresi", 92: "92-leyl-suresi", 93: "93-duha-suresi",
        94: "94-nsirah-suresi", 95: "95-tin-suresi", 96: "96-alak-suresi",
        97: "97-kadir-suresi", 98: "98-beyyine-suresi", 99: "99-zilzal-suresi",
        100: "100-adiyat-suresi", 101: "101-karia-suresi", 102: "102-tekasur-suresi",
        103: "103-asr-suresi", 104: "104-humeze-suresi", 105: "105-fil-suresi",
        106: "106-kureys-suresi", 107: "107-maun-suresi", 108: "108-kevser-suresi",
        109: "109-kafirun-suresi", 110: "110-nasr-suresi", 111: "111-tebbet-suresi",
        112: "112-hlas-suresi", 113: "113-felak-suresi", 114: "114-nas-suresi",
    }

    headers = {
        'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36',
        'Accept-Language': 'tr-TR,tr;q=0.9',
        'Referer': 'https://kuran.diyanet.gov.tr/Tefsir',
    }

    # Sayfa ID haritası dosyası
    map_file = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'uploads', 'tefsir', 'tr', 'diyanet_kuranyolu', 'page_map.json')
    
    page_map = {}
    if os.path.exists(map_file):
        with open(map_file, 'r', encoding='utf-8') as f:
            page_map = json.load(f)
    
    # Thread kilitleri
    print_lock = threading.Lock()
    page_map_lock = threading.Lock()

    def extract_grid_links(soup):
        links = []
        max_page_id = 0
        grid = soup.find('div', class_='verses-grid')
        if not grid:
            return links, max_page_id
        for a in grid.find_all('a', class_='verse-number'):
            href = a.get('href', '')
            text = a.get_text(strip=True)
            if not href or not text:
                continue
            parts = href.split('/')
            page_id = 0
            for p in parts:
                if p.isdigit():
                    page_id = int(p)
                    break
            if page_id > max_page_id:
                max_page_id = page_id
            m = re.match(r'^(\d+)(?:-(\d+))?$', text)
            if m:
                start = int(m.group(1))
                end = int(m.group(2)) if m.group(2) else start
                ayahs = list(range(start, end + 1))
                full_url = f"https://kuran.diyanet.gov.tr{href}"
                links.append((ayahs, full_url))
        return links, max_page_id

    cumulative_offset = [0] * 115
    for i in range(1, 115):
        cumulative_offset[i] = cumulative_offset[i-1] + AYAH_COUNTS[i-1]

    print("=" * 60)
    print("Diyanet Kur'an Yolu Tefsiri Scraper v6 (5 Parallel Workers)")
    print("Doğrudan sayfa ID hesaplama ve çoklu iş parçacığı")
    print("=" * 60)
    
    # ─── ADIM 1: Tüm surelerin ayet haritasını oluştur (5 Thread) ───
    def build_map_for_surah(surah):
        surah_key = str(surah)
        with page_map_lock:
            if surah_key in page_map and len(page_map[surah_key]) > 0:
                return
        
        slug = SURAH_SLUGS[surah]
        first_page_id = cumulative_offset[surah - 1] + 1
        url = f"https://kuran.diyanet.gov.tr/tefsir/{slug}/{first_page_id}/1-ayet-tefsiri"
        
        try:
            resp = requests.get(url, headers=headers, timeout=15)
            if resp.status_code != 200:
                with print_lock:
                    print(f"  ✗ Sure {surah}: HTTP {resp.status_code}")
                return
                
            soup = BeautifulSoup(resp.content, 'html.parser')
            links, max_pid = extract_grid_links(soup)
            
            if links:
                with page_map_lock:
                    page_map[surah_key] = [(ayahs, u) for ayahs, u in links]
                    total_ayahs_found = sum(len(a) for a, _ in links)
                    with open(map_file, 'w', encoding='utf-8') as f:
                        json.dump(page_map, f, ensure_ascii=False, indent=2)
                with print_lock:
                    print(f"  ✓ Sure {surah} ({slug}): {len(links)} sayfa, {total_ayahs_found} ayet haritası çıkarıldı")
            else:
                with print_lock:
                    print(f"  ✗ Sure {surah}: Grid bulunamadı!")
        except Exception as e:
            with print_lock:
                print(f"  ✗ Sure {surah}: Hata - {e}")

    if not page_map or len(page_map) < 114:
        print("\n📋 Tüm surelerin ayet haritaları oluşturuluyor...")
        with ThreadPoolExecutor(max_workers=5) as executor:
            executor.map(build_map_for_surah, range(1, 115))
        
        with open(map_file, 'w', encoding='utf-8') as f:
            json.dump(page_map, f, ensure_ascii=False, indent=2)
        print(f"\n📋 Harita tamamlandı: {len(page_map)} sure")
    else:
        print(f"\n📋 Mevcut harita yüklendi: {len(page_map)} sure")
    
    # ─── ADIM 2: Haritadaki linkleri kullanarak tefsir çek (5 Thread) ───
    print("\n" + "=" * 60)
    print("Tefsir verileri indiriliyor (5 parallel threads)...")
    print("=" * 60)
    
    def download_tafsir_for_surah(surah):
        surah_key = str(surah)
        if surah_key not in page_map:
            with print_lock:
                print(f"⚠ Sure {surah} haritası bulunamadı, atlanıyor...")
            return
            
        out_file = os.path.join(output_dir, f"{surah}.json")
        total_ayahs = AYAH_COUNTS[surah - 1]
        slug = SURAH_SLUGS[surah]
        
        # Yerel meal verilerini yükle (tefsir boş çıkarsa kullanmak için)
        meal_dir = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'uploads', 'quran_data', 'tr', 'diyanet', 'text')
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
        
        surah_data = []
        scraped_ayahs = set()
        
        if os.path.exists(out_file):
            try:
                with open(out_file, 'r', encoding='utf-8') as f:
                    existing = json.load(f)
                    surah_data = existing.get('ayahs', [])
                    for item in surah_data:
                        scraped_ayahs.add(item['ayah'])
            except:
                pass
        
        if len(scraped_ayahs) >= total_ayahs:
            with print_lock:
                print(f"✓ Sure {surah} tamamlanmış, atlanıyor...")
            return
        
        entries = page_map[surah_key]
        with print_lock:
            print(f"▶ Sure {surah} ({slug}) başlatıldı — {len(entries)} tefsir sayfası, {len(scraped_ayahs)}/{total_ayahs} ayet mevcut")
        
        # Her thread kendi requests Session nesnesini kullanır
        session = requests.Session()
        session.headers.update(headers)
        
        for ayah_nums, url in entries:
            if all(a in scraped_ayahs for a in ayah_nums):
                continue
            
            label = f"{ayah_nums[0]}" if len(ayah_nums) == 1 else f"{ayah_nums[0]}-{ayah_nums[-1]}"
            
            try:
                resp = session.get(url, timeout=15)
                if resp.status_code != 200 or resp.url.rstrip('/') == "https://kuran.diyanet.gov.tr":
                    with print_lock:
                        print(f"  ✗ Sure {surah} Ayet {label}: erişilemedi (HTTP {resp.status_code})")
                    continue
                
                soup = BeautifulSoup(resp.content, 'html.parser')
                tefsir_div = soup.find('div', class_='tefsir-text')
                text_content = ""
                
                if tefsir_div:
                    blocks = [p.get_text(strip=True) for p in tefsir_div.find_all('p') if p.get_text(strip=True)]
                    text_content = "\n\n".join(blocks)
                else:
                    for sec in soup.find_all('div', class_='content-section'):
                        h2 = sec.find('h2', class_='section-title')
                        if h2 and 'Tefsir' in h2.get_text(strip=True):
                            blocks = [p.get_text(strip=True) for p in sec.find_all('p') if p.get_text(strip=True)]
                            text_content = "\n\n".join(blocks)
                            break
                
                if text_content.strip():
                    for ayah in ayah_nums:
                        if ayah not in scraped_ayahs:
                            surah_data.append({"ayah": ayah, "surah": surah, "text": text_content.strip()})
                            scraped_ayahs.add(ayah)
                    with print_lock:
                        print(f"  ✓ Sure {surah} Ayet {label} ({len(text_content)} kar.)")
                    
                    # Güvenli atomik yazma işlemi
                    temp_file = out_file + ".tmp"
                    with open(temp_file, 'w', encoding='utf-8') as f:
                        json.dump({"ayahs": sorted(surah_data, key=lambda x: x['ayah'])}, f, ensure_ascii=False, indent=4)
                    os.replace(temp_file, out_file)
                else:
                    filled_count = 0
                    for ayah in ayah_nums:
                        if ayah not in scraped_ayahs:
                            meal_txt = meals.get(ayah, "")
                            surah_data.append({"ayah": ayah, "surah": surah, "text": meal_txt})
                            scraped_ayahs.add(ayah)
                            filled_count += 1
                    with print_lock:
                        print(f"  ✓ Sure {surah} Ayet {label}: tefsir boş, meal ile dolduruldu ({filled_count} ayet)")
                    
                    # Güvenli atomik yazma işlemi
                    temp_file = out_file + ".tmp"
                    with open(temp_file, 'w', encoding='utf-8') as f:
                        json.dump({"ayahs": sorted(surah_data, key=lambda x: x['ayah'])}, f, ensure_ascii=False, indent=4)
                    os.replace(temp_file, out_file)
                
                time.sleep(0.5)
            except Exception as e:
                with print_lock:
                    print(f"  ✗ Sure {surah} Ayet {label}: {e}")
                time.sleep(1)
        
        with print_lock:
            print(f"  ── Sure {surah} BİTTİ: {len(scraped_ayahs)}/{total_ayahs} ayet tamamlandı")

    with ThreadPoolExecutor(max_workers=5) as executor:
        executor.map(download_tafsir_for_surah, range(1, 115))

if __name__ == "__main__":
    scrape_diyanet_tafsir()

