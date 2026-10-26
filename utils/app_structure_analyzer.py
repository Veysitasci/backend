import os
import re
import json

FALLBACK_STRUCTURE = {
  "mobil": {
    "menu_navigation": [
      { "label": "Kur'an-ı Kerim", "route": "/(tabs)/quran", "description": "Okuma ve dinleme" },
      { "label": "Namaz Vakitleri", "route": "/(tabs)/namaz", "description": "Vakit takibi" },
      { "label": "Tespih", "route": "/tespih", "description": "Dijital tespih" },
      { "label": "Dualar", "route": "/dua", "description": "Günlük dualar" },
      { "label": "Kıble", "route": "/qibla", "description": "Kıble yönü" },
      { "label": "Hatim", "route": "/hatim", "description": "Hatim takibi" },
      { "label": "Hac & Umre", "route": "/hac-umre", "description": "Rehber ve dualar" },
      { "label": "Dini Günler", "route": "/religious-days", "description": "Kandil ve bayramlar" },
      { "label": "Ramazan", "route": "/ramadan", "description": "İmsakiye ve takip" },
      { "label": "Kaza Namazları", "route": "/kaza-namaz", "description": "Kaza takibi" },
      { "label": "Günlük İçerik", "route": "/daily-content", "description": "Ayet, hadis, söz" },
      { "label": "Esmâ-ül Hüsnâ", "route": "/esma-ul-husna", "description": "Allah'ın 99 ismi" },
      { "label": "Kütüphane", "route": "/library", "description": "İslami kitaplar" },
      { "label": "Hadis", "route": "/hadith", "description": "70 dilde hadis koleksiyonu" },
      { "label": "Ruh Analizi", "route": "__sentiment__", "description": "Ruh haline göre içerik" },
      { "label": "İslam Tarihi", "route": "/islamic-history", "description": "İnteraktif tarih haritası" },
      { "label": "Sanal Müze", "route": "/museum-history", "description": "Dünya sanat eserleri" },
      { "label": "Oyunlar", "route": "/games", "description": "İslami eğitici oyunlar" },
      { "label": "Sure Eşleştirme", "route": "/game-surah-puzzle", "description": "Arapça sure eşleştirme ve bulmaca oyunu" },
      { "label": "Abdest Sıralama", "route": "/game-wudu-order", "description": "Abdest adımları oyunu" },
      { "label": "Esma Eşleştirme", "route": "/game-esma-match", "description": "99 isim eşleştirme" },
      { "label": "Etkinlikler", "route": "/(tabs)/activities", "description": "Yaklaşan etkinlikler" },
      { "label": "Galeri", "route": "/(tabs)/activities?openGallery=true", "description": "Fotoğraflar" },
      { "label": "Topluluk", "route": "/community", "description": "Üyeler" },
      { "label": "Forum", "route": "/forum", "description": "Tartışmalar" },
      { "label": "Bülten", "route": "/newsletter", "description": "Makale ve haberler" },
      { "label": "Duyurular", "route": "/announcements", "description": "Son haberler" },
      { "label": "Zekat Hesaplayıcı", "route": "/zakat", "description": "Zekatını hesapla" },
      { "label": "İstatistiklerim", "route": "/statistics", "description": "İlerlemen" },
      { "label": "Hava Durumu", "route": "/weather", "description": "Güncel hava" }
    ],
    "screens": [
      { "name": "quran", "file_path": "(tabs)/quran.tsx", "description": "Kur'an-ı Kerim okuma ve dinleme ekranı", "label": "Kur'an-ı Kerim" },
      { "name": "namaz", "file_path": "(tabs)/namaz.tsx", "description": "Namaz vakitleri takibi ekranı", "label": "Namaz Vakitleri" },
      { "name": "tespih", "file_path": "tespih.tsx", "description": "Dijital zikirmatik ve tesbih çekme ekranı", "label": "Tespih" },
      { "name": "dua", "file_path": "dua.tsx", "description": "Cevşen, günlük dualar ve zikir rehberi ekranı", "label": "Dualar" },
      { "name": "qibla", "file_path": "qibla.tsx", "description": "Pusula yardımıyla kıble yönü tayini ekranı", "label": "Kıble" },
      { "name": "hatim", "file_path": "hatim.tsx", "description": "Hatim grupları oluşturma ve takip etme ekranı", "label": "Hatim Takibi" },
      { "name": "hac-umre", "file_path": "hac-umre.tsx", "description": "Hac ve Umre ibadet rehberi, dualar ve kurallar", "label": "Hac & Umre" },
      { "name": "religious-days", "file_path": "religious-days.tsx", "description": "Hicri takvim, kandil günleri ve bayramlar ekranı", "label": "Dini Günler" },
      { "name": "ramadan", "file_path": "ramadan.tsx", "description": "Ramazan imsakiyesi, iftar sayacı ve günlük hedefler", "label": "Ramazan" },
      { "name": "kaza-namaz", "file_path": "kaza-namaz.tsx", "description": "Kaza namazı ve oruç takibi ekranı", "label": "Kaza Namazları" },
      { "name": "daily-content", "file_path": "daily-content.tsx", "description": "Günün ayeti, hadisi ve dini söz paylaşım ekranı", "label": "Günlük İçerik" },
      { "name": "esma-ul-husna", "file_path": "esma-ul-husna.tsx", "description": "Allah'ın 99 ismi, anlamları ve faziletleri ekranı", "label": "Esmâ-ül Hüsnâ" },
      { "name": "library", "file_path": "library.tsx", "description": "İslami e-kitap, PDF, EPUB ve makale kütüphanesi", "label": "Kütüphane" },
      { "name": "hadith", "file_path": "hadith.tsx", "description": "Geniş hadis koleksiyonu ve arama ekranı", "label": "Hadis" },
      { "name": "islamic-history", "file_path": "islamic-history.tsx", "description": "İnteraktif harita ve zaman tüneli ile İslam tarihi", "label": "İslam Tarihi" },
      { "name": "museum-history", "file_path": "museum-history.tsx", "description": "Sanal müze gezisi ve tarihi eserler ekranı", "label": "Sanal Müze" },
      { "name": "games", "file_path": "games.tsx", "description": "İslami kelime avı, hafıza oyunları ve yarışmalar", "label": "Oyunlar" },
      { "name": "game-surah-puzzle", "file_path": "game-surah-puzzle.tsx", "description": "Arapça sure eşleştirme ve bulmaca oyunu", "label": "Sure Eşleştirme" },
      { "name": "game-wudu-order", "file_path": "game-wudu-order.tsx", "description": "Adım adım abdest alma sırasını öğreten eğitici oyun", "label": "Abdest Sıralama" },
      { "name": "game-esma-match", "file_path": "game-esma-match.tsx", "description": "99 esma anlam eşleştirme oyunu", "label": "Esma Eşleştirme" },
      { "name": "community", "file_path": "community.tsx", "description": "İslami topluluk, hayır projeleri ve etkileşim ekranı", "label": "Topluluk" },
      { "name": "forum", "file_path": "forum.tsx", "description": "Kullanıcıların dini konularda soru sorup tartıştığı forum", "label": "Forum" },
      { "name": "newsletter", "file_path": "newsletter.tsx", "description": "Aylık dini bülten, makale ve bilimsel yazılar ekranı", "label": "Bülten" },
      { "name": "announcements", "file_path": "announcements.tsx", "description": "Topluluk duyuruları ve güncel haberler ekranı", "label": "Duyurular" },
      { "name": "zakat", "file_path": "zakat.tsx", "description": "Nisap miktarı ve altın/nakit zekat hesaplama aracı", "label": "Zekat Hesaplayıcı" },
      { "name": "statistics", "file_path": "statistics.tsx", "description": "Günlük ibadetler, tasbihler ve kazanılan puan istatistikleri", "label": "İstatistiklerim" },
      { "name": "weather", "file_path": "weather.tsx", "description": "Bulunduğunuz konuma göre güncel hava durumu ekranı", "label": "Hava Durumu" },
      { "name": "about", "file_path": "about.tsx", "description": "Fikir Topluluğu ve uygulama hakkında vizyon/misyon", "label": "Hakkında" },
      { "name": "devices", "file_path": "devices.tsx", "description": "Giriş yapılmış güvenli aktif cihazlar listesi", "label": "Cihazlarım" },
      { "name": "feedback", "file_path": "feedback.tsx", "description": "Görüş ve öneriler için geri bildirim ekranı", "label": "Geri Bildirim" },
      { "name": "help", "file_path": "help.tsx", "description": "Sıkça sorulan sorular ve kullanım kılavuzu ekranı", "label": "Yardım & Destek" },
      { "name": "notifications", "file_path": "notifications.tsx", "description": "Bildirim kutusu ve geçmiş bildirimler ekranı", "label": "Bildirimler" },
      { "name": "profile", "file_path": "profile.tsx", "description": "Kişisel profil bilgileri, ayet/sure ezber listeleri", "label": "Profilim" },
      { "name": "report-bug", "file_path": "report-bug.tsx", "description": "Uygulamadaki yazılımsal hataları bildirme formu", "label": "Hata Bildir" },
      { "name": "settings", "file_path": "settings.tsx", "description": "Hesap, bildirim, dil ve tema genel ayarları", "label": "Ayarlar" }
    ]
  },
  "web": {
    "pages": [
      { "name": "Home", "file_path": "Home.jsx" },
      { "name": "About", "file_path": "About.jsx" },
      { "name": "Announcements", "file_path": "Announcements.jsx" },
      { "name": "Events", "file_path": "Events.jsx" },
      { "name": "Newsletter", "file_path": "Newsletter.jsx" },
      { "name": "Profile", "file_path": "Profile.jsx" },
      { "name": "Routines", "file_path": "Routines.jsx" },
      { "name": "Contact", "file_path": "Contact.jsx" },
      { "name": "AdminPanel", "file_path": "AdminPanel.jsx" }
    ]
  }
}

