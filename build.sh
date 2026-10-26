#!/usr/bin/env bash
# ═══════════════════════════════════════════════════════════════════════════════
# 🔨 Render.com / Cloud Derleme (Build) Betiği
# ═══════════════════════════════════════════════════════════════════════════════
set -o errexit

echo "📦 [1/3] Python Bağımlılıkları Kuruluyor..."
pip install --upgrade pip
pip install -r requirements.txt
pip install huggingface_hub gunicorn

echo "☁️ [2/3] Hugging Face Varlıkları İndiriliyor (uploads)..."
python scripts/download_assets.py

echo "🗄️ [3/3] Veritabanı ve Dizin Kontrolleri..."
mkdir -p data logs uploads
python scripts/run_migration.py 2>/dev/null || true

echo "✅ BUILD BAŞARIYLA TAMAMLANDI!"
