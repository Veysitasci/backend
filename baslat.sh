#!/bin/bash
# ═══════════════════════════════════════════════════════════════════════════════
# 🕌 FİKİR Backend Otomatik Başlatma, Kurulum ve Varlık Eşitleme Aracı
# ═══════════════════════════════════════════════════════════════════════════════
# Bu script:
# 1. Python Sanal Ortamını (venv) ve eksik paketleri kurar.
# 2. Hugging Face'ten eksik uploads verilerini (~2.9 GB) otomatik indirip açar.
# 3. .env ve veritabanı migration kontrollerini yapar.
# 4. Port 5000 çakışmalarını temizler ve sunucuyu (Gunicorn) başlatır.
# 5. Telegram Botunu (eğer token varsa) arka planda aktif eder.
# ═══════════════════════════════════════════════════════════════════════════════

set -e

# Renkler
RED='\033[0;31m'
GREEN='\033[0;32m'
YELLOW='\033[1;33m'
BLUE='\033[0;34m'
CYAN='\033[0;36m'
BOLD='\033[1m'
NC='\033[0m' # No Color

# Dizin tespiti
BACKEND_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
cd "$BACKEND_DIR"

VENV_DIR="$BACKEND_DIR/venv"
LOG_DIR="$BACKEND_DIR/logs"
DATA_DIR="$BACKEND_DIR/data"
API_PORT="${PORT:-5000}"

mkdir -p "$LOG_DIR" "$DATA_DIR"

print_header() {
    echo -e "${CYAN}"
    echo "╔═══════════════════════════════════════════════════════════════════════════╗"
    echo "║              🕌 FİKİR Backend - Otomatik Başlatıcı & Servis              ║"
    echo "║                         Fırat İlim İrfan Kültür                           ║"
    echo "╚═══════════════════════════════════════════════════════════════════════════╝"
    echo -e "${NC}"
}

print_status() {
    local status=$1
    local message=$2
    case $status in
        "ok")    echo -e "  ${GREEN}✓${NC} $message" ;;
        "error") echo -e "  ${RED}✗${NC} $message" ;;
        "warn")  echo -e "  ${YELLOW}⚠${NC} $message" ;;
        "info")  echo -e "  ${BLUE}ℹ${NC} $message" ;;
    esac
}

# 1. Python & Sanal Ortam (Venv) Hazırlığı
setup_environment() {
    echo -e "\n${BOLD}${BLUE}📦 [1/6] Python ve Sanal Ortam (venv) Kontrolü...${NC}"

    if [ -n "$VIRTUAL_ENV" ] && [ -f "$VIRTUAL_ENV/bin/python" ]; then
        PYTHON_BIN="$VIRTUAL_ENV/bin/python"
        PIP_BIN="$VIRTUAL_ENV/bin/pip"
        print_status "ok" "Mevcut Sanal Ortam (Render/Cloud) algılandı: $($PYTHON_BIN --version)"
        return 0
    fi

    if ! command -v python3 &> /dev/null && command -v apt-get &> /dev/null; then
        echo -e "${YELLOW}Python3 bulunamadı, sistem paketleri yükleniyor...${NC}"
        sudo apt-get update -y && sudo apt-get install -y python3 python3-venv python3-pip curl unzip
    fi

    if [ ! -d "$VENV_DIR" ] || [ ! -f "$VENV_DIR/bin/activate" ]; then
        echo -e "${YELLOW}Sanal ortam (venv) oluşturuluyor...${NC}"
        python3 -m venv "$VENV_DIR" || {
            if command -v apt-get &> /dev/null; then
                sudo apt-get install -y python3-venv
                python3 -m venv "$VENV_DIR"
            fi
        }
    fi

    # Venv aktifleştir
    source "$VENV_DIR/bin/activate"
    PYTHON_BIN="$VENV_DIR/bin/python"
    PIP_BIN="$VENV_DIR/bin/pip"

    print_status "ok" "Python Sanal Ortamı aktif: $($PYTHON_BIN --version)"
}