def get_workspaces():
    base_dir = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
    return {
        "backend": os.path.join(base_dir, "backend"),
        "mobil": os.path.join(base_dir, "mobil"),
        "web": os.path.join(base_dir, "web")
    }

def parse_saturn_menu(mobil_path):
    menu_file = os.path.join(mobil_path, "components", "SaturnMenu.tsx")
    if not os.path.exists(menu_file):
        return FALLBACK_STRUCTURE["mobil"]["menu_navigation"]
    
    try:
        with open(menu_file, "r", encoding="utf-8") as f:
            content = f.read()
        
        blocks = re.findall(r"\{\s*icon:\s*[^}]+\}", content)
        items = []
        for block in blocks:
            def get_field(field_name):
                m = re.search(fr"{field_name}\s*:\s*['\"]((?:[^'\"]|\\['\"])+)['\"]", block)
                if m:
                    val = m.group(1)
                    val = val.replace("\\'", "'").replace('\\"', '"')
                    return val
                return None
            
            icon = get_field("icon")
            label = get_field("label")
            route = get_field("route")
            description = get_field("description")
            
            if label and route:
                items.append({
                    "label": label,
                    "route": route,
                    "description": description or ""
                })
        
        return items if items else FALLBACK_STRUCTURE["mobil"]["menu_navigation"]
    except Exception:
        return FALLBACK_STRUCTURE["mobil"]["menu_navigation"]

