# -*- coding: utf-8 -*-
"""
Zero-Extraction Hugging Face Archive & Upload JSON Store ($0 Render Free / Serverless)
-------------------------------------------------------------------------------------
On Docker / Render Free where `uploads/` is absent from the git repo:
  1. Small unpacked JSON files (`esmahusna/`, `takvim/`, `tarih/`, `content/`,
     `quran_text/`, `sehirler_ilceler_kod.json`) are fetched on-demand from
     Hugging Face Dataset (`veysitasci/backend-uploads`) and cached locally under
     `uploads/`.
  2. Large text datasets (`quran_data.zip` ~111 MB, `hadith_data.zip` ~100 MB,
     `tefsir_data.zip` ~98 MB) are streamed directly to disk (1 MB chunks, no RAM
     spike) and read in-place via `zipfile.ZipFile` with O(1) central-directory
     lookup (~0.5 ms/read, ~309 MB disk instead of ~1.7 GB extracted!).
"""
import json
import logging
import os
import threading
import zipfile
from typing import Any, Dict, List, Optional, Tuple

import requests

logger = logging.getLogger(__name__)

_BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
_ARCHIVE_LOCK = threading.Lock()
_PER_ARCHIVE_LOCKS: Dict[str, threading.Lock] = {}
_OPEN_ARCHIVES: Dict[str, "ZipArchiveReader"] = {}
_JSON_MEM_CACHE: Dict[str, Any] = {}
_JSON_CACHE_LOCK = threading.Lock()
_PREFETCH_STARTED = False
_ESMA_LANGS_CACHE: Optional[List[str]] = None


def _get_hf_config() -> Tuple[str, str]:
    try:
        from backend.services.r2_storage import get_hf_dataset_repo
    except ImportError:
        from services.r2_storage import get_hf_dataset_repo
    repo = get_hf_dataset_repo()
    token = (os.getenv("HF_TOKEN") or "").strip()
    return repo, token


def _get_archives_dir() -> str:
    candidates = [
        os.path.join(_BASE_DIR, "data", "hf_archives"),
        "/tmp/fikir_hf_archives",
    ]
    for path in candidates:
        try:
            os.makedirs(path, exist_ok=True)
            test_file = os.path.join(path, ".write_test")
            with open(test_file, "wb") as f:
                f.write(b"1")
            os.remove(test_file)
            return path
        except Exception:
            continue
    return "/tmp/fikir_hf_archives"


def _get_lock_for(zip_name: str) -> threading.Lock:
    with _ARCHIVE_LOCK:
        lock = _PER_ARCHIVE_LOCKS.get(zip_name)
        if lock is None:
            lock = threading.Lock()
            _PER_ARCHIVE_LOCKS[zip_name] = lock
        return lock


