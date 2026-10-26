import os
import json
import time
import requests
import argparse
from concurrent.futures import ThreadPoolExecutor
import threading

# 114 Surahs and their ayah counts
AYAH_COUNTS = [
    7, 286, 200, 176, 120, 165, 206, 75, 129, 109, 123, 111, 43, 52, 99, 128, 111, 110, 98, 135,
    112, 78, 118, 64, 77, 227, 93, 88, 69, 60, 34, 30, 73, 54, 45, 83, 182, 88, 75, 85,
    54, 53, 89, 59, 37, 35, 38, 29, 18, 45, 60, 49, 62, 55, 78, 96, 29, 22, 24, 13,
    14, 11, 11, 18, 12, 12, 30, 52, 52, 44, 28, 28, 20, 56, 40, 31, 50, 40, 46, 42,
    29, 19, 36, 25, 22, 17, 19, 26, 30, 20, 15, 21, 11, 8, 8, 19, 5, 8, 8, 11,
    11, 8, 3, 9, 5, 4, 7, 3, 6, 3, 5, 4, 5, 6
]

SOURCES = {
    'muyassar': {
        'name': 'تفسير الميسر',
        'authors': ['نخبة من العلماء'],
        'edition': 'muyassar'
    },
    'saadi': {
        'name': 'تفسير السعدي',
        'authors': ['عبد الرحمن بن ناصر السعدي'],
        'edition': 'saadi'
    },
    'ibn-katheer': {
        'name': 'تفسير ابن كثير',
        'authors': ['إسماعيل بن عمر بن كثير'],
        'edition': 'ibn-katheer'
    },
    'tabari': {
        'name': 'تفسير الطبري',
        'authors': ['محمد بن جرير الطبري'],
        'edition': 'tabari'
    },
    'qurtubi': {
        'name': 'تفسير القرطبي',
        'authors': ['محمد بن أحمد القرطبي'],
        'edition': 'qurtubi'
    },
    'baghawi': {
        'name': 'تفسير البغوي',
        'authors': ['الحسين بن مسعود البغوي'],
        'edition': 'baghawi'
    }
}

headers = {
    'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36',
    'Accept': 'application/json, text/plain, */*',
    'Accept-Language': 'ar,en-US;q=0.9,en;q=0.8',
    'Origin': 'https://tafsir.app',
    'Referer': 'https://tafsir.app/'
}