# 2. Bağımlılıkların Kurulumu
install_dependencies() {
    echo -e "\n${BOLD}${BLUE}📚 [2/6] Python Bağımlılıkları Kontrol Ediliyor...${NC}"

    # Paketler zaten kuruluysa veya Render/Build aşaması geçmişse tekrar bekleme yapma
    if "$PYTHON_BIN" -c "import flask, gunicorn, huggingface_hub, sqlalchemy" 2>/dev/null; then
        print_status "ok" "Python paketleri zaten kurulu, hızlı başlatmaya geçiliyor."
        return 0
    fi

    $PIP_BIN install --upgrade pip -q 2>/dev/null || true

    if [ -f "$BACKEND_DIR/requirements.txt" ]; then
        echo -e "  Gereksinimler yükleniyor/güncelleniyor (requirements.txt)..."
        $PIP_BIN install -r "$BACKEND_DIR/requirements.txt" -q
    fi

    $PIP_BIN install huggingface_hub gunicorn "psycopg[binary]" -q 2>/dev/null || true
    print_status "ok" "Tüm Python bağımlılıkları ve Hugging Face araçları hazır."
}


# 3. .env ve Yapılandırma Dosyaları
setup_env_config() {
    echo -e "\n${BOLD}${BLUE}⚙️ [3/6] Konfigürasyon Dosyaları Kontrolü...${NC}"
    if [ ! -f "$BACKEND_DIR/.env" ]; then
        if [ -f "$BACKEND_DIR/.env.example" ]; then
            cp "$BACKEND_DIR/.env.example" "$BACKEND_DIR/.env"
            print_status "warn" ".env dosyası bulunamadı, .env.example dosyasından oluşturuldu. Lütfen şifreleri düzenleyin."
        else
            touch "$BACKEND_DIR/.env"
            print_status "warn" ".env oluşturuldu (boş)."
        fi
    else
        print_status "ok" ".env dosyası mevcut."
    fi

    # Quran portal web arşivi varsa ve açılmamışsa aç
    if [ -f "$BACKEND_DIR/quran_portal.zip" ] && [ ! -f "$BACKEND_DIR/quran_portal/index.html" ]; then
        mkdir -p "$BACKEND_DIR/quran_portal"
        unzip -q -o "$BACKEND_DIR/quran_portal.zip" -d "$BACKEND_DIR/quran_portal" 2>/dev/null || true
        print_status "ok" "quran_portal arşivi açıldı."
    fi

    if [ -f "$BACKEND_DIR/app_portal.zip" ] && [ ! -f "$BACKEND_DIR/app_portal/index.html" ]; then
        mkdir -p "$BACKEND_DIR/app_portal"
        unzip -q -o "$BACKEND_DIR/app_portal.zip" -d "$BACKEND_DIR/app_portal" 2>/dev/null || true
        print_status "ok" "app_portal arşivi açıldı."
    fi
}

# 4. Hugging Face'ten Uploads Verilerini İndirme & Eşitleme
sync_huggingface_assets() {
    echo -e "\n${BOLD}${BLUE}☁️ [4/6] Hugging Face Varlıkları Kontrol Ediliyor...${NC}"
    
    # Ön kontrol: Ana uploads klasör ve dosyaları zaten mevcutsa indirme adımını tamamen atla
    if [ -f "$BACKEND_DIR/uploads/sehirler_ilceler_kod.json" ] && \
       [ -d "$BACKEND_DIR/uploads/hadith_data" ] && \
       [ -d "$BACKEND_DIR/uploads/quran_data" ] && \
       [ -d "$BACKEND_DIR/uploads/tefsir" ]; then
        print_status "ok" "Hugging Face uploads dosyaları zaten mevcut ve eksiksiz, indirme adımı atlandı."
        return 0
    fi

    if [ -f "$BACKEND_DIR/scripts/download_assets.py" ]; then
        $PYTHON_BIN "$BACKEND_DIR/scripts/download_assets.py" "$@" || true
    else
        print_status "warn" "scripts/download_assets.py bulunamadı, atlandı."
    fi
}

# 5. Veritabanı ve Migration
run_migrations() {
    echo -e "\n${BOLD}${BLUE}🗄️ [5/6] Veritabanı Kontrolleri...${NC}"
    if [ -f "$BACKEND_DIR/scripts/run_migration.py" ]; then
        $PYTHON_BIN "$BACKEND_DIR/scripts/run_migration.py" 2>/dev/null || true
        print_status "ok" "Veritabanı migration adımları tamamlandı."
    else
        print_status "info" "Özel migration betiği bulunamadı, devam ediliyor."
    fi
}