class ZipArchiveReader:
    """Thread-safe random-access reader over a local .zip archive without extracting it."""

    def __init__(self, zip_path: str):
        self.zip_path = zip_path
        self._lock = threading.Lock()
        self._zf = zipfile.ZipFile(zip_path, "r")
        self._files: Dict[str, int] = {}
        self._children_dirs: Dict[str, set] = {}
        self._children_files: Dict[str, List[Tuple[str, int]]] = {}
        self._build_index()

    def _build_index(self):
        for info in self._zf.infolist():
            name = info.filename.replace("\\", "/")
            if name.endswith("/"):
                continue
            self._files[name] = info.file_size
            parts = name.split("/")
            # Index parent -> child directories
            for i in range(len(parts) - 1):
                parent = "/".join(parts[:i])
                child = parts[i]
                if i < len(parts) - 1:
                    if i == len(parts) - 2:
                        # Direct file under directory "/".join(parts[:-1])
                        dir_key = "/".join(parts[:-1])
                        self._children_files.setdefault(dir_key, []).append((parts[-1], info.file_size))
                    if i < len(parts) - 1:
                        # Record subdirectory relationship
                        self._children_dirs.setdefault(parent, set()).add(child)

        # Ensure parent dirs of every directory are indexed too
        # (already covered by the loop above because for a/b/c.json:
        #  i=0 -> parent="" child="a"; i=1 -> parent="a" child="b";
        #  and for i=1 (len-2) -> dir_key="a/b" gets ("c.json", size))

    @staticmethod
    def _norm(path: str) -> str:
        return path.replace("\\", "/").strip("/")

    def exists(self, arc_path: str) -> bool:
        return self._norm(arc_path) in self._files

    def dir_exists(self, prefix: str) -> bool:
        key = self._norm(prefix)
        return key in self._children_dirs or key in self._children_files

    def list_dirs(self, prefix: str) -> List[str]:
        key = self._norm(prefix)
        return sorted(self._children_dirs.get(key, set()))

    def list_files(self, prefix: str, suffix: str = "") -> List[Tuple[str, int]]:
        key = self._norm(prefix)
        items = self._children_files.get(key, [])
        if suffix:
            items = [(n, sz) for n, sz in items if n.endswith(suffix)]
        return sorted(items, key=lambda x: x[0])

    def read_bytes(self, arc_path: str) -> Optional[bytes]:
        key = self._norm(arc_path)
        if key not in self._files:
            return None
        with self._lock:
            try:
                return self._zf.read(key)
            except Exception as e:
                logger.warning(f"[HF-Archive] Read failed for {key} in {self.zip_path}: {e}")
                return None

    def read_json(self, arc_path: str) -> Optional[Any]:
        raw = self.read_bytes(arc_path)
        if raw is None:
            return None
        try:
            return json.loads(raw.decode("utf-8"))
        except Exception as e:
            logger.warning(f"[HF-Archive] JSON decode failed for {arc_path}: {e}")
            return None


def _stream_download_zip(repo: str, token: str, zip_name: str, dest_path: str) -> bool:
    """Stream a zip file from Hugging Face dataset directly to disk in 1 MB chunks."""
    url = f"https://huggingface.co/datasets/{repo}/resolve/main/{zip_name}"
    headers = {"Authorization": f"Bearer {token}"} if token else {}
    tmp_path = f"{dest_path}.part"
    try:
        logger.info(f"⬇️ [HF-Archive] Downloading {zip_name} from {repo} ...")
        with requests.get(url, headers=headers, stream=True, timeout=(10, 180)) as resp:
            if resp.status_code != 200:
                logger.warning(f"⚠️ [HF-Archive] Failed to download {zip_name}: HTTP {resp.status_code}")
                return False
            os.makedirs(os.path.dirname(dest_path), exist_ok=True)
            total = 0
            with open(tmp_path, "wb") as f:
                for chunk in resp.iter_content(chunk_size=1024 * 1024):
                    if chunk:
                        f.write(chunk)
                        total += len(chunk)
        # Validate zip integrity before moving into place
        if not zipfile.is_zipfile(tmp_path):
            logger.error(f"❌ [HF-Archive] Downloaded file is not a valid zip: {zip_name}")
            try:
                os.remove(tmp_path)
            except OSError:
                pass
            return False
        os.replace(tmp_path, dest_path)
        logger.info(f"✅ [HF-Archive] Ready: {zip_name} ({round(total / (1024 * 1024), 1)} MB)")
        return True
    except Exception as e:
        logger.error(f"❌ [HF-Archive] Error downloading {zip_name}: {e}")
        try:
            if os.path.exists(tmp_path):
                os.remove(tmp_path)
        except OSError:
            pass
        return False


