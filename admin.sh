#!/bin/bash
# ═══════════════════════════════════════════════════════════════════════════════
# FİKİR Backend Yönetim Paneli
# ═══════════════════════════════════════════════════════════════════════════════

# Renkler
RED='\033[0;31m'
GREEN='\033[0;32m'
YELLOW='\033[1;33m'
BLUE='\033[0;34m'
PURPLE='\033[0;35m'
CYAN='\033[0;36m'
WHITE='\033[1;37m'
NC='\033[0m' # No Color
BOLD='\033[1m'

# Root kontrolü / Yetki yükseltme (Gerekirse otomatik sudo'ya geçer)
if [ "$EUID" -ne 0 ]; then
    echo -e "${YELLOW}⚠ Yönetim paneli için root yetkisi gerekiyor, sudo ile başlatılıyor...${NC}"
    exec sudo bash "$0" "$@"
fi

# Ayarlar
SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
if [ -f "$SCRIPT_DIR/start_server.py" ]; then
    BACKEND_DIR="$SCRIPT_DIR"
elif [ -d "/home/dolunay/backend" ]; then
    BACKEND_DIR="/home/dolunay/backend"
elif [ -d "/root/backend" ]; then
    BACKEND_DIR="/root/backend"
else
    BACKEND_DIR="$SCRIPT_DIR"
fi
VENV_DIR="$BACKEND_DIR/venv"
LOG_DIR="$BACKEND_DIR/logs"
ALLOWED_CLIENTS_FILE="$BACKEND_DIR/allowed_clients.json"
BLOCKED_IPS_FILE="$BACKEND_DIR/blocked_ips.json"
ACCESS_LOG="$LOG_DIR/access.log"
API_PORT=5000

# Log dizinini oluştur
mkdir -p "$LOG_DIR"

# Python, PIP & Gunicorn dinamik tespiti
detect_environment() {
    if [ -f "$VENV_DIR/bin/python" ]; then
        PYTHON_CMD="$VENV_DIR/bin/python"
    elif [ -f "$VENV_DIR/bin/python3" ]; then
        PYTHON_CMD="$VENV_DIR/bin/python3"
    elif command -v python3 &> /dev/null; then
        PYTHON_CMD="python3"
    else
        PYTHON_CMD="python"
    fi

    if [ -f "$VENV_DIR/bin/pip" ]; then
        PIP_CMD="$VENV_DIR/bin/pip"
    elif [ -f "$VENV_DIR/bin/pip3" ]; then
        PIP_CMD="$VENV_DIR/bin/pip3"
    elif command -v pip3 &> /dev/null; then
        PIP_CMD="pip3"
    elif command -v pip &> /dev/null; then
        PIP_CMD="pip"
    else
        PIP_CMD="$PYTHON_CMD -m pip"
    fi

    if [ -f "$VENV_DIR/bin/gunicorn" ]; then
        GUNICORN_CMD="$VENV_DIR/bin/gunicorn"
    elif command -v gunicorn &> /dev/null; then
        GUNICORN_CMD="gunicorn"
    else
        GUNICORN_CMD="$PYTHON_CMD -m gunicorn"
    fi
}

# Sanal ortamı (venv) otomatik sağla/oluştur
ensure_venv() {
    detect_environment
    if [ ! -d "$VENV_DIR" ] || [ ! -f "$VENV_DIR/bin/activate" ]; then
        print_status "warn" "Sanal ortam (venv) bulunamadı: $VENV_DIR"
        echo -e "${YELLOW}Otomatik olarak sanal ortam (venv) kuruluyor...${NC}"
        
        if ! command -v python3 &> /dev/null && command -v apt-get &> /dev/null; then
            sudo apt-get update -y && sudo apt-get install -y python3 python3-venv python3-pip
        fi
        
        if ! python3 -m venv "$VENV_DIR" 2>/dev/null; then
            print_status "warn" "python3-venv paketi eksik olabilir, kuruluyor..."
            if command -v apt-get &> /dev/null; then
                sudo apt-get update -y && sudo apt-get install -y python3-venv python3-pip
            fi
            python3 -m venv "$VENV_DIR"
        fi
        
        if [ -f "$VENV_DIR/bin/activate" ]; then
            print_status "ok" "Sanal ortam başarıyla oluşturuldu: $VENV_DIR"
        else
            print_status "error" "Sanal ortam oluşturulamadı! Sistem python'ı kullanılacak."
        fi
    fi
    
    if [ -f "$VENV_DIR/bin/activate" ]; then
        source "$VENV_DIR/bin/activate"
    fi
    detect_environment
}

# Sanal ortamı sıfırlayıp baştan kur
recreate_venv() {
    print_status "warn" "Mevcut sanal ortam sıfırlanıyor: $VENV_DIR"
    rm -rf "$VENV_DIR"
    ensure_venv
    if [ -f "$BACKEND_DIR/requirements.txt" ]; then
        echo -e "${YELLOW}Gereksinimler yükleniyor...${NC}"
        run_pip install --upgrade pip
        run_pip install -r "$BACKEND_DIR/requirements.txt"
    fi
}

# Pip komutlarını güvenle çalıştır
run_pip() {
    ensure_venv
    local extra_args=""
    if [ -z "$VIRTUAL_ENV" ]; then
        if "$PIP_CMD" install --help 2>&1 | grep -q -- "--break-system-packages"; then
            extra_args="--break-system-packages"
        fi
    fi
    "$PIP_CMD" "$@" $extra_args
}

# Gunicorn varlığını sağla ve güvenle başlat
ensure_gunicorn() {
    ensure_venv
    if [ ! -f "$VENV_DIR/bin/gunicorn" ] && ! command -v gunicorn &> /dev/null; then
        if ! "$PYTHON_CMD" -c "import gunicorn" &> /dev/null; then
            print_status "warn" "Gunicorn bulunamadı, kuruluyor..."
            run_pip install gunicorn
        fi
    fi
    detect_environment
}

run_gunicorn() {
    ensure_gunicorn
    if [ -f "$VENV_DIR/bin/gunicorn" ]; then
        nohup "$VENV_DIR/bin/gunicorn" "$@" > "$LOG_DIR/gunicorn.log" 2>&1 &
    elif command -v gunicorn &> /dev/null; then
        nohup gunicorn "$@" > "$LOG_DIR/gunicorn.log" 2>&1 &
    else
        nohup "$PYTHON_CMD" -m gunicorn "$@" > "$LOG_DIR/gunicorn.log" 2>&1 &
    fi
}