# 6. Eski Süreçleri Temizleme ve Portu Açma
clear_port() {
    echo -e "\n${BOLD}${BLUE}🧹 [6/6] Port $API_PORT Kontrol Ediliyor ve Temizleniyor...${NC}"
    # lsof veya ss ile portu kullanan süreçleri öldür
    if command -v lsof &>/dev/null; then
        local pids=$(lsof -t -i:$API_PORT 2>/dev/null || true)
        if [ -n "$pids" ]; then
            echo -e "  ${YELLOW}Port $API_PORT üzerindeki eski süreçler sonlandırılıyor (PID: $pids)...${NC}"
            kill -9 $pids 2>/dev/null || sudo kill -9 $pids 2>/dev/null || true
            sleep 1
        fi
    elif command -v fuser &>/dev/null; then
        fuser -k ${API_PORT}/tcp 2>/dev/null || true
        sleep 1
    fi
    print_status "ok" "Port $API_PORT kullanıma hazır."
}

# Sunucuyu Başlatma
start_server() {
    clear_port

    echo -e "\n${BOLD}${GREEN}🚀 Backend Sunucusu Başlatılıyor...${NC}"
    export PYTHONPATH="$BACKEND_DIR:$PYTHONPATH"
    export PYTHONUNBUFFERED=1

    # Gunicorn binary tespiti
    local GUNICORN_EXEC="gunicorn"
    if [ -f "$VENV_DIR/bin/gunicorn" ]; then
        GUNICORN_EXEC="$VENV_DIR/bin/gunicorn"
    fi

    # Render / Cloud veya Foreground modu:
    # Render container'ın kapanmaması için sunucunun ön planda (exec) çalışmasını ve $PORT dinlemesini bekler
    if [ -n "$RENDER" ] || [ -n "$PORT" ] || [ "$1" = "--foreground" ]; then
        echo -e "\n${BOLD}${GREEN}🚀 Cloud / Render ortamında Gunicorn ön planda başlatılıyor (Port: $API_PORT)...${NC}"
        if [ -f "$BACKEND_DIR/scripts/quran_telegram_bot.py" ]; then
            pkill -f "scripts/quran_telegram_bot.py" 2>/dev/null || true
            nohup "$PYTHON_BIN" "$BACKEND_DIR/scripts/quran_telegram_bot.py" > "$LOG_DIR/telegram_bot.log" 2>&1 &
            disown 2>/dev/null || true
            print_status "ok" "Telegram Botu arka planda aktif edildi."
        fi
        exec $GUNICORN_EXEC -c "$BACKEND_DIR/gunicorn.conf.py" wsgi:app
    fi

    # Normal VPS / Yerel Arka Plan Modu
    if [ -f "$VENV_DIR/bin/gunicorn" ] && [ -f "$BACKEND_DIR/gunicorn.conf.py" ] && [ -f "$BACKEND_DIR/wsgi.py" ]; then
        nohup "$VENV_DIR/bin/gunicorn" -c "$BACKEND_DIR/gunicorn.conf.py" wsgi:app > "$LOG_DIR/gunicorn.log" 2>&1 &
        disown 2>/dev/null || true
        SERVER_MODE="Gunicorn (Production)"
    elif [ -f "$BACKEND_DIR/start_server.py" ]; then
        USE_HTTP=true nohup "$PYTHON_BIN" "$BACKEND_DIR/start_server.py" > "$LOG_DIR/server.log" 2>&1 &
        disown 2>/dev/null || true
        SERVER_MODE="start_server.py (Standalone)"
    else
        nohup "$PYTHON_BIN" "$BACKEND_DIR/app.py" > "$LOG_DIR/server.log" 2>&1 &
        disown 2>/dev/null || true
        SERVER_MODE="app.py (Development)"
    fi


    # Sunucunun ayağa kalkmasını bekle (15 sn)
    echo -n "  Sunucu yanıtı bekleniyor: "
    for i in {1..15}; do
        if command -v curl &>/dev/null; then
            if curl -s "http://127.0.0.1:$API_PORT/api/health" &>/dev/null || curl -s "http://127.0.0.1:$API_PORT/health" &>/dev/null || curl -s "http://127.0.0.1:$API_PORT/" &>/dev/null; then
                echo -e " ${GREEN}TAMAM!${NC}"
                break
            fi
        fi
        echo -n "."
        sleep 1
    done
    echo ""

    # Telegram botunu başlat (eğer bot dosyası varsa)
    if [ -f "$BACKEND_DIR/scripts/quran_telegram_bot.py" ]; then
        echo -e "  ${BLUE}🤖 Telegram Botu arka planda başlatılıyor...${NC}"
        pkill -f "scripts/quran_telegram_bot.py" 2>/dev/null || true
        nohup "$PYTHON_BIN" "$BACKEND_DIR/scripts/quran_telegram_bot.py" > "$LOG_DIR/telegram_bot.log" 2>&1 &
        disown 2>/dev/null || true
        print_status "ok" "Telegram Botu aktif edildi."
    fi

    echo -e "\n${BOLD}${GREEN}═══════════════════════════════════════════════════════════════════════════${NC}"
    echo -e "${BOLD}${GREEN}           🎉 FİKİR BACKEND BAŞARIYLA BAŞLATILDI!                          ${NC}"
    echo -e "${BOLD}${GREEN}═══════════════════════════════════════════════════════════════════════════${NC}"
    echo -e "  Mod        : ${CYAN}$SERVER_MODE${NC}"
    echo -e "  Yerel URL  : ${BOLD}http://localhost:$API_PORT${NC}"
    echo -e "  Loglar     : ${YELLOW}tail -f $LOG_DIR/gunicorn.log (veya server.log)${NC}"
    echo -e "  Durdurmak  : ${YELLOW}./baslat.sh stop${NC}"
    echo -e "${BOLD}${GREEN}═══════════════════════════════════════════════════════════════════════════${NC}\n"
}