def get_archive(zip_name: str, download_if_missing: bool = True) -> Optional[ZipArchiveReader]:
    """Return an indexed ZipArchiveReader for a HF zip archive (downloading once if absent)."""
    cached = _OPEN_ARCHIVES.get(zip_name)
    if cached is not None:
        return cached

    lock = _get_lock_for(zip_name)
    with lock:
        cached = _OPEN_ARCHIVES.get(zip_name)
        if cached is not None:
            return cached

        archives_dir = _get_archives_dir()
        dest_path = os.path.join(archives_dir, zip_name)

        # Also check if an existing local zip exists in uploads/ (e.g. uploads/hadith_data.zip)
        if not (os.path.isfile(dest_path) and zipfile.is_zipfile(dest_path)):
            local_upload_zip = os.path.join(_BASE_DIR, "uploads", zip_name)
            if os.path.isfile(local_upload_zip) and zipfile.is_zipfile(local_upload_zip):
                dest_path = local_upload_zip
            elif download_if_missing:
                repo, token = _get_hf_config()
                if not repo:
                    return None
                if not _stream_download_zip(repo, token, zip_name, dest_path):
                    return None
            else:
                return None

        try:
            reader = ZipArchiveReader(dest_path)
            _OPEN_ARCHIVES[zip_name] = reader
            return reader
        except Exception as e:
            logger.error(f"❌ [HF-Archive] Failed to open {dest_path}: {e}")
            return None


def load_upload_json(relative_key: str, local_base_dir: Optional[str] = None, cache_in_memory: bool = True) -> Optional[Any]:
    """
    Load a JSON file under `uploads/<relative_key>`:
      1. Local disk (`uploads/<relative_key>`)
      2. Memory cache
      3. Hugging Face Dataset (`fetch_media_bytes`) + best-effort write to local `uploads/`
    """
    key = relative_key.replace("\\", "/").lstrip("/")
    base = local_base_dir or _BASE_DIR
    local_path = os.path.join(base, "uploads", *key.split("/"))

    if os.path.isfile(local_path):
        try:
            with open(local_path, "r", encoding="utf-8") as f:
                return json.load(f)
        except Exception as e:
            logger.warning(f"[HF-Archive] Local read failed for {local_path}: {e}")

    if cache_in_memory:
        with _JSON_CACHE_LOCK:
            if key in _JSON_MEM_CACHE:
                return _JSON_MEM_CACHE[key]

    try:
        try:
            from backend.services.r2_storage import fetch_media_bytes
        except ImportError:
            from services.r2_storage import fetch_media_bytes

        raw = fetch_media_bytes(key, timeout=20)
        if raw is not None:
            parsed = json.loads(raw.decode("utf-8"))
            try:
                os.makedirs(os.path.dirname(local_path), exist_ok=True)
                with open(local_path, "wb") as f:
                    f.write(raw)
            except Exception:
                pass
            if cache_in_memory:
                with _JSON_CACHE_LOCK:
                    if len(_JSON_MEM_CACHE) > 256:
                        _JSON_MEM_CACHE.clear()
                    _JSON_MEM_CACHE[key] = parsed
            return parsed
    except Exception as e:
        logger.warning(f"[HF-Archive] Remote JSON fetch failed for {key}: {e}")

    return None


def list_esmahusna_languages(local_base_dir: Optional[str] = None) -> List[str]:
    """Return sorted Esmaul Husna language codes from local uploads/ or Hugging Face."""
    global _ESMA_LANGS_CACHE
    base = local_base_dir or _BASE_DIR
    esma_dir = os.path.join(base, "uploads", "esmahusna")
    if os.path.isdir(esma_dir):
        langs = sorted(
            f[:-5] for f in os.listdir(esma_dir)
            if f.endswith(".json") and f != "audio"
        )
        if langs:
            return langs

    if _ESMA_LANGS_CACHE:
        return list(_ESMA_LANGS_CACHE)

    # Check other_assets.zip if already cached locally
    other = get_archive("other_assets.zip", download_if_missing=False)
    if other:
        langs = sorted(n[:-5] for n, _ in other.list_files("esmahusna", ".json"))
        if langs:
            _ESMA_LANGS_CACHE = langs
            return list(langs)

    # Query Hugging Face tree API for esmahusna/
    repo, token = _get_hf_config()
    if repo:
        try:
            url = f"https://huggingface.co/api/datasets/{repo}/tree/main/esmahusna"
            headers = {"Authorization": f"Bearer {token}"} if token else {}
            resp = requests.get(url, headers=headers, timeout=10)
            if resp.status_code == 200:
                langs = sorted(
                    os.path.basename(item["path"])[:-5]
                    for item in resp.json()
                    if item.get("type") == "file" and str(item.get("path", "")).endswith(".json")
                )
                if langs:
                    _ESMA_LANGS_CACHE = langs
                    return list(langs)
        except Exception as e:
            logger.warning(f"[HF-Archive] Failed to list esmahusna languages from HF: {e}")

    return ["ar", "en", "tr"]


