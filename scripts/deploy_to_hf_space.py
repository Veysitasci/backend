# -*- coding: utf-8 -*-
"""
Deploy FİKİR Flask Backend to a Hugging Face Free Docker Space (16 GB RAM, 2 vCPU, $0/mo).
Uploads ONLY runtime code + Dockerfile + requirements-hf.txt + Space README.md.
NEVER uploads .env, uploads/ (2.88 GB), local DBs, logs, or web portals.

Usage (PowerShell):
    $env:HF_TOKEN="hf_..."
    python scripts/deploy_to_hf_space.py --repo veysitasci/fikir-backend --private
"""
import argparse
import os
import sys
import tempfile
import shutil
from pathlib import Path
from huggingface_hub import HfApi

BASE_DIR = Path(__file__).resolve().parent.parent

IGNORE_PATTERNS = [
    ".env",
    ".env.*",
    ".git",
    ".git/**",
    "uploads",
    "uploads/**",
    "app_showcase",
    "app_showcase/**",
    "app_portal",
    "app_portal/**",
    "quran_portal",
    "quran_portal/**",
    "logs",
    "logs/**",
    "instance",
    "instance/**",
    "scratch",
    "scratch/**",
    "tests",
    "tests/**",
    "docs",
    "docs/**",
    "graphify-out",
    "graphify-out/**",
    "venv",
    "venv/**",
    ".venv",
    ".venv/**",
    "node_modules",
    "node_modules/**",
    "__pycache__",
    "**/__pycache__/**",
    "*.pyc",
    "*.db",
    "*.sqlite",
    "*.log",
    "data/fikir_app.db",
    "package-lock.json",
    "dead-code-report.json",
    "admin.sh",
    "baslat.sh",
    "README.md",  # Replaced by deploy/HF_SPACE_README.md with YAML Space metadata
]


def main():
    parser = argparse.ArgumentParser(description="Create & deploy FİKİR backend to Hugging Face Docker Space")
    parser.add_argument("--repo", default="veysitasci/fikir-backend", help="Target HF Space repo id")
    parser.add_argument("--private", action="store_true", help="Create Space as Private (requires Cloudflare Worker HF_SPACE_TOKEN)")
    args = parser.parse_args()

    token = (os.getenv("HF_TOKEN") or "").strip()
    if not token:
        print("ERROR: Set HF_TOKEN environment variable first.")
        sys.exit(1)

    api = HfApi(token=token)
    print(f"-> Ensuring Docker Space '{args.repo}' (private={args.private})...")
    api.create_repo(
        repo_id=args.repo,
        repo_type="space",
        space_sdk="docker",
        private=args.private,
        exist_ok=True,
    )

    print("-> Uploading backend source (excluding .env, uploads/, local DBs, portals)...")
    api.upload_folder(
        folder_path=str(BASE_DIR),
        repo_id=args.repo,
        repo_type="space",
        ignore_patterns=IGNORE_PATTERNS,
        commit_message="Deploy FIKIR Flask Backend (Docker Space, port 7860)",
    )

    space_readme = BASE_DIR / "deploy" / "HF_SPACE_README.md"
    if space_readme.exists():
        api.upload_file(
            path_or_fileobj=str(space_readme),
            path_in_repo="README.md",
            repo_id=args.repo,
            repo_type="space",
            commit_message="Add Hugging Face Docker Space README metadata",
        )

    slug = args.repo.replace("/", "-").replace("_", "-").lower()
    print(f"\n✅ Space deployed: https://huggingface.co/spaces/{args.repo}")
    print(f"🌐 Direct API URL : https://{slug}.hf.space/api/health")
    print("\nNext: Add your secrets in HF Space Settings -> Variables and secrets:")
    print("  DATABASE_URL, USE_SQLITE=false, HF_TOKEN, HF_DATASET_REPO=veysitasci/backend-uploads,")
    print("  SECRET_KEY, JWT_SECRET_KEY, APP_SECRET_KEY, APP_TOKEN, KEEP_ALIVE_SECRET, OPENWEATHER_API_KEY")


if __name__ == "__main__":
    main()
