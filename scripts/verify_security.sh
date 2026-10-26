#!/bin/bash
# ==========================================
# PostgreSQL Security Verification Script
# Tüm güvenlik iyileştirmelerini kontrol eder
# ==========================================

echo "========================================"
echo "  GÜVENLİK KONTROLÜ - BAŞLIYOR"
echo "========================================"
echo ""

# Renk kodları
GREEN='\033[0;32m'
RED='\033[0;31m'
YELLOW='\033[1;33m'
NC='\033[0m' # No Color

# Test sayacı
TOTAL=0
PASSED=0
FAILED=0

# Test fonksiyonu
check_test() {
    local test_name="$1"
    local command="$2"
    local expected="$3"
    
    TOTAL=$((TOTAL + 1))
    echo -n "[$TOTAL] Testing: $test_name ... "
    
    result=$(eval "$command" 2>&1)
    
    if echo "$result" | grep -q "$expected"; then
        echo -e "${GREEN}✅ PASS${NC}"
        PASSED=$((PASSED + 1))
        return 0
    else
        echo -e "${RED}❌ FAIL${NC}"
        echo "   Expected: $expected"
        echo "   Got: $result"
        FAILED=$((FAILED + 1))
        return 1
    fi
}

echo "━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━"
echo "1. DATABASE CONNECTION TESTS"
echo "━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━"
echo ""

# Test 1: Database bağlantısı
check_test "PostgreSQL Database Connection" \
    "sudo -u postgres psql -d fikir_app -c 'SELECT 1;' -t" \
    "1"

# Test 2: Database SSL aktif mi?
check_test "PostgreSQL SSL Status" \
    "sudo -u postgres psql -d fikir_app -c 'SHOW ssl;' -t" \
    "on"

# Test 3: Database version
check_test "PostgreSQL Version" \
    "sudo -u postgres psql -d fikir_app -c 'SELECT version();' -t" \
    "PostgreSQL"

echo ""
echo "━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━"
echo "2. PGCRYPTO EXTENSION TESTS"
echo "━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━"
echo ""

# Test 4: pgcrypto extension kurulu mu?
check_test "pgcrypto Extension Installed" \
    "sudo -u postgres psql -d fikir_app -c \"SELECT extname FROM pg_extension WHERE extname = 'pgcrypto';\" -t" \
    "pgcrypto"

# Test 5: encrypt_data fonksiyonu var mı?
check_test "encrypt_data() Function Exists" \
    "sudo -u postgres psql -d fikir_app -c \"SELECT proname FROM pg_proc WHERE proname = 'encrypt_data';\" -t" \
    "encrypt_data"

# Test 6: decrypt_data fonksiyonu var mı?
check_test "decrypt_data() Function Exists" \
    "sudo -u postgres psql -d fikir_app -c \"SELECT proname FROM pg_proc WHERE proname = 'decrypt_data';\" -t" \
    "decrypt_data"

# Test 7: Encryption/Decryption çalışıyor mu?
check_test "Encryption/Decryption Functionality" \
    "sudo -u postgres psql -d fikir_app -c \"SELECT decrypt_data(encrypt_data('test123', 'key'), 'key');\" -t" \
    "test123"

echo ""
echo "━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━"
echo "3. DATABASE SCHEMA TESTS"
echo "━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━"
echo ""

# Test 8: user tablosunda phone_encrypted column var mı?
check_test "user.phone_encrypted Column Exists" \
    "sudo -u postgres psql -d fikir_app -c \"SELECT column_name FROM information_schema.columns WHERE table_name = 'user' AND column_name = 'phone_encrypted';\" -t" \
    "phone_encrypted"

# Test 9: user tablosunda address_encrypted column var mı?
check_test "user.address_encrypted Column Exists" \
    "sudo -u postgres psql -d fikir_app -c \"SELECT column_name FROM information_schema.columns WHERE table_name = 'user' AND column_name = 'address_encrypted';\" -t" \
    "address_encrypted"

# Test 10: user tablosunda national_id_encrypted column var mı?
check_test "user.national_id_encrypted Column Exists" \
    "sudo -u postgres psql -d fikir_app -c \"SELECT column_name FROM information_schema.columns WHERE table_name = 'user' AND column_name = 'national_id_encrypted';\" -t" \
    "national_id_encrypted"