detect_environment

# ═══════════════════════════════════════════════════════════════════════════════
# YARDIMCI FONKSİYONLAR
# ═══════════════════════════════════════════════════════════════════════════════

print_header() {
    clear
    echo -e "${CYAN}"
    echo "╔═══════════════════════════════════════════════════════════════════════════╗"
    echo "║                     🕌 FİKİR Backend Yönetim Paneli                       ║"
    echo "║                         Fırat İlim İrfan Kültür                           ║"
    echo "╚═══════════════════════════════════════════════════════════════════════════╝"
    echo -e "${NC}"
}

print_status() {
    local status=$1
    local message=$2
    case $status in
        "ok") echo -e "  ${GREEN}✓${NC} $message" ;;
        "error") echo -e "  ${RED}✗${NC} $message" ;;
        "warn") echo -e "  ${YELLOW}⚠${NC} $message" ;;
        "info") echo -e "  ${BLUE}ℹ${NC} $message" ;;
    esac
}

press_enter() {
    echo ""
    echo -e "${CYAN}Devam etmek için Enter'a basın...${NC}"
    read
}

run_auto_repair() {
    # quran_portal zip arşivi varsa ve index.html yoksa otomatik çıkart
    if [ -f "$BACKEND_DIR/quran_portal.zip" ] && [ ! -f "$BACKEND_DIR/quran_portal/index.html" ]; then
        mkdir -p "$BACKEND_DIR/quran_portal"
        if command -v unzip &> /dev/null; then
            unzip -o -q "$BACKEND_DIR/quran_portal.zip" -d "$BACKEND_DIR/quran_portal"
        elif [ -f "$PYTHON_CMD" ]; then
            "$PYTHON_CMD" -c "import zipfile; zipfile.ZipFile('$BACKEND_DIR/quran_portal.zip').extractall('$BACKEND_DIR/quran_portal')"
        fi
        print_status "ok" "quran_portal dosyaları başarıyla çıkartıldı."
    fi

    if [ -f "$BACKEND_DIR/scripts/system_healthcheck.py" ]; then
        "$PYTHON_CMD" "$BACKEND_DIR/scripts/system_healthcheck.py"
    else
        mkdir -p "$BACKEND_DIR/data" "$BACKEND_DIR/logs" "$BACKEND_DIR/uploads/avatars" "$BACKEND_DIR/uploads/events" "$BACKEND_DIR/uploads/documents"
    fi
}

# ═══════════════════════════════════════════════════════════════════════════════
# SİSTEM KONTROLÜ
# ═══════════════════════════════════════════════════════════════════════════════

check_system() {
    print_header
    echo -e "${BOLD}${WHITE}📊 Sistem Durumu${NC}\n"
    
    # Python kontrolü
    if command -v python3 &> /dev/null; then
        py_version=$(python3 --version 2>&1)
        print_status "ok" "Python: $py_version"
    else
        print_status "error" "Python3 bulunamadı!"
    fi
    
    # Venv kontrolü
    if [ -d "$VENV_DIR" ]; then
        print_status "ok" "Virtual Environment: $VENV_DIR"
    else
        print_status "error" "Venv bulunamadı: $VENV_DIR"
    fi
    
    # DNS kontrolü
    echo ""
    echo -e "${BOLD}🌐 DNS Durumu${NC}"
    if ping -c 1 google.com &> /dev/null; then
        print_status "ok" "İnternet bağlantısı aktif"
    else
        print_status "error" "İnternet bağlantısı yok!"
    fi
    
    if ping -c 1 mail.fikirogrencitoplulugu.org.tr &> /dev/null; then
        print_status "ok" "Mail sunucusu erişilebilir"
    else
        print_status "warn" "Mail sunucusu erişilemiyor"
    fi
    
    # Port kontrolü
    echo ""
    echo -e "${BOLD}🔌 Port Durumu${NC}"
    if sudo ss -tlnp | grep -q ":$API_PORT"; then
        print_status "ok" "API (Port $API_PORT) aktif"
        pid=$(sudo ss -tlnp | grep ":$API_PORT" | grep -oP 'pid=\K\d+' | head -1)
        if [ -n "$pid" ]; then
            print_status "info" "PID: $pid"
        fi
    else
        print_status "error" "API (Port $API_PORT) çalışmıyor!"
    fi
    
    # Disk kullanımı
    echo ""
    echo -e "${BOLD}💾 Disk Kullanımı${NC}"
    df -h / | tail -1 | awk '{print "  Kullanım: "$5" ("$3" / "$2")"}'
    
    # RAM kullanımı
    echo ""
    echo -e "${BOLD}🧠 Bellek Kullanımı${NC}"
    free -h | grep Mem | awk '{print "  RAM: "$3" / "$2" (Boş: "$4")"}'
    
    press_enter
}

# ═══════════════════════════════════════════════════════════════════════════════
# DNS YÖNETİMİ
# ═══════════════════════════════════════════════════════════════════════════════

manage_dns() {
    print_header
    echo -e "${BOLD}${WHITE}🌐 DNS Yönetimi${NC}\n"
    
    echo "Mevcut DNS ayarları:"
    echo -e "${CYAN}━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━${NC}"
    cat /etc/resolv.conf | grep -v "^#" | grep -v "^$"
    echo -e "${CYAN}━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━${NC}"
    
    echo ""
    echo -e "${YELLOW}Seçenekler:${NC}"
    echo "  1) Google DNS'e geç (8.8.8.8, 8.8.4.4)"
    echo "  2) Cloudflare DNS'e geç (1.1.1.1, 1.0.0.1)"
    echo "  3) DNS testi yap"
    echo "  0) Geri dön"
    
    echo ""
    read -p "Seçiminiz: " choice
    
    case $choice in
        1)
            sudo bash -c 'cat > /etc/resolv.conf << EOF
nameserver 8.8.8.8
nameserver 8.8.4.4
EOF'
            print_status "ok" "Google DNS ayarlandı"
            ;;
        2)
            sudo bash -c 'cat > /etc/resolv.conf << EOF
