import os
import urllib.request
import json
import time
import threading
from concurrent.futures import ThreadPoolExecutor

base_path = '/home/veysitasci/Masaüstü/backend/uploads/tefsir'

sources = {
    'ar/jalalayn': {
        'single_name': 'jalalayn.json',
        'url': 'https://cdn.jsdelivr.net/gh/fawazahmed0/quran-api@1/editions/ara-jalaladdinalmah.json',
        'type': 'fawazahmed'
    },
    'ar/muyassar': {
        'single_name': 'muyassar.json',
        'url_pattern': 'https://raw.githubusercontent.com/spa5k/tafsir_api/main/tafsir/ar-tafsir-muyassar/{surah}.json',
        'type': 'spa5k_surahs'
    }
}

def download_url(url):
    req = urllib.request.Request(
        url, 
        headers={'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64)'}
    )
    with urllib.request.urlopen(req, timeout=20) as response:
        return response.read()

def process_fawazahmed_source(lang_dir, single_name, url):
    print(f"Downloading from {url}...")
    content = download_url(url)
    data = json.loads(content.decode('utf-8'))
    
    # Save the single full JSON file
    single_file_path = os.path.join(lang_dir, single_name)
    with open(single_file_path, 'w', encoding='utf-8') as f:
        json.dump(data, f, ensure_ascii=False, indent=4)
    print(f"Saved full JSON to {single_file_path}")
    
    # Also save as modular surah-by-surah JSONs in text/ folder
    edition_dir = single_name.replace('.json', '')
    surah_dir = os.path.join(lang_dir, edition_dir, 'text')
    os.makedirs(surah_dir, exist_ok=True)
    
    # Group verses by surah (chapter)
    surahs_data = {}
    for verse in data.get('quran', []):
        ch = verse.get('chapter')
        v_num = verse.get('verse')
        text = verse.get('text', '')
        if ch not in surahs_data:
            surahs_data[ch] = []
        surahs_data[ch].append({
            'ayah': v_num,
            'surah': ch,
            'text': text
        })
        
    for ch, ayahs in surahs_data.items():
        surah_file = os.path.join(surah_dir, f"{ch}.json")
        with open(surah_file, 'w', encoding='utf-8') as f:
            json.dump({'ayahs': ayahs}, f, ensure_ascii=False, indent=4)
            
    print(f"Saved {len(surahs_data)} modular surah JSONs to {surah_dir}")

def process_spa5k_surahs_source(lang_dir, single_name, url_pattern):
    edition_dir = single_name.replace('.json', '')
    surah_dir = os.path.join(lang_dir, edition_dir, 'text')
    os.makedirs(surah_dir, exist_ok=True)
    
    full_quran = []
    print(f"Downloading 114 surah files for {edition_dir} in 10 parallel threads...")
    
    full_quran_lock = threading.Lock()
    print_lock = threading.Lock()
    
    def download_surah(surah):
        url = url_pattern.format(surah=surah)
        success = False
        retries = 3
        while retries > 0 and not success:
            try:
                content = download_url(url)
                surah_data = json.loads(content.decode('utf-8'))
                
                # Save individual surah file
                surah_file = os.path.join(surah_dir, f"{surah}.json")
                with open(surah_file, 'w', encoding='utf-8') as f:
                    json.dump(surah_data, f, ensure_ascii=False, indent=4)
                
                # Accumulate for full single file
                local_ayahs = []
                for ayah in surah_data.get('ayahs', []):
                    local_ayahs.append({
                        'chapter': surah,
                        'verse': ayah.get('ayah'),
                        'text': ayah.get('text', '')
                    })
                
                with full_quran_lock:
                    full_quran.extend(local_ayahs)
                success = True
            except Exception as e:
                retries -= 1
                with print_lock:
                    print(f"Error fetching surah {surah}, retrying ({retries} left): {e}")
                time.sleep(1)
        if not success:
            raise Exception(f"Failed to fetch surah {surah} after multiple retries.")

    # 10 workers
    with ThreadPoolExecutor(max_workers=10) as executor:
        executor.map(download_surah, range(1, 115))
        
    # Sort accumulated full Quran before writing to ensure correct order
    full_quran.sort(key=lambda x: (x['chapter'], x['verse']))
            
    # Save the single full JSON file
    single_file_path = os.path.join(lang_dir, single_name)
    with open(single_file_path, 'w', encoding='utf-8') as f:
        json.dump({'quran': full_quran}, f, ensure_ascii=False, indent=4)
    print(f"Saved full JSON to {single_file_path}")
    print(f"Saved 114 modular surah JSONs to {surah_dir}")

def run_download():
    print("=" * 60)
    print("Arabic Tafsir Downloader - 10 Parallel Workers")
    print("=" * 60)
    for path_key, info in sources.items():
        lang, edition_folder = path_key.split('/')
        lang_dir = os.path.join(base_path, lang)
        os.makedirs(lang_dir, exist_ok=True)
        
        print(f"\n--- Processing {path_key} ---")
        try:
            if info['type'] == 'fawazahmed':
                process_fawazahmed_source(lang_dir, info['single_name'], info['url'])
            elif info['type'] == 'spa5k_surahs':
                process_spa5k_surahs_source(lang_dir, info['single_name'], info['url_pattern'])
            print(f"Successfully processed {path_key}")
        except Exception as e:
            print(f"Failed to process {path_key}: {e}")

if __name__ == "__main__":
    run_download()