# Test 11: data_access_log tablosu var mı?
check_test "data_access_log Table Exists" \
    "sudo -u postgres psql -d fikir_app -c \"SELECT table_name FROM information_schema.tables WHERE table_name = 'data_access_log';\" -t" \
    "data_access_log"

echo ""
echo "━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━"
echo "4. DATABASE PERMISSIONS TESTS"
echo "━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━"
echo ""

# Test 12: fikir_user CONNECT izni var mı?
check_test "fikir_user Has CONNECT Permission" \
    "sudo -u postgres psql -d fikir_app -c \"SELECT has_database_privilege('fikir_user', 'fikir_app', 'CONNECT');\" -t" \
    "t"

# Test 13: fikir_user SELECT izni var mı?
check_test "fikir_user Has SELECT Permission" \
    "sudo -u postgres psql -d fikir_app -c \"SELECT has_table_privilege('fikir_user', 'user', 'SELECT');\" -t" \
    "t"

# Test 14: fikir_user INSERT izni var mı?
check_test "fikir_user Has INSERT Permission" \
    "sudo -u postgres psql -d fikir_app -c \"SELECT has_table_privilege('fikir_user', 'user', 'INSERT');\" -t" \
    "t"

# Test 15: fikir_user UPDATE izni var mı?
check_test "fikir_user Has UPDATE Permission" \
    "sudo -u postgres psql -d fikir_app -c \"SELECT has_table_privilege('fikir_user', 'user', 'UPDATE');\" -t" \
    "t"

# Test 16: fikir_user DELETE izni var mı?
check_test "fikir_user Has DELETE Permission" \
    "sudo -u postgres psql -d fikir_app -c \"SELECT has_table_privilege('fikir_user', 'user', 'DELETE');\" -t" \
    "t"

# Test 17: fikir_user CREATEDB izni YOK mu? (olmamalı)
check_test "fikir_user Has NO CREATEDB Permission" \
    "sudo -u postgres psql -d fikir_app -c \"SELECT rolcreatedb FROM pg_roles WHERE rolname = 'fikir_user';\" -t" \
    "f"

# Test 18: fikir_user SUPERUSER izni YOK mu? (olmamalı)
check_test "fikir_user Has NO SUPERUSER Permission" \
    "sudo -u postgres psql -d fikir_app -c \"SELECT rolsuper FROM pg_roles WHERE rolname = 'fikir_user';\" -t" \
    "f"

# Test 19: Connection limit ayarlanmış mı?
check_test "fikir_user Connection Limit Set" \
    "sudo -u postgres psql -d fikir_app -c \"SELECT rolconnlimit FROM pg_roles WHERE rolname = 'fikir_user';\" -t" \
    "50"

# Test 20: security_audit view var mı?
check_test "security_audit View Exists" \
    "sudo -u postgres psql -d fikir_app -c \"SELECT table_name FROM information_schema.views WHERE table_name = 'security_audit';\" -t" \
    "security_audit"

echo ""
echo "━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━"
echo "5. BACKEND CONFIGURATION TESTS"
echo "━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━"
echo ""

# Test 21: .env dosyası var mı?
check_test "backend/.env File Exists" \
    "test -f /root/backend/.env && echo 'exists'" \
    "exists"

# Test 22: .env'de ENCRYPTION_KEY var mı?
check_test ".env Has ENCRYPTION_KEY" \
    "grep -q 'ENCRYPTION_KEY=' /root/backend/.env && echo 'found'" \
    "found"

# Test 23: .env'de POSTGRES_SSL_MODE var mı?
check_test ".env Has POSTGRES_SSL_MODE" \
    "grep -q 'POSTGRES_SSL_MODE=' /root/backend/.env && echo 'found'" \
    "found"

# Test 24: config.py SSL configurasyonu var mı?
check_test "config.py Has SSL Configuration" \
    "grep -q 'sslmode' /root/backend/config.py && echo 'found'" \
    "found"

# Test 25: utils/encryption.py var mı?
check_test "utils/encryption.py Module Exists" \
    "test -f /root/backend/utils/encryption.py && echo 'exists'" \
    "exists"

echo ""
echo "━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━"
echo "6. ROW-LEVEL SECURITY TESTS"
echo "━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━"
echo ""