def get_mobile_screens(mobil_path, menu_items):
    app_dir = os.path.join(mobil_path, "app")
    if not os.path.exists(app_dir):
        return FALLBACK_STRUCTURE["mobil"]["screens"]
    
    screens = []
    for root, dirs, files in os.walk(app_dir):
        if "utils" in root:
            continue
        for file in files:
            if file.endswith(".tsx") and not file.startswith("_"):
                file_path = os.path.join(root, file)
                rel_path = os.path.relpath(file_path, app_dir)
                screen_name = rel_path.replace(".tsx", "")
                
                description = None
                try:
                    with open(file_path, "r", encoding="utf-8") as f:
                        lines = [f.readline() for _ in range(10)]
                        for line in lines:
                            comment = re.search(r"//\s*(.*)", line) or re.search(r"\*\s*(.*)", line)
                            if comment:
                                clean_comment = comment.group(1).strip()
                                if len(clean_comment) > 5 and not clean_comment.startswith("import") and not clean_comment.startswith("="):
                                    description = clean_comment
                                    break
                except Exception:
                    pass
                
                matched_menu = None
                route_guess = f"/{screen_name}"
                for item in menu_items:
                    clean_item_route = item["route"].replace("/(tabs)", "").replace("?openGallery=true", "")
                    if screen_name in clean_item_route or clean_item_route in route_guess:
                        matched_menu = item
                        break
                
                screens.append({
                    "name": screen_name,
                    "file_path": rel_path,
                    "description": description or (matched_menu["description"] if matched_menu else "Mobil uygulama ekranı"),
                    "label": matched_menu["label"] if matched_menu else screen_name.replace("-", " ").title()
                })
                
    return screens if screens else FALLBACK_STRUCTURE["mobil"]["screens"]