nameserver 1.1.1.1
nameserver 1.0.0.1
EOF'
            print_status "ok" "Cloudflare DNS ayarlandı"
            ;;
        3)
            echo ""
            echo "DNS testleri yapılıyor..."
            for domain in google.com mail.fikirogrencitoplulugu.org.tr api.fikirogrencitoplulugu.org.tr; do
                if ping -c 1 $domain &> /dev/null; then
                    ip=$(ping -c 1 $domain 2>/dev/null | grep -oP '\(\K[^)]+' | head -1)
                    print_status "ok" "$domain → $ip"
                else
                    print_status "error" "$domain → Çözümlenemedi"
                fi
            done
            ;;
        0) return ;;
    esac
    
    press_enter
}

# ═══════════════════════════════════════════════════════════════════════════════
# TELEGRAM BOT YÖNETİMİ
# ═══════════════════════════════════════════════════════════════════════════════

get_telegram_bot_pid() {
    local pid=$(pgrep -f "scripts/quran_telegram_bot.py" 2>/dev/null | head -1)
    if [ -z "$pid" ] && command -v systemctl &>/dev/null; then
        if systemctl is-active --quiet quran-telegram-bot 2>/dev/null; then
            pid=$(systemctl show -p MainPID --value quran-telegram-bot 2>/dev/null)
            [ "$pid" = "0" ] && pid=""
        fi
    fi
    echo "$pid"
}

start_telegram_bot_process() {
    local bot_script="$BACKEND_DIR/scripts/quran_telegram_bot.py"
    if [ ! -f "$bot_script" ]; then
        print_status "error" "Bot scripti bulunamadı: $bot_script"
        return 1
    fi

    stop_telegram_bot_process silent

    # Eğer systemd servisi kuruluysa systemd ile başlatmayı dene
    if [ -f "/etc/systemd/system/quran-telegram-bot.service" ] && command -v systemctl &>/dev/null; then
        echo -n "  Telegram Botu (systemd) başlatılıyor... "
        sudo systemctl daemon-reload 2>/dev/null
        sudo systemctl restart quran-telegram-bot 2>/dev/null
        sleep 1.5
        if systemctl is-active --quiet quran-telegram-bot 2>/dev/null; then
            local pid=$(systemctl show -p MainPID --value quran-telegram-bot 2>/dev/null)
            echo -e "${GREEN}TAMAM${NC}"
            print_status "ok" "Telegram Botu başarıyla başlatıldı (systemd, PID: $pid)"
            return 0
        fi
        echo -e "${YELLOW}systemd yanıt vermedi, nohup ile başlatılıyor...${NC}"
    fi

    # Fallback / Doğrudan nohup başlatma
    echo -n "  Telegram Botu başlatılıyor... "
    cd "$BACKEND_DIR"
    export PYTHONPATH="$BACKEND_DIR:$PYTHONPATH"
    export PYTHONUNBUFFERED=1
    nohup "$PYTHON_CMD" "$bot_script" > "$LOG_DIR/telegram_bot.log" 2>&1 &
    disown 2>/dev/null
    sleep 2

    local pid=$(get_telegram_bot_pid)
    if [ -n "$pid" ]; then
        echo -e "${GREEN}TAMAM${NC}"
        print_status "ok" "Telegram Botu başarıyla başlatıldı (PID: $pid)"
        return 0
    else
        echo -e "${RED}HATA${NC}"
        print_status "error" "Telegram Botu başlatılamadı!"
        echo -e "${RED}Son bot logları:${NC}"
        echo "━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━"
        tail -15 "$LOG_DIR/telegram_bot.log" 2>/dev/null || echo "Log dosyası bulunamadı"
        echo "━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━"
        return 1
    fi
}

stop_telegram_bot_process() {
    local is_silent=$1
    if command -v systemctl &>/dev/null; then
        sudo systemctl stop quran-telegram-bot 2>/dev/null
    fi

    local pids=$(pgrep -f "scripts/quran_telegram_bot.py" 2>/dev/null)
    if [ -n "$pids" ]; then
        sudo kill -9 $pids 2>/dev/null
        [ "$is_silent" != "silent" ] && print_status "ok" "Telegram Botu durduruldu (PID: $pids)"
    else
        [ "$is_silent" != "silent" ] && print_status "info" "Çalışan Telegram Botu bulunamadı"
    fi
}

restart_telegram_bot_process() {
    stop_telegram_bot_process silent
    sleep 1
    start_telegram_bot_process
}

manage_telegram_bot() {
    print_header
    echo -e "${BOLD}${WHITE}🤖 Telegram Bot Yönetimi${NC}\n"

    local bot_pid=$(get_telegram_bot_pid)
    if [ -n "$bot_pid" ]; then
        echo -e "  Durum: ${GREEN}● Çalışıyor${NC} (PID: $bot_pid)"
    else
        echo -e "  Durum: ${RED}● Durdu${NC}"
    fi

    echo ""
    echo -e "${YELLOW}Seçenekler:${NC}"
    echo "  1) Telegram Botunu Başlat"
    echo "  2) Telegram Botunu Durdur"
    echo "  3) Telegram Botunu Yeniden Başlat"
    echo "  4) Canlı Bot Logları (Ctrl+C ile çıkılır)"
    echo "  5) Systemd Servisini Kur / Güncelle"
    echo "  0) Geri dön"

    echo ""
    read -p "Seçiminiz: " choice

    case $choice in
        1) start_telegram_bot_process ;;
        2) stop_telegram_bot_process ;;
        3) restart_telegram_bot_process ;;
        4)
            echo -e "${CYAN}Bot logları izleniyor (Çıkmak için Ctrl+C)...${NC}"
            if command -v journalctl &>/dev/null && [ -f "/etc/systemd/system/quran-telegram-bot.service" ]; then
                sudo journalctl -u quran-telegram-bot -f 2>/dev/null || tail -f "$LOG_DIR/telegram_bot.log" 2>/dev/null
            else
                tail -f "$LOG_DIR/telegram_bot.log" 2>/dev/null
            fi
            ;;
        5)
            if [ -f "$BACKEND_DIR/deploy/quran-telegram-bot.service" ]; then
                sudo cp "$BACKEND_DIR/deploy/quran-telegram-bot.service" /etc/systemd/system/
                sudo systemctl daemon-reload
                sudo systemctl enable quran-telegram-bot
                print_status "ok" "quran-telegram-bot.service başarıyla kuruldu ve etkinleştirildi"
            else
                print_status "error" "deploy/quran-telegram-bot.service dosyası bulunamadı"
            fi
            ;;
        0) return ;;
    esac
    press_enter
}

