import urllib.request
import os

headers = {
    'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/91.0.4472.124 Safari/537.36',
    'Referer': 'https://www.islamicity.org/',
}

base_url = "https://www.islamicity.org/mediaassets/MP3/other/covers/99-names-of-Allah/"
test_files = ["000.mp3", "00.mp3", "Allah.mp3", "01.mp3", "99.mp3"]

for f in test_files:
    url = f"{base_url}{f}?v06092021"
    print(f"Testing {url}...")
    try:
        req = urllib.request.Request(url, headers=headers)
        with urllib.request.urlopen(req) as response:
            if response.status == 200:
                print(f"SUCCESS: {f} exists!")
                # Download first 100 bytes to check if it's really an MP3
                data = response.read(100)
                if data.startswith(b'ID3') or data.startswith(b'\xff\xfb'):
                    print(f"CONFIRMED: {f} is an MP3.")
    except Exception as e:
        print(f"FAILED: {f} - {e}")