def get_web_pages(web_path):
    pages_dir = os.path.join(web_path, "src", "pages")
    if not os.path.exists(pages_dir):
        return FALLBACK_STRUCTURE["web"]["pages"]
    
    pages = []
    for root, dirs, files in os.walk(pages_dir):
        for file in files:
            if file.endswith((".jsx", ".js")) and not file.startswith("_"):
                file_path = os.path.join(root, file)
                rel_path = os.path.relpath(file_path, pages_dir)
                page_name = rel_path.replace(".jsx", "").replace(".js", "")
                pages.append({
                    "name": page_name,
                    "file_path": rel_path
                })
    return pages if pages else FALLBACK_STRUCTURE["web"]["pages"]

def get_backend_routes(backend_path):
    routes_dir = os.path.join(backend_path, "routes")
    if not os.path.exists(routes_dir):
        return []
    
    routes = []
    for root, dirs, files in os.walk(routes_dir):
        for file in files:
            if file.endswith(".py") and not file.startswith("__"):
                file_path = os.path.join(root, file)
                rel_path = os.path.relpath(file_path, routes_dir)
                
                blueprint_info = None
                try:
                    with open(file_path, "r", encoding="utf-8") as f:
                        content = f.read()
                        bp_match = re.search(r"Blueprint\(\s*['\"]([^'\"]+)['\"]\s*,.*url_prefix\s*=\s*['\"]([^'\"]+)['\"]", content)
                        if bp_match:
                            blueprint_info = {
                                "blueprint": bp_match.group(1),
                                "url_prefix": bp_match.group(2)
                            }
                except Exception:
                    pass
                
                routes.append({
                    "name": rel_path.replace(".py", ""),
                    "file_path": rel_path,
                    "api_details": blueprint_info
                })
    return routes

def get_backend_models(backend_path):
    models_dir = os.path.join(backend_path, "models")
    if not os.path.exists(models_dir):
        return []
    
    models = []
    for root, dirs, files in os.walk(models_dir):
        for file in files:
            if file.endswith(".py") and not file.startswith("__"):
                file_path = os.path.join(root, file)
                rel_path = os.path.relpath(file_path, models_dir)
                
                classes = []
                try:
                    with open(file_path, "r", encoding="utf-8") as f:
                        for line in f:
                            cls_match = re.search(r"class\s+(\w+)\s*\(", line)
                            if cls_match:
                                classes.append(cls_match.group(1))
                except Exception:
                    pass
                
                models.append({
                    "file_path": rel_path,
                    "classes": classes
                })
    return models

def generate_structure_map():
    workspaces = get_workspaces()
    menu_items = parse_saturn_menu(workspaces["mobil"])
    
    structure_map = {
        "mobil": {
            "menu_navigation": menu_items,
            "screens": get_mobile_screens(workspaces["mobil"], menu_items)
        },
        "web": {
            "pages": get_web_pages(workspaces["web"])
        },
        "backend": {
            "routes": get_backend_routes(workspaces["backend"]),
            "models": get_backend_models(workspaces["backend"])
        }
    }
    
    data_dir = os.path.join(workspaces["backend"], "data")
    os.makedirs(data_dir, exist_ok=True)
    out_file = os.path.join(data_dir, "app_structure.json")
    
    try:
        with open(out_file, "w", encoding="utf-8") as f:
            json.dump(structure_map, f, ensure_ascii=False, indent=2)
    except Exception as e:
        print(f"Error saving structure map: {e}")
        
    return structure_map

if __name__ == "__main__":
    m = generate_structure_map()
    print("Application structure mapped successfully!")