def scrape_source(source_key):
    if source_key not in SOURCES:
        print(f"Unknown source: {source_key}")
        return

    source_info = SOURCES[source_key]
    print("=" * 60)
    print(f"Scraping Tafsir: {source_info['name']} ({source_key})")
    print(f"Target Directory: uploads/tefsir/ar/{source_key}/text/")
    print("=" * 60)

    base_dir = os.path.dirname(os.path.abspath(__file__))
    output_dir = os.path.join(base_dir, 'uploads', 'tefsir', 'ar', source_key, 'text')
    os.makedirs(output_dir, exist_ok=True)

    print_lock = threading.Lock()

    def download_surah(surah):
        total_ayahs = AYAH_COUNTS[surah - 1]
        out_file = os.path.join(output_dir, f"{surah}.json")

        # Load existing data for resume capability
        surah_data = {}
        if os.path.exists(out_file):
            try:
                with open(out_file, 'r', encoding='utf-8') as f:
                    existing = json.load(f)
                    for item in existing.get('ayahs', []):
                        surah_data[item['ayah']] = item
            except Exception as e:
                with print_lock:
                    print(f"  ⚠ Error reading {surah}.json, rewriting... {e}")

        # Check if already complete
        if len(surah_data) >= total_ayahs:
            with print_lock:
                print(f"✓ Surah {surah} already complete, skipping.")
            return

        with print_lock:
            print(f"▶ Surah {surah} started — {len(surah_data)}/{total_ayahs} ayahs done.")

        session = requests.Session()
        session.headers.update(headers)

        ayah = 1
        while ayah <= total_ayahs:
            # If this ayah was already filled by a previous grouped request, skip it
            if ayah in surah_data:
                ayah += 1
                continue

            url = f"https://tafsir.app/get.php?src={source_key}&s={surah}&a={ayah}&ver=1"
            
            success = False
            retries = 3
            while retries > 0 and not success:
                try:
                    resp = session.get(url, timeout=15)
                    if resp.status_code == 200:
                        try:
                            res_json = resp.json()
                        except ValueError:
                            # Sometimes API returns raw string or HTML on error
                            res_json = {"data": resp.text}

                        data_text = res_json.get('data', '').strip()
                        
                        # Handle group verses (e.g. ayahs_start=1, count=6)
                        ayahs_start = res_json.get('ayahs_start')
                        count = res_json.get('count')
                        
                        if ayahs_start is not None and count is not None and count > 1:
                            # Grouped verse text
                            start_val = int(ayahs_start)
                            end_val = start_val + int(count) - 1
                            
                            with print_lock:
                                print(f"  ℹ Surah {surah}: Grouped verses {start_val}-{end_val} found.")
                            
                            for a_num in range(start_val, min(end_val + 1, total_ayahs + 1)):
                                surah_data[a_num] = {
                                    "ayah": a_num,
                                    "surah": surah,
                                    "text": data_text
                                }
                        else:
                            # Single verse text
                            surah_data[ayah] = {
                                "ayah": ayah,
                                "surah": surah,
                                "text": data_text
                            }

                        success = True
                    else:
                        with print_lock:
                            print(f"  ⚠ Surah {surah} Ayah {ayah}: HTTP {resp.status_code}")
                        retries -= 1
                        time.sleep(1)
                except Exception as e:
                    with print_lock:
                        print(f"  ⚠ Surah {surah} Ayah {ayah} Exception: {e}")
                    retries -= 1
                    time.sleep(1)
            
            if not success:
                with print_lock:
                    print(f"  ✗ Failed to download Surah {surah} Ayah {ayah} after retries.")
                # Put a placeholder or empty string to keep validation intact
                surah_data[ayah] = {
                    "ayah": ayah,
                    "surah": surah,
                    "text": ""
                }
            
            # Save incrementally
            temp_file = out_file + ".tmp"
            with open(temp_file, 'w', encoding='utf-8') as f:
                json.dump({"ayahs": sorted(list(surah_data.values()), key=lambda x: x['ayah'])}, f, ensure_ascii=False, indent=4)
            os.replace(temp_file, out_file)

            # Move to next ayah
            ayah += 1

        with print_lock:
            print(f"✓ Surah {surah} complete: {len(surah_data)}/{total_ayahs} ayahs.")

    # Run in 10 parallel threads
    with ThreadPoolExecutor(max_workers=10) as executor:
        executor.map(download_surah, range(1, 115))

    # Create/Update main.json
    print(f"\n📋 Creating main.json for {source_key}...")
    diyanet_main = os.path.join(base_dir, 'uploads', 'tefsir', 'tr', 'diyanet_kuranyolu', 'main.json')
    source_main = os.path.join(base_dir, 'uploads', 'tefsir', 'ar', source_key, 'main.json')
    
    metadata = {
        "source": source_info['name'],
        "authors": source_info['authors'],
        "language": "ar",
        "edition": source_info['edition'],
        "base_url": "https://tafsir.app",
        "total_surahs": 114,
        "total_ayahs": 6236,
        "data_dir": "text/",
        "file_format": "{surah_number}.json",
        "schema": {
            "ayahs": [
                {
                    "ayah": "int - Ayet numarası",
                    "surah": "int - Sure numarası",
                    "text": "string - Tefsir metni"
                }
            ]
        }
    }
    
    if os.path.exists(diyanet_main):
        try:
            with open(diyanet_main, 'r', encoding='utf-8') as f:
                diyanet_data = json.load(f)
            metadata["surahs"] = diyanet_data.get("surahs", [])
        except Exception as e:
            print(f"⚠ Could not read surah list from Diyanet main.json: {e}")

    os.makedirs(os.path.dirname(source_main), exist_ok=True)
    with open(source_main, 'w', encoding='utf-8') as f:
        json.dump(metadata, f, ensure_ascii=False, indent=4)
    print(f"✓ Created {source_main} successfully.")

def main():
    parser = argparse.ArgumentParser(description="Tafsir.app Arabic Tafsir Scraper with 10 Parallel Workers")
    parser.add_argument(
        '-s', '--source', 
        choices=['muyassar', 'saadi', 'ibn-katheer', 'tabari', 'qurtubi', 'baghawi', 'all'], 
        default='all',
        help="Specify which tafsir source to download (default: all)"
    )
    args = parser.parse_args()

    if args.source == 'all':
        print("Starting scraping for all 6 sources...")
        for source_key in SOURCES.keys():
            scrape_source(source_key)
            print("\n" + "="*80 + "\n")
    else:
        scrape_source(args.source)

if __name__ == "__main__":
    main()
