#!/bin/bash
# ==============================================================================
# FİKİR App Portal & Nginx Kurulum / Güncelleme Scripti
# Sunucu: Azure Ubuntu (172.208.51.84)
# ==============================================================================

set -e

# Renkler
GREEN='\033[0;32m'
YELLOW='\033[1;33m'
RED='\033[0;31m'
CYAN='\033[0;36m'
NC='\033[0m'

echo -e "${CYAN}======================================================${NC}"
echo -e "${CYAN}🚀 FİKİR app.fikirogrencitoplulugu.org.tr Kurulum Başlıyor...${NC}"
echo -e "${CYAN}======================================================${NC}"

# Root yetkisi kontrolü
if [ "$EUID" -ne 0 ]; then
    echo -e "${YELLOW}⚠ Root yetkisi gerekiyor, sudo ile çalıştırılıyor...${NC}"
    exec sudo bash "$0" "$@"
fi

# 1. Backend dizinini tespit et
SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
PARENT_DIR="$(dirname "$SCRIPT_DIR")"

if [ -f "$PARENT_DIR/app.py" ]; then
    BACKEND_DIR="$PARENT_DIR"
elif [ -d "/root/backend" ]; then
    BACKEND_DIR="/root/backend"
elif [ -d "/home/dolunay/backend" ]; then
    BACKEND_DIR="/home/dolunay/backend"
else
    BACKEND_DIR="/root/backend"
fi

echo -e "📁 Backend dizini: ${GREEN}$BACKEND_DIR${NC}"

# 2. app_portal dizini veya zip kontrolü
APP_PORTAL_DIR="$BACKEND_DIR/app_portal"
ZIP_FILE="$BACKEND_DIR/app_portal.zip"
TAR_FILE="$BACKEND_DIR/app_portal.tar.gz"

if [ -f "$ZIP_FILE" ]; then
    echo -e "📦 app_portal.zip bulundu, açılıyor..."
    mkdir -p "$APP_PORTAL_DIR"
    if command -v unzip &> /dev/null; then
        unzip -o -q "$ZIP_FILE" -d "$APP_PORTAL_DIR"
    elif command -v python3 &> /dev/null; then
        python3 -c "import zipfile; zipfile.ZipFile('$ZIP_FILE').extractall('$APP_PORTAL_DIR')"
    fi
    echo -e "${GREEN}✓ app_portal.zip başarıyla açıldı.${NC}"
elif [ -f "$TAR_FILE" ]; then
    echo -e "📦 app_portal.tar.gz bulundu, açılıyor..."
    mkdir -p "$APP_PORTAL_DIR"
    tar -xzf "$TAR_FILE" -C "$APP_PORTAL_DIR"
    echo -e "${GREEN}✓ app_portal.tar.gz başarıyla açıldı.${NC}"
fi

if [ ! -d "$APP_PORTAL_DIR" ] || [ ! -f "$APP_PORTAL_DIR/index.html" ]; then
    echo -e "${YELLOW}⚠ UYARI: $APP_PORTAL_DIR/index.html bulunamadı!${NC}"
    echo -e "${YELLOW}  Eğer henüz app_portal kopyalanmadıysa, fallback Python vitrini kullanılacaktır.${NC}"
else
    chmod -R 755 "$APP_PORTAL_DIR"
    echo -e "${GREEN}✓ app_portal dosyaları ve izinleri doğrulandı (755).${NC}"
fi

# 3. Nginx yapılandırmasını güncelle
NGINX_CONF_SRC="$BACKEND_DIR/deploy/fikir-backend.nginx.conf"
NGINX_CONF_DEST="/etc/nginx/sites-available/fikir-backend"

if [ -f "$NGINX_CONF_SRC" ]; then
    echo -e "⚙ Nginx yapılandırması kopyalanıyor..."
    cp "$NGINX_CONF_SRC" "$NGINX_CONF_DEST"
    ln -sf "$NGINX_CONF_DEST" /etc/nginx/sites-enabled/fikir-backend
    
    # Eski/çakışan fikir-app linki varsa temizle (tek dosyada her iki domain var)
    if [ -f "/etc/nginx/sites-enabled/fikir-app" ]; then
        rm -f "/etc/nginx/sites-enabled/fikir-app"
    fi

    echo -e "🧪 Nginx yapılandırma testi yapılıyor..."
    if nginx -t; then
        systemctl reload nginx
        echo -e "${GREEN}✓ Nginx başarıyla yeniden yüklendi.${NC}"
    else
        echo -e "${RED}✗ Nginx yapılandırma testi başarısız oldu!${NC}"
        exit 1
    fi
else
    echo -e "${YELLOW}⚠ $NGINX_CONF_SRC bulunamadı, mevcut Nginx konfigürasyonu kontrol ediliyor...${NC}"
fi

# 4. Backend servisini yeniden başlat
echo -e "🔄 fikir-backend servisi yeniden başlatılıyor..."
if systemctl is-active --quiet fikir-backend; then
    systemctl restart fikir-backend
    sleep 2
    echo -e "${GREEN}✓ fikir-backend yeniden başlatıldı.${NC}"
else
    echo -e "${YELLOW}ℹ fikir-backend servisi çalışmıyor, başlatılıyor...${NC}"
    systemctl daemon-reload
    systemctl enable fikir-backend || true
    systemctl start fikir-backend || true
fi

# 5. Doğrulama Testleri
echo -e "\n${CYAN}🔍 Yerel Doğrulama Testleri Yapılıyor:${NC}"

echo -n "1) app.fikirogrencitoplulugu.org.tr (Port 5000): "
APP_TEST=$(curl -s -o /dev/null -w "%{http_code}" -H "Host: app.fikirogrencitoplulugu.org.tr" http://127.0.0.1:5000/)
if [ "$APP_TEST" == "200" ]; then
    echo -e "${GREEN}OK ($APP_TEST)${NC}"
else
    echo -e "${RED}BAŞARISIZ ($APP_TEST)${NC}"
fi

echo -n "2) api.fikirogrencitoplulugu.org.tr (Port 5000): "
API_TEST=$(curl -s -o /dev/null -w "%{http_code}" -H "Host: api.fikirogrencitoplulugu.org.tr" http://127.0.0.1:5000/)
if [ "$API_TEST" == "200" ]; then
    echo -e "${GREEN}OK ($API_TEST)${NC}"
else
    echo -e "${RED}BAŞARISIZ ($API_TEST)${NC}"
fi

echo -n "3) Nginx Proxy Testi (Port 80 üzerinden app): "
NGINX_APP_TEST=$(curl -s -o /dev/null -w "%{http_code}" -H "Host: app.fikirogrencitoplulugu.org.tr" http://127.0.0.1:80/)
if [ "$NGINX_APP_TEST" == "200" ]; then
    echo -e "${GREEN}OK ($NGINX_APP_TEST)${NC}"
else
    echo -e "${RED}BAŞARISIZ ($NGINX_APP_TEST)${NC}"
fi

echo -e "\n${GREEN}======================================================${NC}"
echo -e "${GREEN}🎉 Kurulum Tamamlandı!${NC}"
echo -e "  • app.fikirogrencitoplulugu.org.tr  -> app_portal (Mobil vitrin & Play Store)"
echo -e "  • api.fikirogrencitoplulugu.org.tr  -> quran_portal (API geliştirici portalı)"
echo -e "  • fikirogrencitoplulugu.org.tr      -> Ana web sitesi"
echo -e "${GREEN}======================================================${NC}"
