#!/usr/bin/env bash
# ═══════════════════════════════════════════════════════════════════════════════
# 🔨 Render.com / Cloud Derleme (Build) Betiği
# ═══════════════════════════════════════════════════════════════════════════════
set -o errexit

echo "📦 [1/3] Python Bağımlılıkları Kontrol Ediliyor..."
# Eğer ana paketler zaten mevcutsa pip install adımlarını atla
if python -c "import flask, gunicorn, sqlalchemy" 2>/dev/null; then
    echo "  ✓ Python bağımlılıkları zaten kurulu, kurulum adımı atlandı."
else
    echo "  ⬇ Eksik bağımlılıklar kuruluyor (requirements.txt)..."
    pip install --upgrade pip -q 2>/dev/null || true
    pip install -r requirements.txt -q
    pip install huggingface_hub gunicorn "psycopg[binary]" -q 2>/dev/null || true
    echo "  ✓ Python bağımlılıkları başarıyla hazırlandı."
fi

echo "☁️ [2/3] Hugging Face Varlıkları Kontrol Ediliyor (uploads)..."
# Ön kontrol: Ana uploads klasör ve dosyaları zaten mevcut mu?
if [ -f "uploads/sehirler_ilceler_kod.json" ] && \
   [ -d "uploads/hadith_data" ] && \
   [ -d "uploads/quran_data" ] && \
   [ -d "uploads/tefsir" ]; then
    echo "  ✓ Hugging Face uploads verileri zaten eksiksiz ve mevcut, indirme atlandı."
else
    echo "  ⬇ Eksik Hugging Face varlıkları kontrol ediliyor ve indiriliyor..."
    python scripts/download_assets.py || true
fi

echo "🗄️ [3/3] Veritabanı ve Dizin Kontrolleri..."
mkdir -p data logs uploads
python scripts/run_migration.py 2>/dev/null || true

echo "✅ BUILD BAŞARIYLA TAMAMLANDI!"