# ═══════════════════════════════════════════════════════════════════════════════
# SUNUCU YÖNETİMİ
# ═══════════════════════════════════════════════════════════════════════════════

manage_server() {
    print_header
    echo -e "${BOLD}${WHITE}🖥️ Sunucu Yönetimi${NC}\n"
    
    # Durum kontrolü
    if sudo ss -tlnp | grep -q ":$API_PORT"; then
        echo -e "  Durum: ${GREEN}● Çalışıyor${NC}"
        pid=$(sudo ss -tlnp | grep ":$API_PORT" | grep -oP 'pid=\K\d+' | head -1)
        echo -e "  PID: $pid"
    else
        echo -e "  Durum: ${RED}● Durdu${NC}"
    fi
    
    echo ""
    echo -e "${YELLOW}Seçenekler:${NC}"
    echo "  1) Sunucuyu başlat"
    echo "  2) Sunucuyu durdur"
    echo "  3) Sunucuyu yeniden başlat"
    echo "  4) Logları göster (canlı)"
    echo "  5) Gunicorn ile başlat (production)"
    echo "  0) Geri dön"
    
    echo ""
    read -p "Seçiminiz: " choice
    
    case $choice in
        1)
            # Başlatmadan önce sağlık kontrolü ve otomatik onarım
            run_auto_repair
            echo ""

            # Başlatmadan önce çakışan port süreçlerini temizle
            pids=$(sudo lsof -t -i:$API_PORT 2>/dev/null)
            if [ -n "$pids" ]; then
                sudo kill -9 $pids 2>/dev/null
                print_status "info" "Çakışan port süreçleri temizlendi (PID: $pids)"
                sleep 1.5
            fi

            cd "$BACKEND_DIR"
            export PYTHONPATH="$BACKEND_DIR:$PYTHONPATH"
            USE_HTTP=true nohup "$PYTHON_CMD" start_server.py > "$LOG_DIR/server.log" 2>&1 &
            disown 2>/dev/null
            
            echo -n "  Sunucu başlatılıyor... "
            for i in {1..15}; do
                if sudo ss -tlnp 2>/dev/null | grep -q ":$API_PORT"; then
                    echo -e "${GREEN}TAMAM${NC}"
                    print_status "ok" "Sunucu başarıyla başlatıldı."
                    new_pid=$(sudo ss -tlnp 2>/dev/null | grep ":$API_PORT" | grep -oP 'pid=\K\d+' | head -1)
                    print_status "info" "PID: $new_pid"
                    break
                fi
                echo -n "."
                sleep 1
                if [ $i -eq 15 ]; then
                    echo -e "${RED}HATA${NC}"
                    print_status "error" "Sunucu başlatılamadı veya çok yavaş yanıt veriyor!"
                    echo ""
                    echo -e "${RED}Son sunucu logları:${NC}"
                    echo "━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━"
                    tail -20 "$LOG_DIR/server.log" 2>/dev/null || echo "Log dosyası bulunamadı"
                    echo "━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━"
                fi
            done
            echo ""
            start_telegram_bot_process
            ;;
        2)
            # Durdur (lsof ile tüm süreçleri sonlandır)
            pids=$(sudo lsof -t -i:$API_PORT 2>/dev/null)
            if [ -n "$pids" ]; then
                sudo kill -9 $pids 2>/dev/null
                print_status "ok" "Sunucu durduruldu (PID: $pids)"
            else
                # Fallback to ss check
                pid=$(sudo ss -tlnp 2>/dev/null | grep ":$API_PORT" | grep -oP 'pid=\K\d+' | head -1)
                if [ -n "$pid" ]; then
                    sudo kill -9 $pid 2>/dev/null
                    print_status "ok" "Sunucu durduruldu (PID: $pid)"
                else
                    print_status "warn" "Çalışan sunucu bulunamadı veya port serbest"
                fi
            fi
            stop_telegram_bot_process
            ;;
        3)
            # Yeniden Başlat (önce durdur, portu zorla temizle)
            pids=$(sudo lsof -t -i:$API_PORT 2>/dev/null)
            if [ -n "$pids" ]; then
                sudo kill -9 $pids 2>/dev/null
                print_status "info" "Mevcut süreçler sonlandırıldı (PID: $pids)"
            fi
            pid=$(sudo ss -tlnp 2>/dev/null | grep ":$API_PORT" | grep -oP 'pid=\K\d+' | head -1)
            [ -n "$pid" ] && sudo kill -9 $pid 2>/dev/null
            sleep 1.5

            # Sağlık kontrolü ve otomatik onarım
            run_auto_repair
            echo ""

            # Başlat
            cd "$BACKEND_DIR"
            export PYTHONPATH="$BACKEND_DIR:$PYTHONPATH"
            USE_HTTP=true nohup "$PYTHON_CMD" start_server.py > "$LOG_DIR/server.log" 2>&1 &
            disown 2>/dev/null
            
            echo -n "  Sunucu yeniden başlatılıyor... "
            for i in {1..15}; do
                if sudo ss -tlnp 2>/dev/null | grep -q ":$API_PORT"; then
                    echo -e "${GREEN}TAMAM${NC}"
                    print_status "ok" "Sunucu başarıyla başlatıldı (Port: $API_PORT)."
                    new_pid=$(sudo ss -tlnp 2>/dev/null | grep ":$API_PORT" | grep -oP 'pid=\K\d+' | head -1)
                    print_status "info" "PID: $new_pid"
                    break
                fi
                echo -n "."
                sleep 1
                if [ $i -eq 15 ]; then
                    echo -e "${RED}HATA${NC}"
                    print_status "error" "Sunucu başlatılamadı!"
                    echo ""
                    echo -e "${RED}Son sunucu logları:${NC}"
                    echo "━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━"
                    tail -20 "$LOG_DIR/server.log" 2>/dev/null || echo "Log dosyası bulunamadı"
                    echo "━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━"
                fi
            done
            echo ""
            restart_telegram_bot_process
            ;;
        4)
            echo -e "${CYAN}Loglar gösteriliyor (Çıkmak için Ctrl+C)...${NC}"
            tail -f "$LOG_DIR/server.log" 2>/dev/null || tail -f "$LOG_DIR/gunicorn.log" 2>/dev/null || tail -f "$LOG_DIR/gunicorn-error.log" 2>/dev/null
            ;;
        5)
            # Sağlık kontrolü ve otomatik onarım
            run_auto_repair
            echo ""

            # Gunicorn ile üretim modunda başlatmadan önce portu temizle
            pids=$(sudo lsof -t -i:$API_PORT 2>/dev/null)
            if [ -n "$pids" ]; then
                sudo kill -9 $pids 2>/dev/null
                print_status "info" "Eski port süreçleri temizlendi (PID: $pids)"
                sleep 1.5
            fi
            pid=$(sudo ss -tlnp 2>/dev/null | grep ":$API_PORT" | grep -oP 'pid=\K\d+' | head -1)
            [ -n "$pid" ] && sudo kill -9 $pid 2>/dev/null

            cd "$BACKEND_DIR"
            export PYTHONPATH="$BACKEND_DIR:$PYTHONPATH"

            if [ -f "$BACKEND_DIR/gunicorn.conf.py" ] && [ -f "$BACKEND_DIR/wsgi.py" ]; then
                run_gunicorn -c "$BACKEND_DIR/gunicorn.conf.py" wsgi:app
            elif [ -f "$BACKEND_DIR/wsgi.py" ]; then
                run_gunicorn -w 4 -b 0.0.0.0:$API_PORT wsgi:app
            else
                run_gunicorn -w 4 -b 0.0.0.0:$API_PORT "app:create_app()"
            fi
            disown 2>/dev/null

            echo -n "  Gunicorn başlatılıyor... "
            for i in {1..15}; do
                if sudo ss -tlnp 2>/dev/null | grep -q ":$API_PORT"; then
                    echo -e "${GREEN}TAMAM${NC}"
                    print_status "ok" "Gunicorn başarıyla başlatıldı (Port: $API_PORT)."
                    new_pid=$(sudo ss -tlnp 2>/dev/null | grep ":$API_PORT" | grep -oP 'pid=\K\d+' | head -1)
                    print_status "info" "PID: $new_pid"
                    break
                fi
                echo -n "."
                sleep 1
                if [ $i -eq 15 ]; then
                    echo -e "${RED}HATA${NC}"
                    print_status "error" "Gunicorn başlatılamadı!"
                    echo ""
                    echo -e "${RED}Son Gunicorn hata logları:${NC}"
                    echo "━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━"
                    tail -25 "$LOG_DIR/gunicorn.log" 2>/dev/null || echo "Log dosyası bulunamadı"
                    echo "━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━"
                fi
            done
            echo ""
            start_telegram_bot_process
            ;;
        0) return ;;
    esac
    
    press_enter
}

