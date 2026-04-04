"""IMG-2 — gravar imagens de campanha no Supabase Storage (service role).

Requer SUPABASE_URL + SUPABASE_SERVICE_ROLE_KEY; bucket criado no projeto
(ver docs/supabase/storage_campaign_images.sql).
"""

from __future__ import annotations

import logging
import os
import re
from datetime import datetime, timezone
from typing import Any, Dict, Optional, Tuple
from urllib.parse import quote

import httpx

from src.Infrastructure.Config.runtime_settings import get_runtime_bool, get_runtime_str

logger = logging.getLogger(__name__)


def _base_and_key() -> Tuple[str, str]:
    base = (
        os.getenv("SUPABASE_URL") or os.getenv("NEXT_PUBLIC_SUPABASE_URL") or ""
    ).strip().rstrip("/")
    key = (os.getenv("SUPABASE_SERVICE_ROLE_KEY") or "").strip()
    return base, key


def is_campaign_image_storage_configured() -> bool:
    base, key = _base_and_key()
    if not base or not key:
        return False
    if not get_runtime_bool("NEXUS_IMAGE_STORAGE_UPLOAD", default=False):
        return False
    return bool(default_bucket())


def default_bucket() -> str:
    v = get_runtime_str("NEXUS_IMAGE_STORAGE_BUCKET", "nexus-campaign-images").strip()
    return v if v else "nexus-campaign-images"


def _safe_sin_segment(sin_key: str) -> str:
    s = re.sub(r"[^a-zA-Z0-9._-]+", "_", (sin_key or "img").strip())[:80]
    return s or "img"


def _encode_object_path(path: str) -> str:
    return "/".join(quote(part, safe="") for part in path.split("/"))


def public_object_url(bucket: str, object_path: str) -> str:
    base, _ = _base_and_key()
    enc = _encode_object_path(object_path)
    return f"{base}/storage/v1/object/public/{bucket}/{enc}"


def download_image_bytes(source_url: str, timeout_sec: float = 45.0) -> Tuple[Optional[bytes], Optional[str]]:
    try:
        with httpx.Client(timeout=timeout_sec, follow_redirects=True) as client:
            r = client.get(
                source_url,
                headers={
                    "User-Agent": "NexusDrop-ImageStorage/1.0",
                },
            )
        if not r.is_success:
            return None, f"download HTTP {r.status_code}"
        data = r.content
        if not data:
            return None, "download vazio"
        return data, None
    except Exception as exc:  # pragma: no cover - rede
        logger.warning("download imagem falhou: %s", exc)
        return None, str(exc)[:300]


def upload_bytes(
    *,
    bucket: str,
    object_path: str,
    data: bytes,
    content_type: str = "image/png",
) -> Tuple[bool, Optional[str]]:
    base, key = _base_and_key()
    if not base or not key:
        return False, "Supabase não configurado"

    url = f"{base}/storage/v1/object/{quote(bucket, safe='')}/{_encode_object_path(object_path)}"
    headers = {
        "apikey": key,
        "Authorization": f"Bearer {key}",
        "Content-Type": content_type,
        "x-upsert": "true",
    }
    try:
        with httpx.Client(timeout=60.0) as client:
            r = client.post(url, content=data, headers=headers)
        if not r.is_success:
            return False, f"storage HTTP {r.status_code}: {r.text[:400]}"
        return True, None
    except Exception as exc:  # pragma: no cover
        logger.warning("upload storage falhou: %s", exc)
        return False, str(exc)[:300]


def persist_dalle_entry_to_storage(
    *,
    user_id: str,
    campaign_id: int,
    sin_key: str,
    dalle_url: str,
    existing_meta: Optional[Dict[str, Any]] = None,
) -> Dict[str, Any]:
    """
    Devolve metadata enriquecida: `url` passa a ser a pública estável quando o upload corre;
    mantém `dalle_temporary_url` com o link original.
    """
    meta: Dict[str, Any] = dict(existing_meta) if isinstance(existing_meta, dict) else {}
    meta["dalle_temporary_url"] = dalle_url
    meta["url"] = dalle_url

    bucket = default_bucket()
    segment = _safe_sin_segment(sin_key)
    object_path = f"{user_id}/{campaign_id}/{segment}.png"

    blob, err = download_image_bytes(dalle_url)
    if err or not blob:
        meta["storage_error"] = err or "download falhou"
        return meta

    ok, up_err = upload_bytes(
        bucket=bucket,
        object_path=object_path,
        data=blob,
        content_type="image/png",
    )
    if not ok:
        meta["storage_error"] = up_err or "upload falhou"
        return meta

    stable = public_object_url(bucket, object_path)
    meta["url"] = stable
    meta["storage_bucket"] = bucket
    meta["storage_path"] = object_path
    meta["stored_at"] = datetime.now(timezone.utc).isoformat()
    meta.pop("storage_error", None)
    return meta


def enrich_stamped_images_with_storage(
    *,
    user_id: str,
    campaign_id: int,
    stamped: Dict[str, Any],
) -> Dict[str, Any]:
    """Processa cada entrada com `url` (DALL·E) e substitui por URL estável quando possível."""
    if not is_campaign_image_storage_configured():
        return stamped
    out: Dict[str, Any] = {}
    for sin_key, meta in stamped.items():
        if not isinstance(meta, dict):
            out[sin_key] = meta
            continue
        dalle = meta.get("url")
        if not isinstance(dalle, str) or not dalle.strip():
            out[sin_key] = meta
            continue
        out[sin_key] = persist_dalle_entry_to_storage(
            user_id=user_id,
            campaign_id=campaign_id,
            sin_key=str(sin_key),
            dalle_url=dalle.strip(),
            existing_meta=meta,
        )
    return out
