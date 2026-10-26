import urllib.request
import json

try:
    url = "https://api.alquran.cloud/v1/ayah/3:56/tr.diyanet"
    req = urllib.request.Request(url, headers={'User-Agent': 'Mozilla/5.0'})
    with urllib.request.urlopen(req, timeout=10) as resp:
        data = json.loads(resp.read().decode('utf-8'))
        print("ONLINE API:", data['data']['text'])
except Exception as e:
    print("ERROR:", e)