# ═══════════════════════════════════════════════════════════════════════════════
# LOG YÖNETİMİ
# ═══════════════════════════════════════════════════════════════════════════════

view_logs() {
    print_header
    echo -e "${BOLD}${WHITE}📋 Log Yönetimi${NC}\n"
    
    echo -e "${YELLOW}Seçenekler:${NC}"
    echo "  1) Son API istekleri (sade)"
    echo "  2) Son hatalar"
    echo "  3) Mail logları"
    echo "  4) Başarısız istekler"
    echo "  5) IP bazlı istatistik"
    echo "  6) Canlı log takibi"
    echo "  0) Geri dön"
    
    echo ""
    read -p "Seçiminiz: " choice
    
    case $choice in
        1)
            echo -e "\n${CYAN}Son 20 API İsteği:${NC}"
            echo "━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━"
            if [ -f "$LOG_DIR/server.log" ]; then
                grep -E "📥|📤" "$LOG_DIR/server.log" | tail -20 | \
                sed 's/.*📥/📥/g' | sed 's/.*📤/📤/g'
            else
                grep -oP '\d+\.\d+\.\d+\.\d+.*"(GET|POST|PUT|DELETE).*" \d+' /var/log/gunicorn/access.log 2>/dev/null | tail -20
            fi
            ;;
        2)
            echo -e "\n${RED}Son 20 Hata:${NC}"
            echo "━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━"
            grep -i "error\|exception\|traceback" "$LOG_DIR/server.log" 2>/dev/null | tail -20
            ;;
        3)
            echo -e "\n${PURPLE}Mail Logları:${NC}"
            echo "━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━"
            grep -i "mail" "$LOG_DIR/server.log" 2>/dev/null | tail -20
            [ -f "$LOG_DIR/mail.log" ] && tail -10 "$LOG_DIR/mail.log"
            ;;
        4)
            echo -e "\n${RED}Başarısız İstekler (4xx, 5xx):${NC}"
            echo "━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━"
            grep -E "Status: (4|5)[0-9]{2}" "$LOG_DIR/server.log" 2>/dev/null | tail -20
            ;;
        5)
            echo -e "\n${BLUE}IP Bazlı İstatistik:${NC}"
            echo "━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━"
            grep -oP 'IP: \K[\d.]+' "$LOG_DIR/server.log" 2>/dev/null | sort | uniq -c | sort -rn | head -15
            ;;
        6)
            echo -e "${CYAN}Canlı log takibi (Çıkmak için Ctrl+C)...${NC}"
            tail -f "$LOG_DIR/server.log" 2>/dev/null
            ;;
        0) return ;;
    esac
    
    press_enter
}

# ═══════════════════════════════════════════════════════════════════════════════
# İZİN VERİLEN UYGULAMALAR
# ═══════════════════════════════════════════════════════════════════════════════

manage_clients() {
    print_header
    echo -e "${BOLD}${WHITE}📱 İzin Verilen Uygulamalar${NC}\n"
    
    # Dosya yoksa oluştur
    if [ ! -f "$ALLOWED_CLIENTS_FILE" ]; then
        echo '{"clients": [{"name": "FIKIR-Mobile-App", "header": "X-App-Client", "value": "FIKIR-Mobile-App", "enabled": true}]}' > "$ALLOWED_CLIENTS_FILE"
    fi
    
    echo -e "${CYAN}Kayıtlı Uygulamalar:${NC}"
    echo "━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━"
    
    # Python ile JSON parse et
    python3 << EOF
import json
try:
    with open("$ALLOWED_CLIENTS_FILE", "r") as f:
        data = json.load(f)
    for i, client in enumerate(data.get("clients", []), 1):
        status = "✓ Aktif" if client.get("enabled", True) else "✗ Pasif"
        print(f"  {i}. {client['name']} [{status}]")
        print(f"     Header: {client['header']} = {client['value']}")
except Exception as e:
    print(f"  Hata: {e}")
EOF
    
    echo ""
    echo -e "${YELLOW}Seçenekler:${NC}"
    echo "  1) Yeni uygulama ekle"
    echo "  2) Uygulama sil"
    echo "  3) Uygulama aktif/pasif yap"
    echo "  0) Geri dön"
    
    echo ""
    read -p "Seçiminiz: " choice
    
    case $choice in
        1)
            echo ""
            read -p "Uygulama adı: " app_name
            read -p "Header adı (örn: X-App-Client): " header_name
            read -p "Header değeri: " header_value
            
            python3 << EOF
