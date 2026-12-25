# -*- coding: utf-8 -*-
"""
Static Media & Object Storage Service ($0 Egress)
Supports:
  1. Cloudflare R2 (when R2_PUBLIC_BASE_URL is configured)
  2. Hugging Face Datasets CDN (when HF_DATASET_REPO is configured, e.g. 'veysitasci/backend-uploads')
     - Public dataset (HF_DATASET_PUBLIC=true): direct permanent HF CDN URL (0ms)
     - Private dataset (default): server-side 0-byte HEAD with HF_TOKEN -> caches short-lived
       signed `us.aws.cdn.hf.co` URL (5 min TTL) and redirects client straight to AWS CDN
       (0 bytes proxied through Vercel, HF_TOKEN never leaves the backend).
"""
import os
import time
import threading
import logging
from typing import Optional
from urllib.parse import quote
import requests

logger = logging.getLogger(__name__)

# Thread-safe cache for short-lived signed Hugging Face CDN URLs (key -> (signed_url, expires_at))
_hf_signed_cache: dict[str, tuple[str, float]] = {}
_hf_cache_lock = threading.Lock()
_HF_SIGNED_TTL_SEC = int(os.getenv("HF_SIGNED_URL_TTL", "300"))  # 5 minutes


def get_r2_public_base_url() -> str:
    """Return normalized public R2/CDN base URL without trailing slash, or empty string if unconfigured."""
    raw = (os.getenv("R2_PUBLIC_BASE_URL") or "").strip()
    return raw.rstrip("/")


def get_hf_dataset_repo() -> str:
    """Return configured Hugging Face dataset repo (e.g. 'veysitasci/backend-uploads'), if enabled."""
    repo = (os.getenv("HF_DATASET_REPO") or "").strip()
    if repo:
        return repo
    # Auto-enable default dataset if HF_TOKEN is set and R2 is not configured
    if (os.getenv("HF_TOKEN") or "").strip() and not get_r2_public_base_url():
        return "veysitasci/backend-uploads"
    return ""


def _resolve_hf_signed_url(repo: str, relative_key: str) -> Optional[str]:
    """
    Resolve a file inside a Hugging Face dataset repo to a direct CDN URL.
    - Public dataset: returns direct resolve URL immediately.
    - Private dataset: performs a 0-byte HEAD with Bearer HF_TOKEN to obtain the temporary
      signed AWS CloudFront URL (`us.aws.cdn.hf.co`) and caches it for _HF_SIGNED_TTL_SEC.
    """
    key = relative_key.lstrip("/")
    encoded_key = quote(key, safe="/")
    resolve_url = f"https://huggingface.co/datasets/{repo}/resolve/main/{encoded_key}"

    is_public = (os.getenv("HF_DATASET_PUBLIC") or "false").strip().lower() == "true"
    if is_public:
        return resolve_url

    token = (os.getenv("HF_TOKEN") or "").strip()
    if not token:
        logger.warning("[HF-Storage] HF_DATASET_REPO is private but HF_TOKEN is missing")
        return None

    cache_key = f"{repo}:{key}"
    now = time.time()
    with _hf_cache_lock:
        cached = _hf_signed_cache.get(cache_key)
        if cached and cached[1] > now:
            return cached[0]

    try:
        resp = requests.head(
            resolve_url,
            headers={"Authorization": f"Bearer {token}"},
            allow_redirects=False,
            timeout=6,
        )
        if resp.status_code in (301, 302, 303, 307, 308):
            signed_loc = resp.headers.get("Location")
            if signed_loc:
                if signed_loc.startswith("/"):
                    signed_loc = f"https://huggingface.co{signed_loc}"
                with _hf_cache_lock:
                    if len(_hf_signed_cache) > 2000:
                        _hf_signed_cache.clear()
                    _hf_signed_cache[cache_key] = (signed_loc, now + _HF_SIGNED_TTL_SEC)
                return signed_loc
        if resp.status_code == 404:
            return None
        logger.warning(f"[HF-Storage] Unexpected status {resp.status_code} for {key}")
        return None
    except Exception as e:
        logger.warning(f"[HF-Storage] Signed redirect resolution failed for {key}: {e}")
        return None


def build_r2_url(relative_key: str) -> Optional[str]:
    """
    Build a direct CDN URL for a static media asset under `uploads/`.
    Priority:
      1. Cloudflare R2 (`R2_PUBLIC_BASE_URL`)
      2. Hugging Face Dataset CDN (`HF_DATASET_REPO` + `HF_TOKEN`)
    Returns None if neither remote storage provider is configured (falls back to local disk).
    """
    base = get_r2_public_base_url()
    key = relative_key.lstrip("/")
    if base:
        return f"{base}/{quote(key, safe='/')}"

    hf_repo = get_hf_dataset_repo()
    if hf_repo:
        return _resolve_hf_signed_url(hf_repo, key)

    return None


