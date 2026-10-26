import traceback
import sys

try:
    with open('/home/veysitasci/Masaüstü/backend/test_network.log', 'w') as f:
        f.write("Script started...\n")
        try:
            import requests
            f.write("Successfully imported requests\n")
        except ImportError as e:
            f.write(f"ImportError: {e}\n")
            
        import urllib.request
        f.write("Imported urllib.request fallback\n")
            
        # Test connection
        try:
            url = "https://tafsir.app/get.php?src=saadi&s=1&a=1&ver=1"
            f.write(f"Connecting to {url}...\n")
            
            if 'requests' in sys.modules:
                resp = requests.get(url, timeout=10)
                f.write(f"Requests Status: {resp.status_code}\n")
                f.write(f"Requests Content: {resp.text[:300]}\n")
            else:
                req = urllib.request.Request(url, headers={'User-Agent': 'Mozilla/5.0'})
                with urllib.request.urlopen(req, timeout=10) as response:
                    content = response.read().decode('utf-8')
                    f.write(f"Urllib Content: {content[:300]}\n")
        except Exception as conn_err:
            f.write(f"Connection Exception: {type(conn_err).__name__} - {conn_err}\n")
            f.write(traceback.format_exc())
            
except Exception as outer_err:
    print(f"Outer exception: {outer_err}")