def _extract_other_assets_if_needed():
    """Download and extract small other_assets.zip (~23 MB) into uploads/ if small datasets are absent."""
    uploads_dir = os.path.join(_BASE_DIR, "uploads")
    sentinel = os.path.join(uploads_dir, "quran_text", "ayetler.json")
    esma_sentinel = os.path.join(uploads_dir, "esmahusna", "tr.json")
    if os.path.isfile(sentinel) and os.path.isfile(esma_sentinel):
        return

    reader = get_archive("other_assets.zip", download_if_missing=True)
    if not reader:
        return

    try:
        os.makedirs(uploads_dir, exist_ok=True)
        with reader._lock:
            for member in reader._zf.namelist():
                norm = member.replace("\\", "/")
                if norm.startswith("/") or ".." in norm:
                    continue
                target = os.path.join(uploads_dir, *norm.split("/"))
                if norm.endswith("/"):
                    os.makedirs(target, exist_ok=True)
                elif not os.path.exists(target):
                    os.makedirs(os.path.dirname(target), exist_ok=True)
                    with reader._zf.open(member) as src, open(target, "wb") as dst:
                        dst.write(src.read())
        logger.info("✅ [HF-Archive] Extracted small other_assets.zip into uploads/")
    except Exception as e:
        logger.warning(f"⚠️ [HF-Archive] Partial extraction warning for other_assets.zip: {e}")


def start_background_prefetch():
    """
    Background startup hydrator for Render Free Docker:
      - Extracts small other_assets.zip (~23 MB -> esmahusna, takvim, tarih, content, quran_text)
      - Pre-downloads quran_data.zip (111 MB), hadith_data.zip (100 MB), tefsir_data.zip (98 MB)
        WITHOUT extracting them (kept compressed, read directly in O(1) via ZipArchiveReader).
    """
    global _PREFETCH_STARTED
    if _PREFETCH_STARTED:
        return
    if os.getenv("VERCEL") or os.getenv("DISABLE_HF_PREFETCH", "").lower() in ("1", "true"):
        return

    repo, _ = _get_hf_config()
    if not repo:
        return

    # Skip if full local uploads already exist (local development)
    if (
        os.path.isdir(os.path.join(_BASE_DIR, "uploads", "quran_data"))
        and os.path.isdir(os.path.join(_BASE_DIR, "uploads", "hadith_data"))
        and os.path.isdir(os.path.join(_BASE_DIR, "uploads", "tefsir"))
    ):
        return

    _PREFETCH_STARTED = True

    def _worker():
        try:
            logger.info("☁️ [HF-Archive] Background prefetch started (zero-extraction mode)...")
            _extract_other_assets_if_needed()
            for pkg in ("quran_data.zip", "hadith_data.zip", "tefsir_data.zip"):
                get_archive(pkg, download_if_missing=True)
            logger.info("🎉 [HF-Archive] Background prefetch complete! All datasets ready.")
        except Exception as e:
            logger.error(f"❌ [HF-Archive] Background prefetch error: {e}")

    t = threading.Thread(target=_worker, name="hf-archive-prefetch", daemon=True)
    t.start()