# Semantic alias for callers migrating off R2-specific naming
resolve_media_url = build_r2_url


def build_public_static_url(relative_key: str) -> Optional[str]:
    """
    Return a permanent, non-expiring CDN URL safe to embed in cached JSON responses.
    Returns None when using a private HF dataset (so JSON returns `/uploads/...`, which
    then dynamically 302-redirects to a fresh signed HF CDN URL on every download).
    """
    base = get_r2_public_base_url()
    key = relative_key.lstrip("/")
    if base:
        return f"{base}/{quote(key, safe='/')}"

    hf_repo = get_hf_dataset_repo()
    is_public = (os.getenv("HF_DATASET_PUBLIC") or "false").strip().lower() == "true"
    if hf_repo and is_public:
        return f"https://huggingface.co/datasets/{hf_repo}/resolve/main/{quote(key, safe='/')}"

    return None


def fetch_media_bytes(relative_key: str, timeout: int = 12) -> Optional[bytes]:
    """Fetch raw bytes of a media/JSON file from R2 or Hugging Face Dataset (for serverless read-only routes)."""
    base = get_r2_public_base_url()
    key = relative_key.lstrip("/")
    encoded_key = quote(key, safe="/")
    try:
        if base:
            resp = requests.get(f"{base}/{encoded_key}", timeout=timeout)
            return resp.content if resp.status_code == 200 else None

        hf_repo = get_hf_dataset_repo()
        if hf_repo:
            headers = {}
            token = (os.getenv("HF_TOKEN") or "").strip()
            if token:
                headers["Authorization"] = f"Bearer {token}"
            resp = requests.get(
                f"https://huggingface.co/datasets/{hf_repo}/resolve/main/{encoded_key}",
                headers=headers,
                timeout=timeout,
            )
            return resp.content if resp.status_code == 200 else None
    except Exception as e:
        logger.warning(f"[MediaStorage] Failed to fetch {key}: {e}")
    return None


def is_r2_upload_configured() -> bool:
    """Return True if all S3-compatible R2 write credentials are present."""
    return all(
        (os.getenv(k) or "").strip()
        for k in ("R2_ACCOUNT_ID", "R2_ACCESS_KEY_ID", "R2_SECRET_ACCESS_KEY", "R2_BUCKET_NAME")
    )


def _get_s3_client():
    import boto3
    from botocore.config import Config as BotoConfig

    account_id = os.environ["R2_ACCOUNT_ID"].strip()
    return boto3.client(
        "s3",
        endpoint_url=f"https://{account_id}.r2.cloudflarestorage.com",
        aws_access_key_id=os.environ["R2_ACCESS_KEY_ID"].strip(),
        aws_secret_access_key=os.environ["R2_SECRET_ACCESS_KEY"].strip(),
        region_name="auto",
        config=BotoConfig(signature_version="s3v4", retries={"max_attempts": 2}),
    )


def upload_fileobj_to_r2(
    file_obj,
    object_key: str,
    content_type: Optional[str] = None,
    cache_control: str = "public, max-age=31536000, immutable",
) -> Optional[str]:
    """
    Upload a file-like object to Cloudflare R2 (if configured) and return its public URL.
    Returns None if R2 credentials are not configured.
    """
    if not is_r2_upload_configured():
        return None

    bucket = os.environ["R2_BUCKET_NAME"].strip()
    key = object_key.lstrip("/")
    extra_args = {"CacheControl": cache_control}
    if content_type:
        extra_args["ContentType"] = content_type

    client = _get_s3_client()
    if hasattr(file_obj, "seek"):
        try:
            file_obj.seek(0)
        except Exception:
            pass
    client.upload_fileobj(file_obj, bucket, key, ExtraArgs=extra_args)
    logger.info(f"[R2] Uploaded {key} to bucket {bucket}")
    return build_r2_url(key) or f"/uploads/{key}"


def delete_from_r2(object_key: str) -> bool:
    """Delete an object from Cloudflare R2 if configured."""
    if not is_r2_upload_configured():
        return False
    try:
        bucket = os.environ["R2_BUCKET_NAME"].strip()
        key = object_key.lstrip("/")
        _get_s3_client().delete_object(Bucket=bucket, Key=key)
        logger.info(f"[R2] Deleted {key}")
        return True
    except Exception as e:
        logger.warning(f"[R2] Failed to delete {object_key}: {e}")
        return False