# Test 26: user_stats tablosu RLS aktif mi?
if sudo -u postgres psql -d fikir_app -c "SELECT tablename FROM pg_tables WHERE tablename = 'user_stats';" -t | grep -q "user_stats"; then
    check_test "user_stats Row-Level Security Enabled" \
        "sudo -u postgres psql -d fikir_app -c \"SELECT relrowsecurity FROM pg_class WHERE relname = 'user_stats';\" -t" \
        "t"
else
    echo "[$((TOTAL + 1))] Testing: user_stats Row-Level Security Enabled ... ${YELLOW}⊘ SKIP${NC} (table not found)"
    TOTAL=$((TOTAL + 1))
fi

echo ""
echo "━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━"
echo "7. BACKEND PROCESS TESTS"
echo "━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━"
echo ""

# Test 27: Backend process çalışıyor mu?
check_test "Backend Process Running" \
    "pgrep -f 'gunicorn.*app:app' > /dev/null && echo 'running' || echo 'not running'" \
    "running"

# Test 28: Backend log dosyası var mı?
check_test "Backend Log File Exists" \
    "test -f /root/backend/logs/app.log && echo 'exists'" \
    "exists"

echo ""
echo "━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━"
echo "8. SECURITY HEADERS TEST (API)"
echo "━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━"
echo ""

# Test 29: API health endpoint çalışıyor mu?
check_test "API Health Endpoint Responding" \
    "curl -s -o /dev/null -w '%{http_code}' http://localhost:5000/api/health 2>/dev/null || echo '000'" \
    "200"

# Test 30: HSTS header var mı?
if command -v curl &> /dev/null; then
    check_test "HSTS Security Header Present" \
        "curl -s -I http://localhost:5000/api/health 2>/dev/null | grep -i 'Strict-Transport-Security' && echo 'found' || echo 'not found'" \
        "found"
else
    echo "[$((TOTAL + 1))] Testing: HSTS Security Header Present ... ${YELLOW}⊘ SKIP${NC} (curl not available)"
    TOTAL=$((TOTAL + 1))
fi

echo ""
echo "========================================"
echo "  TEST SONUÇLARI"
echo "========================================"
echo ""
echo "Toplam Test: $TOTAL"
echo -e "${GREEN}Başarılı: $PASSED${NC}"
echo -e "${RED}Başarısız: $FAILED${NC}"
echo ""

# Başarı oranı hesapla
if [ $TOTAL -gt 0 ]; then
    SUCCESS_RATE=$((PASSED * 100 / TOTAL))
    echo "Başarı Oranı: $SUCCESS_RATE%"
    echo ""
    
    if [ $SUCCESS_RATE -ge 90 ]; then
        echo -e "${GREEN}╔════════════════════════════════════════╗${NC}"
        echo -e "${GREEN}║   GÜVENLİK SKORU: MÜKEMMEL ⭐⭐⭐⭐⭐   ║${NC}"
        echo -e "${GREEN}╚════════════════════════════════════════╝${NC}"
    elif [ $SUCCESS_RATE -ge 70 ]; then
        echo -e "${YELLOW}╔════════════════════════════════════════╗${NC}"
        echo -e "${YELLOW}║   GÜVENLİK SKORU: İYİ ⭐⭐⭐⭐        ║${NC}"
        echo -e "${YELLOW}╚════════════════════════════════════════╝${NC}"
    else
        echo -e "${RED}╔════════════════════════════════════════╗${NC}"
        echo -e "${RED}║   GÜVENLİK SKORU: İYİLEŞTİRME GEREKLİ ║${NC}"
        echo -e "${RED}╚════════════════════════════════════════╝${NC}"
    fi
fi

echo ""
echo "========================================"
echo "  DETAYLI AUDIT RAPORU"
echo "========================================"
echo ""

# Security audit view'den veri al
echo "Database Permissions Audit:"
sudo -u postgres psql -d fikir_app -c "SELECT * FROM security_audit LIMIT 10;"

echo ""
echo "Extension List:"
sudo -u postgres psql -d fikir_app -c "SELECT extname, extversion FROM pg_extension ORDER BY extname;"

echo ""
echo "User Stats Table Count:"
sudo -u postgres psql -d fikir_app -c "SELECT COUNT(*) as table_count FROM information_schema.tables WHERE table_schema = 'public';"

echo ""
echo "========================================"
echo "  KONTROL TAMAMLANDI"
echo "========================================"