import json
with open("$ALLOWED_CLIENTS_FILE", "r") as f:
    data = json.load(f)
data["clients"].append({
    "name": "$app_name",
    "header": "$header_name",
    "value": "$header_value",
    "enabled": True
})
with open("$ALLOWED_CLIENTS_FILE", "w") as f:
    json.dump(data, f, indent=2)
print("✓ Uygulama eklendi")
EOF
            ;;
        2)
            read -p "Silinecek uygulama numarası: " num
            python3 << EOF
import json
with open("$ALLOWED_CLIENTS_FILE", "r") as f:
    data = json.load(f)
idx = int("$num") - 1
if 0 <= idx < len(data["clients"]):
    removed = data["clients"].pop(idx)
    with open("$ALLOWED_CLIENTS_FILE", "w") as f:
        json.dump(data, f, indent=2)
    print(f"✓ {removed['name']} silindi")
else:
    print("✗ Geçersiz numara")
EOF
            ;;
        0) return ;;
    esac
    
    press_enter
}

# ═══════════════════════════════════════════════════════════════════════════════
# IP ERİŞİM KONTROLÜ
# ═══════════════════════════════════════════════════════════════════════════════

manage_access() {
    print_header
    echo -e "${BOLD}${WHITE}🛡️ IP Erişim Kontrolü${NC}\n"
    
    # Dosya yoksa oluştur
    [ ! -f "$BLOCKED_IPS_FILE" ] && echo '{"blocked": [], "whitelist": []}' > "$BLOCKED_IPS_FILE"
    
    echo -e "${YELLOW}Seçenekler:${NC}"
    echo "  1) Son erişimleri göster (IP + Konum)"
    echo "  2) Bilinmeyen kaynaklardan gelen istekler"
    echo "  3) IP engelle"
    echo "  4) Engellenen IP'leri göster"
    echo "  5) IP engelini kaldır"
    echo "  0) Geri dön"
    
    echo ""
    read -p "Seçiminiz: " choice
    
    case $choice in
        1)
            echo -e "\n${CYAN}Son Erişimler (IP + Konum):${NC}"
            echo "━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━"
            
            # Son 10 benzersiz IP'yi al ve konum bilgisi getir
            grep -oP 'IP: \K[\d.]+' "$LOG_DIR/server.log" 2>/dev/null | tail -50 | sort -u | tail -10 | while read ip; do
                # IP konum servisi (ücretsiz)
                location=$(curl -s "http://ip-api.com/json/$ip?fields=country,city,isp" 2>/dev/null | python3 -c "import sys,json; d=json.load(sys.stdin); print(f\"{d.get('city','?')}, {d.get('country','?')} ({d.get('isp','?')})\")" 2>/dev/null)
                count=$(grep -c "$ip" "$LOG_DIR/server.log" 2>/dev/null || echo "0")
                echo -e "  ${WHITE}$ip${NC} → $location (${count} istek)"
            done
            ;;
        2)
            echo -e "\n${RED}Tanınmayan Kaynaklardan Gelen İstekler:${NC}"
            echo "━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━"
            # X-App-Client header'ı olmayan veya yanlış olan istekler
            grep -v "X-App-Client.*FIKIR" "$LOG_DIR/server.log" 2>/dev/null | grep "📥" | tail -10 | \
            sed 's/.*IP: /IP: /g' | sed 's/ - Headers.*//g'
            ;;
        3)
            read -p "Engellenecek IP: " block_ip
            python3 << EOF
import json
with open("$BLOCKED_IPS_FILE", "r") as f:
    data = json.load(f)
if "$block_ip" not in data["blocked"]:
    data["blocked"].append("$block_ip")
    with open("$BLOCKED_IPS_FILE", "w") as f:
        json.dump(data, f, indent=2)
    print("✓ IP engellendi: $block_ip")
else:
    print("⚠ Bu IP zaten engelli")
EOF
            ;;
        4)
            echo -e "\n${RED}Engellenen IP'ler:${NC}"
            python3 -c "import json; print('\n'.join(json.load(open('$BLOCKED_IPS_FILE'))['blocked']))" 2>/dev/null || echo "  Henüz engellenen IP yok"
            ;;
        5)
            read -p "Engeli kaldırılacak IP: " unblock_ip
            python3 << EOF
import json
with open("$BLOCKED_IPS_FILE", "r") as f:
    data = json.load(f)
if "$unblock_ip" in data["blocked"]:
    data["blocked"].remove("$unblock_ip")
    with open("$BLOCKED_IPS_FILE", "w") as f:
        json.dump(data, f, indent=2)
    print("✓ IP engeli kaldırıldı: $unblock_ip")
else:
    print("⚠ Bu IP engelli değil")
EOF
            ;;
        0) return ;;
    esac
    
    press_enter
}

# ═══════════════════════════════════════════════════════════════════════════════
# BAĞIMLILIK KONTROLÜ
# ═══════════════════════════════════════════════════════════════════════════════

