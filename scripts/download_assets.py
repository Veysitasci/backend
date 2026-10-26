import os
import sys
import zipfile
import shutil
import time
from huggingface_hub import hf_hub_download

# Hugging Face Repo Bilgileri
REPO_ID = "veysitasci/backend-uploads"

def get_hf_token():
    token = os.environ.get("HF_TOKEN")
    if token:
        return token
    env_path = os.path.abspath(".env")
    if os.path.exists(env_path):
        try:
            with open(env_path, "r", encoding="utf-8") as f:
                for line in f:
                    line = line.strip()
                    if line.startswith("HF_TOKEN="):
                        return line.split("=", 1)[1].strip().strip('"').strip("'")
        except Exception:
            pass
    return None


PACKAGES = [
    {
        "name": "other_assets.zip",
        "check_path": os.path.join("uploads", "sehirler_ilceler_kod.json"),
        "label": "Genel Varlıklar (Kilit ekranları, ezan/bildirim tonları, şehir kodları)"
    },
    {
        "name": "hadith_data.zip",
        "check_path": os.path.join("uploads", "hadith_data"),
        "label": "Hadis Külliyatı Veritabanı"
    },
    {
        "name": "tefsir_data.zip",
        "check_path": os.path.join("uploads", "tefsir"),
        "label": "Tefsir Metinleri"
    },
    {
        "name": "quran_data.zip",
        "check_path": os.path.join("uploads", "quran_data"),
        "label": "Kuran Ayet/Meal Verileri"
    },
    {
        "name": "quran-audio.zip",
        "check_path": os.path.join("uploads", "quran-audio"),
        "label": "Kuran Tilavet MP3 Sesleri"
    }
]

def download_and_extract():
    force = "--force" in sys.argv or os.environ.get("FORCE_DOWNLOAD", "").lower() in ("1", "true")
    token = get_hf_token()
    for arg in sys.argv[1:]:
        if arg.startswith("hf_"):
            token = arg


    target_dir = os.path.abspath("uploads")
    os.makedirs(target_dir, exist_ok=True)

    print("=" * 65)
    print("🕌 FİKİR Backend - Hugging Face Varlık İndirme ve Eşitleme")
    print(f"Kaynak Depo : https://huggingface.co/datasets/{REPO_ID}")
    print(f"Hedef Dizin : {target_dir}")
    if force:
        print("Mod         : ZORLA YENİDEN İNDİRME (--force aktif)")
    print("=" * 65)

    downloaded_any = False

    for idx, pkg in enumerate(PACKAGES, 1):
        pkg_name = pkg["name"]
        check_path = pkg["check_path"]
        label = pkg["label"]

        print(f"\n[{idx}/{len(PACKAGES)}] {label} ({pkg_name})")

        # Zaten varsa ve force verilmediyse atla
        if not force and os.path.exists(check_path):
            if os.path.isdir(check_path):
                file_count = len(os.listdir(check_path))
                if file_count > 0:
                    print(f"  ✓ Zaten mevcut ({file_count} öğe tespit edildi), atlandı.")
                    continue
            else:
                print(f"  ✓ Zaten mevcut, atlandı.")
                continue

        print(f"  ⬇ Hugging Face'ten indiriliyor...")
        cached_path = None
        for attempt in range(1, 4):
            try:
                cached_path = hf_hub_download(
                    repo_id=REPO_ID,
                    repo_type="dataset",
                    filename=pkg_name,
                    token=token
                )
                break
            except Exception as e:
                if "404" in str(e):
                    print(f"  ℹ '{pkg_name}' henüz Hugging Face'te mevcut değil (yerel yükleme tamamlanınca sonraki deployda otomatik alınacak).")
                    break
                if attempt < 3:
                    print(f"  ⚠ İndirme tekrar deneniyor ({attempt}/3)... {e}")
                    time.sleep(2)
                else:
                    print(f"  ✗ [HATA] İndirilemedi: {e}")


        if cached_path and os.path.exists(cached_path):
            print(f"  📦 'uploads/' içine açılıyor (unzip)...")
            try:
                with zipfile.ZipFile(cached_path, 'r') as z:
                    z.extractall(target_dir)
                print(f"  ✓ Başarıyla tamamlandı!")
                downloaded_any = True
            except Exception as e:
                print(f"  ✗ [HATA] Arşiv açılırken hata oluştu: {e}")

    print("\n" + "=" * 65)
    if downloaded_any:
        print("🎉 EKSİK DOSYALAR BAŞARIYLA TAMAMLANDI VE AÇILDI!")
    else:
        print("✓ Tüm uploads dosyaları zaten eksiksiz ve güncel.")
    print("=" * 65)

if __name__ == "__main__":
    download_and_extract()