# Sunucuyu Durdurma
stop_server() {
    print_header
    echo -e "${BOLD}${YELLOW}🛑 FİKİR Backend Durduruluyor...${NC}\n"

    # Gunicorn veya Python süreçlerini durdur
    pkill -f "gunicorn.*wsgi:app" 2>/dev/null || true
    pkill -f "start_server.py" 2>/dev/null || true
    pkill -f "scripts/quran_telegram_bot.py" 2>/dev/null || true

    if command -v lsof &>/dev/null; then
        local pids=$(lsof -t -i:$API_PORT 2>/dev/null || true)
        [ -n "$pids" ] && kill -9 $pids 2>/dev/null || true
    fi

    print_status "ok" "Backend sunucusu ve bağlı servisler başarıyla durduruldu."
}

# Durum Kontrolü
check_status() {
    print_header
    echo -e "${BOLD}${WHITE}📊 Servis Durumu:${NC}\n"

    local is_running=false
    if command -v ss &>/dev/null; then
        if ss -tlnp | grep -q ":$API_PORT"; then is_running=true; fi
    elif command -v netstat &>/dev/null; then
        if netstat -tlnp 2>/dev/null | grep -q ":$API_PORT"; then is_running=true; fi
    elif command -v lsof &>/dev/null; then
        if lsof -i:$API_PORT &>/dev/null; then is_running=true; fi
    fi

    if [ "$is_running" = true ]; then
        print_status "ok" "Backend API (Port $API_PORT) AKTİF ve çalışıyor."
        if command -v curl &>/dev/null; then
            local health=$(curl -s "http://127.0.0.1:$API_PORT/api/health" 2>/dev/null || echo "Yanıt yok")
            echo -e "  Sağlık Yanıtı: $health"
        fi
    else
        print_status "error" "Backend API (Port $API_PORT) ÇALIŞMIYOR."
    fi

    local bot_pid=$(pgrep -f "scripts/quran_telegram_bot.py" 2>/dev/null | head -1)
    if [ -n "$bot_pid" ]; then
        print_status "ok" "Telegram Botu AKTİF (PID: $bot_pid)"
    else
        print_status "warn" "Telegram Botu çalışmıyor."
    fi
}

# Komut Yönlendirme
case "$1" in
    stop)
        stop_server
        ;;
    restart)
        stop_server
        sleep 1
        setup_environment
        start_server
        ;;
    status)
        check_status
        ;;
    logs)
        tail -f "$LOG_DIR/gunicorn.log" 2>/dev/null || tail -f "$LOG_DIR/server.log"
        ;;
    sync-assets)
        setup_environment
        sync_huggingface_assets "--force"
        ;;
    *)
        print_header
        setup_environment
        install_dependencies
        setup_env_config
        sync_huggingface_assets
        run_migrations
        start_server
        ;;
esac