check_dependencies() {
    print_header
    echo -e "${BOLD}${WHITE}📦 Bağımlılık Kontrolü${NC}\n"
    
    cd "$BACKEND_DIR"
    ensure_venv
    
    echo -e "${CYAN}Python Paketleri (venv: $VENV_DIR):${NC}"
    echo "━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━"
    
    # requirements.txt'deki paketleri kontrol et
    if [ -f "requirements.txt" ]; then
        while IFS= read -r line || [ -n "$line" ]; do
            # Boş satırları ve yorumları atla (CRLF temizliği)
            clean_line=$(echo "$line" | tr -d '\r')
            [[ -z "$clean_line" || "$clean_line" =~ ^# ]] && continue
            
            # Paket adını al
            pkg_name=$(echo "$clean_line" | sed 's/[>=<~].*//' | tr -d ' ')
            [[ -z "$pkg_name" ]] && continue
            
            if "$PIP_CMD" show "$pkg_name" &> /dev/null; then
                installed_ver=$("$PIP_CMD" show "$pkg_name" | grep -i "^Version:" | cut -d' ' -f2 | tr -d '\r')
                print_status "ok" "$pkg_name ($installed_ver)"
            else
                print_status "error" "$pkg_name (YÜKLENMEMİŞ)"
            fi
        done < requirements.txt
    else
        print_status "warn" "requirements.txt bulunamadı"
    fi
    
    echo ""
    echo -e "${YELLOW}Seçenekler:${NC}"
    echo "  1) Eksik paketleri yükle (requirements.txt)"
    echo "  2) Tüm paketleri güncelle"
    echo "  3) Sanal Ortamı (venv) Sıfırla / Yeniden Kur"
    echo "  0) Geri dön"
    
    echo ""
    read -p "Seçiminiz: " choice
    
    case $choice in
        1)
            echo -e "${CYAN}Paketler yükleniyor...${NC}"
            run_pip install -r requirements.txt
            if [ $? -eq 0 ]; then
                print_status "ok" "Paketler başarıyla yüklendi"
            else
                print_status "error" "Paket yükleme sırasında hata oluştu!"
            fi
            ;;
        2)
            echo -e "${CYAN}Paketler güncelleniyor...${NC}"
            run_pip install --upgrade -r requirements.txt
            if [ $? -eq 0 ]; then
                print_status "ok" "Paketler başarıyla güncellendi"
            else
                print_status "error" "Paket güncelleme sırasında hata oluştu!"
            fi
            ;;
        3)
            recreate_venv
            ;;
        0) return ;;
    esac
    
    press_enter
}

# ═══════════════════════════════════════════════════════════════════════════════
# NGİNX, DOMAİN & SSL (HTTPS) YÖNETİMİ
# ═══════════════════════════════════════════════════════════════════════════════

manage_nginx_ssl() {
    print_header
    echo -e "${BOLD}${WHITE}🔒 Nginx, Domain & SSL (HTTPS) Yönetimi${NC}\n"

    # Durum kontrolü
    if command -v nginx &> /dev/null && systemctl is-active --quiet nginx; then
        print_status "ok" "Nginx servisi çalışıyor"
    elif command -v nginx &> /dev/null; then
        print_status "warn" "Nginx kurulu ancak durdurulmuş"
    else
        print_status "error" "Nginx kurulu değil!"
    fi

    local public_ip=$(curl -s -m 3 ifconfig.me 2>/dev/null || curl -s -m 3 api.ipify.org 2>/dev/null || echo "Bilinmiyor")
    echo -e "  Sunucu Dış IP:   ${CYAN}$public_ip${NC}"
    echo ""
    echo -e "${BOLD}Tanımlı Domainler:${NC}"
    echo "  • fikirogrencitoplulugu.org.tr (ve www.)"
    echo "  • api.fikirogrencitoplulugu.org.tr"
    echo "  • app.fikirogrencitoplulugu.org.tr"
    echo ""
    echo -e "${YELLOW}Seçenekler:${NC}"
    echo "  1) Nginx Konfigürasyonunu Kur / Güncelle (fikir-backend)"
    echo "  2) Otomatik SSL (Certbot HTTPS) Al / Yenile"
    echo "  3) Nginx Servisini Yeniden Yükle (Reload)"
    echo "  4) Canlı HTTPS / SSL Bağlantılarını Test Et"
    echo "  5) Nginx Hata Loglarını Gör"
    echo "  0) Geri dön"

    echo ""
    read -p "Seçiminiz: " choice

    case $choice in
        1)
            echo -e "\n${CYAN}Nginx Yapılandırması Kuruluyor...${NC}"
            if ! command -v nginx &> /dev/null; then
                print_status "info" "Nginx kuruluyor..."
                sudo apt-get update -y && sudo apt-get install -y nginx
            fi

            local nginx_src="$BACKEND_DIR/deploy/fikir-backend.nginx.conf"
            local nginx_dest="/etc/nginx/sites-available/fikir-backend"

            if [ -f "$nginx_src" ]; then
                sudo cp "$nginx_src" "$nginx_dest"
                sudo ln -sf "$nginx_dest" /etc/nginx/sites-enabled/fikir-backend
                sudo rm -f /etc/nginx/sites-enabled/default
                sudo rm -f /etc/nginx/sites-enabled/fikir-app
                
                if sudo nginx -t; then
                    sudo systemctl reload nginx
                    print_status "ok" "Nginx yapılandırması başarıyla aktif edildi ve yeniden yüklendi."
                else
                    print_status "error" "Nginx yapılandırma testi başarısız oldu!"
                fi
            else
                print_status "error" "$nginx_src dosyası bulunamadı!"
            fi
            ;;
        2)
            echo -e "\n${CYAN}Certbot ile SSL Sertifikaları Alınıyor...${NC}"
            if ! command -v certbot &> /dev/null; then
                print_status "info" "Certbot kuruluyor..."
                sudo apt-get update -y && sudo apt-get install -y certbot python3-certbot-nginx
            fi

            echo -e "${YELLOW}Not: Cloudflare kullanıyorsanız DNS Proxy (Turuncu bulut) geçici olarak kapalı (DNS Only) olmalıdır.${NC}"
            read -p "İletişim e-posta adresi: " cert_email
            cert_email=${cert_email:-admin@fikirogrencitoplulugu.org.tr}

            sudo certbot --nginx \
                -d fikirogrencitoplulugu.org.tr \
                -d www.fikirogrencitoplulugu.org.tr \
                -d api.fikirogrencitoplulugu.org.tr \
                -d app.fikirogrencitoplulugu.org.tr \
                --non-interactive --agree-tos -m "$cert_email" --redirect

            if [ $? -eq 0 ]; then
                print_status "ok" "SSL sertifikaları başarıyla kuruldu ve HTTPS aktif edildi!"
            else
                print_status "warn" "Certbot hata verdi. Lütfen DNS A kayıtlarını ve AWS/Güvenlik Grubu Port 80/443 izinlerini kontrol edin."
            fi
            ;;
        3)
            if sudo nginx -t; then
                sudo systemctl reload nginx
                print_status "ok" "Nginx servisi başarıyla yeniden yüklendi."
            else
                print_status "error" "Nginx yapılandırmasında hata var, reload yapılamadı!"
            fi
            ;;
        4)
            echo -e "\n${CYAN}Domain Bağlantı Testleri:${NC}"
            echo "━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━"
            for domain in "fikirogrencitoplulugu.org.tr" "api.fikirogrencitoplulugu.org.tr" "app.fikirogrencitoplulugu.org.tr"; do
                http_code=$(curl -s -o /dev/null -w "%{http_code}" -k "https://$domain" 2>/dev/null || echo "000")
                if [ "$http_code" != "000" ]; then
                    print_status "ok" "https://$domain -> HTTP $http_code"
                else
                    print_status "error" "https://$domain -> Ulaşılamıyor"
                fi
            done
            ;;
        5)
            echo -e "\n${RED}Son Nginx Hata Logları:${NC}"
            echo "━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━"
            sudo tail -25 /var/log/nginx/error.log 2>/dev/null || echo "Nginx log dosyası bulunamadı."
            ;;
        0) return ;;
    esac

    press_enter
}

