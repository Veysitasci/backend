import urllib.request
import os
import json
import time
import ssl

# Bypass SSL certificate verification for problematic servers
ssl_context = ssl._create_unverified_context()

# Target directory
base_dir = "/home/veysitasci/Masaüstü/backend/uploads/esmahusna"
os.makedirs(base_dir, exist_ok=True)

# Sources configuration
# audio: Islamicity (Primary)
# audio-1: Archive.org Collection A
# audio-2: Archive.org Collection B
SOURCES = {
    "audio": {
        "name": "Islamicity",
        "base_url": "https://www.islamicity.org/mediaassets/MP3/other/covers/99-names-of-Allah/",
        "allah_filename": "000.mp3",
        "pattern": "{num:03d}.mp3",
        "shift": 0 # API 1 (Ar-Rahman) is Remote 001.mp3
    },
    "audio-1": {
        "name": "Archive.org Collection A",
        "base_url": "https://archive.org/download/AsmaUlHusna99NamesOfAllahInArabicComplete/",
        "allah_filename": "01.mp3",
        "pattern": "{num:02d}.mp3",
        "shift": -1 # API 1 (Ar-Rahman) is Remote 02.mp3
    },
    "audio-2": {
        "name": "Archive.org Collection B",
        "base_url": "https://archive.org/download/Asma-ul-Husna-99-Names-Of-Allah/",
        "allah_filename": "01.mp3",
        "pattern": "{num:02d}.mp3",
        "shift": -1 # API 1 (Ar-Rahman) is Remote 02.mp3
    }
}

headers = {
    'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/91.0.4472.124 Safari/537.36',
}

def is_html(filepath):
    try:
        with open(filepath, 'rb') as f:
            chunk = f.read(512).lower()
            return b'<!doctype' in chunk or b'<html' in chunk or b'<head' in chunk
    except:
        return False

def download_file(url, local_path, referer, retries=3):
    # Check if exists and is valid (> 10KB and not HTML)
    if os.path.exists(local_path):
        if os.path.getsize(local_path) > 10240 and not is_html(local_path):
            return True
        else:
            print(f"File {os.path.basename(local_path)} is corrupted or invalid. Re-downloading...")
            os.remove(local_path)
    
    # Retry loop
    for attempt in range(retries):
        try:
            req_headers = headers.copy()
            req_headers['Referer'] = referer
            req = urllib.request.Request(url, headers=req_headers)
            
            with urllib.request.urlopen(req, context=ssl_context, timeout=20) as response:
                if response.status != 200:
                    time.sleep(2)
                    continue
                
                content = response.read()
                if len(content) < 10240:
                    time.sleep(2)
                    continue
                
                if b'<!doctype' in content.lower()[:512] or b'<html' in content.lower()[:512]:
                    time.sleep(2)
                    continue
                    
                with open(local_path, 'wb') as f:
                    f.write(content)
                return True
        except Exception as e:
            print(f"Attempt {attempt+1} failed for {url}: {e}")
            time.sleep(3)
            
    return False

# 1. Fetch metadata
api_url = "https://asmaul-husna-api-coral.vercel.app/api/asmaul-husna"
try:
    print(f"Fetching data from {api_url}...")
    req = urllib.request.Request(api_url, headers=headers)
    with urllib.request.urlopen(req, context=ssl_context) as response:
        data = json.loads(response.read().decode())
    results = data.get("results", [])
    print(f"Found {len(results)} attributes.")
except Exception as e:
    print(f"Error fetching API: {e}")
    exit(1)

for folder_name, config in SOURCES.items():
    target_path = os.path.join(base_dir, folder_name)
    os.makedirs(target_path, exist_ok=True)
    print(f"\n--- Processing Source: {folder_name} ({config['name']}) ---")

    # Download Allah (01.mp3)
    allah_file = os.path.join(target_path, "01.mp3")
    allah_url = f"{config['base_url']}{config['allah_filename']}"
    
    print(f"Handling Allah (01.mp3)...")
    if download_file(allah_url, allah_file, config['base_url']):
        print(f"01.mp3 (Allah) ready.")
    else:
        print(f"Failed to get Allah for {folder_name}.")

    # Download Attributes (02-99)
    for entry in results[:98]:
        api_num = entry.get("number") # 1 (Ar-Rahman)
        local_num = api_num + 1 # 2 (Ar-Rahman)
        local_filename = f"{local_num:02d}.mp3"
        local_filepath = os.path.join(target_path, local_filename)

        remote_num = api_num + 1 if config['shift'] == -1 else api_num
        remote_filename = config['pattern'].format(num=remote_num)
        url = f"{config['base_url']}{remote_filename}"
        
        print(f"Handling {local_filename} (from {remote_filename})...")
        if download_file(url, local_filepath, config['base_url']):
            pass
        else:
            print(f"Failed to download {local_filename}")
        
        time.sleep(1.5) # Increased for stability

print("\nAll tasks complete.")
