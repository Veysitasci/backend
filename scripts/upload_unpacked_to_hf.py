# -*- coding: utf-8 -*-
"""
Upload unpacked static media folders from `uploads/` to Hugging Face Dataset (`veysitasci/backend-uploads`)
so Vercel Serverless can stream individual MP3s, lock screens, notification sounds, and JSON files
via $0 signed CDN redirects (`us.aws.cdn.hf.co`) instead of downloading gigabyte zip archives.

Usage (PowerShell):
    $env:HF_TOKEN="hf_..."
    python scripts/upload_unpacked_to_hf.py --small-only   # ~24 MB (lock_screens, notife_sounds, quran_text, takvim, tarih)
    python scripts/upload_unpacked_to_hf.py --audio        # ~1.07 GB (quran-audio, resumable via upload_large_folder)
    python scripts/upload_unpacked_to_hf.py --all          # All remaining unpacked folders (resumable)
"""
import argparse
import os
import sys
from pathlib import Path
from huggingface_hub import HfApi

BASE_DIR = Path(__file__).resolve().parent.parent
UPLOADS_DIR = BASE_DIR / "uploads"
DEFAULT_REPO = os.getenv("HF_DATASET_REPO", "veysitasci/backend-uploads")

SMALL_FOLDERS = [
    "lock_screens",
    "notife_sounds",
    "quran_text",
    "takvim",
    "tarih",
    "content",
]
ROOT_FILES = [
    "sehirler_ilceler_kod.json",
]
LARGE_FOLDERS = [
    "quran-audio",
    "tefsir",
    "quran_data",
]


def main():
    parser = argparse.ArgumentParser(description="Upload unpacked uploads/ folders to Hugging Face Dataset")
    parser.add_argument("--repo", default=DEFAULT_REPO, help="HF dataset repo id")
    parser.add_argument("--small-only", action="store_true", help="Upload only small folders (~24 MB)")
    parser.add_argument("--audio", action="store_true", help="Upload quran-audio (~1.07 GB) with resumable batching")
    parser.add_argument("--all", action="store_true", help="Upload all unpacked folders (small + large)")
    args = parser.parse_args()

    token = (os.getenv("HF_TOKEN") or "").strip()
    if not token:
        print("ERROR: Set HF_TOKEN environment variable first.")
        sys.exit(1)

    api = HfApi(token=token)

    if args.small_only or args.all or (not args.audio):
        for folder in SMALL_FOLDERS:
            src = UPLOADS_DIR / folder
            if not src.exists():
                continue
            file_count = sum(1 for p in src.rglob("*") if p.is_file())
            if file_count == 0:
                continue
            print(f"-> Uploading {folder}/ ({file_count} files) to {args.repo} ...")
            api.upload_folder(
                folder_path=str(src),
                path_in_repo=folder,
                repo_id=args.repo,
                repo_type="dataset",
                commit_message=f"Upload unpacked {folder}/ for serverless CDN streaming",
            )
            print(f"   [OK] {folder}/ uploaded")
        for filename in ROOT_FILES:
            src_file = UPLOADS_DIR / filename
            if not src_file.is_file():
                continue
            print(f"-> Uploading {filename} to {args.repo} ...")
            api.upload_file(
                path_or_fileobj=str(src_file),
                path_in_repo=filename,
                repo_id=args.repo,
                repo_type="dataset",
                commit_message=f"Upload unpacked {filename} for serverless/Docker runtime",
            )
            print(f"   [OK] {filename} uploaded")

    if args.audio or args.all:
        targets = ["quran-audio"] if (args.audio and not args.all) else LARGE_FOLDERS
        allow_patterns = [f"{f}/**" for f in targets if (UPLOADS_DIR / f).exists()]
        if allow_patterns:
            print(f"-> Starting resumable upload_large_folder for {targets} ...")
            api.upload_large_folder(
                folder_path=str(UPLOADS_DIR),
                repo_id=args.repo,
                repo_type="dataset",
                allow_patterns=allow_patterns,
            )
            print(f"   [OK] Large folders uploaded: {targets}")


if __name__ == "__main__":
    main()
