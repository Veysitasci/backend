import os
import sys
import shutil
import zipfile
import time
from huggingface_hub import HfApi

REPO_ID = "veysitasci/backend-uploads"
TEMP_DIR = os.path.abspath("hf_packages")

def get_hf_token():
    token = os.environ.get("HF_TOKEN")
    if token:
        return token
    for arg in sys.argv[1:]:
        if arg.startswith("hf_"):
            return arg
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

TOKEN = get_hf_token()


def zip_items(zip_path, item_rel_paths, base_dir="uploads"):
    """Zips items with paths relative to base_dir."""
    print(f"\n[PAKETLENİYOR] {os.path.basename(zip_path)} oluşturuluyor...")
    t0 = time.time()
    count = 0
    with zipfile.ZipFile(zip_path, 'w', compression=zipfile.ZIP_DEFLATED, compresslevel=6) as z:
        for item in item_rel_paths:
            full_item = os.path.join(base_dir, item)
            if not os.path.exists(full_item):
                continue
            if os.path.isfile(full_item):
                arcname = item
                z.write(full_item, arcname)
                count += 1
            elif os.path.isdir(full_item):
                for root, _, files in os.walk(full_item):
                    for file in files:
                        file_path = os.path.join(root, file)
                        arcname = os.path.relpath(file_path, base_dir)
                        z.write(file_path, arcname)
                        count += 1
    size_mb = round(os.path.getsize(zip_path) / (1024 * 1024), 2)
    elapsed = round(time.time() - t0, 1)
    print(f" -> Paketlendi: {size_mb} MB ({count} dosya, {elapsed} sn)")
    return size_mb

def upload_single_file(api, file_path, path_in_repo):
    file_name = os.path.basename(file_path)
    file_size_mb = round(os.path.getsize(file_path) / (1024 * 1024), 2)
    print(f"[YÜKLENİYOR] '{file_name}' ({file_size_mb} MB) Hugging Face'e aktarılıyor...")
    t0 = time.time()
    api.upload_file(
        path_or_fileobj=file_path,
        path_in_repo=path_in_repo,
        repo_id=REPO_ID,
        repo_type="dataset",
        commit_message=f"Add {path_in_repo} package",
        token=TOKEN
    )
    elapsed = round(time.time() - t0, 1)
    print(f" -> [TAMAMLANDI] '{path_in_repo}' başarıyla yüklendi! ({elapsed} sn)")

def main():
    os.makedirs(TEMP_DIR, exist_ok=True)
    api = HfApi(token=TOKEN)

    print("=" * 60)
    print("Hugging Face Akıllı Paketleme ve Yükleme Aracı")
    print(f"Hedef: https://huggingface.co/datasets/{REPO_ID}")
    print("=" * 60)

    user = None
    for attempt in range(1, 5):
        try:
            user = api.whoami()
            print(f"[OK] Kullanıcı doğrulandı: {user.get('name')}")
            break
        except Exception as e:
            if attempt < 4:
                print(f"[BİLGİ] Hugging Face'e bağlanılıyor, tekrar deneniyor ({attempt}/4)...")
                time.sleep(2)
            else:
                print(f"[HATA] HF Bağlantı hatası: {e}")
                return


    packages = [
        {
            "name": "hadith_data.zip",
            "existing_file": os.path.join("uploads", "hadith_data.zip"),
            "items": []
        },
        {
            "name": "other_assets.zip",
            "existing_file": None,
            "items": [
                "lock_screens", "esmahusna", "notife_sounds",
                "quran_text", "tarih", "content", "takvim",
                "sehirler_ilceler_kod.json"
            ]
        },
        {
            "name": "tefsir_data.zip",
            "existing_file": None,
            "items": ["tefsir", "quran-tefsir"]
        },
        {
            "name": "quran_data.zip",
            "existing_file": None,
            "items": ["quran_data"]
        },
        {
            "name": "quran-audio.zip",
            "existing_file": None,
            "items": ["quran-audio"]
        }
    ]

    total_start = time.time()

    for idx, pkg in enumerate(packages, 1):
        pkg_name = pkg["name"]
        print(f"\n--- Adım {idx}/{len(packages)}: {pkg_name} ---")

        # Eğer dosya zaten Hugging Face'te varsa tekrar yüklemeyip atla
        try:
            if api.file_exists(repo_id=REPO_ID, filename=pkg_name, repo_type="dataset"):
                print(f" -> [ATLANDI] '{pkg_name}' zaten Hugging Face'te mevcut.")
                continue
        except Exception:
            pass

        if pkg["existing_file"] and os.path.exists(pkg["existing_file"]):
            zip_target = pkg["existing_file"]
            upload_single_file(api, zip_target, pkg_name)
        else:
            zip_target = os.path.join(TEMP_DIR, pkg_name)
            zip_items(zip_target, pkg["items"])
            upload_single_file(api, zip_target, pkg_name)
            # Yer kaplamaması için geçici zipi yükleme bittikten sonra temizle
            try:
                os.remove(zip_target)
                print(f" -> Geçici paket temizlendi: {pkg_name}")
            except Exception:
                pass


    try:
        shutil.rmtree(TEMP_DIR)
    except Exception:
        pass

    total_elapsed = round((time.time() - total_start) / 60, 2)
    print("\n" + "=" * 60)
    print(f"🎉 TÜM PAKETLER BAŞARIYLA YÜKLENDİ! (Toplam: {total_elapsed} dakika)")
    print(f"🔗 Dataset: https://huggingface.co/datasets/{REPO_ID}")
    print("=" * 60)

if __name__ == "__main__":
    main()
