import urllib.request
import traceback

url = 'https://cdn.jsdelivr.net/gh/fawazahmed0/quran-api@1/editions/tur_elmalilihamdiya.json'
print("Starting connection test...")
try:
    req = urllib.request.Request(url, headers={'User-Agent': 'Mozilla/5.0'})
    with urllib.request.urlopen(req, timeout=10) as response:
        print(f"Status: {response.status}")
        data = response.read()
        print(f"Read {len(data)} bytes successfully.")
except Exception as e:
    print(f"Connection failed: {e}")
    traceback.print_exc()
