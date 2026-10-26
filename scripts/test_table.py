import requests
from bs4 import BeautifulSoup

url = "https://www.kuranvemeali.com/tefsir_bul?sure=bakara&ayet=&limit=15&sayfa=30"
headers = {
    'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36',
}
resp = requests.get(url, headers=headers)
soup = BeautifulSoup(resp.content, 'html.parser')
table = soup.find('table', class_='tefsir')

with open('/home/veysitasci/Masaüstü/backend/test_table.log', 'w', encoding='utf-8') as f:
    f.write(f"Status Code: {resp.status_code}\n")
    if table:
        f.write(f"Table found!\n")
        f.write(str(table)[:1000])
    else:
        f.write("Table NOT found!\n")