# ═══════════════════════════════════════════════════════════════════════════════
# HIZLI BAŞLATMA
# ═══════════════════════════════════════════════════════════════════════════════

quick_start() {
    print_header
    echo -e "${BOLD}${WHITE}🚀 Hızlı Başlatma${NC}\n"
    
    # Sağlık kontrolü ve otomatik onarım
    run_auto_repair
    echo ""
    echo "Sunucu başlatılıyor..."
    
    # DNS kontrolü
    if ! ping -c 1 google.com &> /dev/null; then
        print_status "warn" "DNS sorunu tespit edildi, düzeltiliyor..."
        sudo bash -c 'cat > /etc/resolv.conf << EOF
nameserver 8.8.8.8
nameserver 8.8.4.4
EOF'
    fi
    print_status "ok" "DNS kontrol edildi"
    
    # Mevcut sunucuyu durdur
    pid=$(sudo ss -tlnp | grep ":$API_PORT" | grep -oP 'pid=\K\d+' | head -1)
    [ -n "$pid" ] && kill $pid 2>/dev/null
    sleep 1
    print_status "ok" "Eski işlem temizlendi"
    
    # Başlat
    cd "$BACKEND_DIR"
    export PYTHONPATH="$BACKEND_DIR:$PYTHONPATH"
    USE_HTTP=true nohup "$PYTHON_CMD" start_server.py > "$LOG_DIR/server.log" 2>&1 &
    disown 2>/dev/null
    
    echo -n "  Sunucu başlatılıyor... "
    for i in {1..15}; do
        if sudo ss -tlnp | grep -q ":$API_PORT"; then
            echo -e "${GREEN}TAMAM${NC}"
            print_status "ok" "Sunucu başlatıldı (Port: $API_PORT)"
            new_pid=$(sudo ss -tlnp | grep ":$API_PORT" | grep -oP 'pid=\K\d+' | head -1)
            print_status "info" "PID: $new_pid"
            break
        fi
        echo -n "."
        sleep 1
        if [ $i -eq 15 ]; then
            echo -e "${RED}HATA${NC}"
            print_status "error" "Sunucu başlatılamadı (Zaman aşımı)!"
            echo ""
            echo -e "${RED}Son hata logları:${NC}"
            echo "━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━"
            tail -15 "$LOG_DIR/server.log" 2>/dev/null || echo "Log dosyası bulunamadı"
            echo "━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━"
        fi
    done
    
    echo ""
    start_telegram_bot_process

    press_enter
}

# ═══════════════════════════════════════════════════════════════════════════════
# ANA MENÜ
# ═══════════════════════════════════════════════════════════════════════════════

main_menu() {
    while true; do
        print_header
        
        # Durum özeti
        if sudo ss -tlnp | grep -q ":$API_PORT"; then
            echo -e "  API Durumu:      ${GREEN}● Çalışıyor${NC} (Port $API_PORT)"
        else
            echo -e "  API Durumu:      ${RED}● Durdu${NC}"
        fi

        bot_pid=$(get_telegram_bot_pid)
        if [ -n "$bot_pid" ]; then
            echo -e "  Telegram Botu:   ${GREEN}● Çalışıyor${NC} (PID: $bot_pid)"
        else
            echo -e "  Telegram Botu:   ${RED}● Durdu${NC}"
        fi
        echo ""
        
        echo -e "${BOLD}${WHITE}Ana Menü${NC}"
        echo -e "${CYAN}━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━${NC}"
        echo ""
        echo -e "  ${GREEN}1)${NC} 🚀 Hızlı Başlat (DNS + Sunucu + Bot)"
        echo -e "  ${GREEN}2)${NC} 📊 Sistem Durumu"
        echo -e "  ${GREEN}3)${NC} 🖥️  Sunucu Yönetimi"
        echo -e "  ${GREEN}4)${NC} 🌐 DNS Yönetimi"
        echo -e "  ${GREEN}5)${NC} 📋 Log Yönetimi"
        echo -e "  ${GREEN}6)${NC} 📱 İzin Verilen Uygulamalar"
        echo -e "  ${GREEN}7)${NC} 🛡️  IP Erişim Kontrolü"
        echo -e "  ${GREEN}8)${NC} 📦 Bağımlılık Kontrolü"
        echo -e "  ${GREEN}9)${NC} 🩺 Sistem Sağlık & Otomatik Onarım"
        echo -e "  ${GREEN}10)${NC} 🤖 Telegram Bot Yönetimi"
        echo -e "  ${GREEN}11)${NC} 🔒 Nginx, Domain & SSL Yönetimi"
        echo ""
        echo -e "  ${RED}0)${NC} Çıkış"
        echo ""
        
        read -p "Seçiminiz: " choice
        
        case $choice in
            1) quick_start ;;
            2) check_system ;;
            3) manage_server ;;
            4) manage_dns ;;
            5) view_logs ;;
            6) manage_clients ;;
            7) manage_access ;;
            8) check_dependencies ;;
            9) run_auto_repair; press_enter ;;
            10) manage_telegram_bot ;;
            11) manage_nginx_ssl ;;
            0) 
                echo -e "\n${CYAN}Görüşmek üzere! 🕌${NC}\n"
                exit 0 
                ;;
            *) 
                echo -e "${RED}Geçersiz seçim!${NC}"
                sleep 1 
                ;;
        esac
    done
}

# ═══════════════════════════════════════════════════════════════════════════════
# BAŞLAT
# ═══════════════════════════════════════════════════════════════════════════════

ensure_venv
run_auto_repair
sleep 1

main_menu
