"""Lista e upsert de public.integrations via REST Supabase (service role).

Requer SUPABASE_URL + SUPABASE_SERVICE_ROLE_KEY. Sem credenciais, list retorna None
e o caller pode expor remote_available=false.
"""

from __future__ import annotations

import json
import logging
import os
from typing import Any, Dict, List, Optional
from urllib.parse import quote

import httpx

logger = logging.getLogger(__name__)

PLATFORMS = frozenset({"meli", "amazon", "shopee"})


def _base_and_key() -> tuple[str, str]:
    base = (os.getenv("SUPABASE_URL") or os.getenv("NEXT_PUBLIC_SUPABASE_URL") or "").strip().rstrip("/")
    key = (os.getenv("SUPABASE_SERVICE_ROLE_KEY") or "").strip()
    return base, key


def _headers() -> Optional[Dict[str, str]]:
    base, key = _base_and_key()
    if not base or not key:
        return None
    return {
        "apikey": key,
        "Authorization": f"Bearer {key}",
        "Content-Type": "application/json",
    }


def _mask_configured(settings: Any) -> Dict[str, Any]:
    s = settings if isinstance(settings, dict) else {}
    return {
        "has_client_id": bool(str(s.get("client_id", "")).strip()),
        "has_client_secret": bool(str(s.get("client_secret", "")).strip()),
        "has_access_token": bool(str(s.get("access_token", "")).strip()),
    }


def fetch_integration_row(user_id: str, platform: str) -> Optional[Dict[str, Any]]:
    """Devolve {settings, is_active} ou None se não existir / erro."""
    hdrs = _headers()
    base, _ = _base_and_key()
    if not hdrs or not base or not user_id or platform not in PLATFORMS:
        return None
    uid_q = quote(user_id, safe="")
    plat_q = quote(platform, safe="")
    url = (
        f"{base}/rest/v1/integrations?"
        f"user_id=eq.{uid_q}&platform=eq.{plat_q}&select=settings,is_active"
    )
    try:
        with httpx.Client(timeout=12.0) as client:
            r = client.get(url, headers=hdrs)
        if not r.is_success:
            logger.warning("integrations fetch failed: %s %s", r.status_code, r.text[:300])
            return None
        rows = r.json()
        if not isinstance(rows, list) or not rows:
            return None
        row = rows[0]
        if not isinstance(row, dict):
            return None
        st = row.get("settings")
        if st is not None and not isinstance(st, dict):
            st = {}
        return {
            "settings": st or {},
            "is_active": bool(row.get("is_active", True)),
        }
    except Exception as exc:  # pragma: no cover - rede
        logger.warning("integrations fetch exception: %s", exc)
        return None


def list_integrations_masked(user_id: str) -> Optional[List[Dict[str, Any]]]:
    """Vista fixa meli/amazon/shopee com credenciais mascaradas. None = Supabase indisponível."""
    hdrs = _headers()
    base, _ = _base_and_key()
    if not hdrs or not base:
        return None
    if not user_id:
        return []

    uid_q = quote(user_id, safe="")
    url = f"{base}/rest/v1/integrations?user_id=eq.{uid_q}&select=platform,is_active,updated_at,settings"

    try:
        with httpx.Client(timeout=12.0) as client:
            r = client.get(url, headers=hdrs)
        if not r.is_success:
            logger.warning("integrations list failed: %s %s", r.status_code, r.text[:300])
            return None
        rows = r.json()
        if not isinstance(rows, list):
            return None
    except Exception as exc:  # pragma: no cover
        logger.warning("integrations list exception: %s", exc)
        return None

    by_platform = {
        row["platform"]: row
        for row in rows
        if isinstance(row, dict) and row.get("platform") in PLATFORMS
    }

    out: List[Dict[str, Any]] = []
    for p in sorted(PLATFORMS):
        row = by_platform.get(p)
        if not row:
            out.append(
                {
                    "platform": p,
                    "is_active": True,
                    "updated_at": None,
                    "configured": _mask_configured({}),
                }
            )
            continue
        out.append(
            {
                "platform": p,
                "is_active": bool(row.get("is_active", True)),
                "updated_at": row.get("updated_at"),
                "configured": _mask_configured(row.get("settings")),
            }
        )
    return out


def upsert_integration(
    user_id: str,
    platform: str,
    settings: Dict[str, Any],
    is_active: bool,
) -> bool:
    if platform not in PLATFORMS or not user_id:
        return False
    hdrs = _headers()
    base, _ = _base_and_key()
    if not hdrs or not base:
        return False

    raw = json.dumps(settings, ensure_ascii=False)
    if len(raw) > 24_000:
        logger.warning("integrations settings too large")
        return False

    url = f"{base}/rest/v1/integrations?on_conflict=user_id,platform"
    payload = {
        "user_id": user_id,
        "platform": platform,
        "settings": settings,
        "is_active": is_active,
    }
    headers = {
        **hdrs,
        "Prefer": "resolution=merge-duplicates,return=minimal",
    }
    try:
        with httpx.Client(timeout=12.0) as client:
            r = client.post(url, json=payload, headers=headers)
        if not r.is_success:
            logger.warning("integrations upsert failed: %s %s", r.status_code, r.text[:400])
        return r.is_success
    except Exception as exc:  # pragma: no cover
        logger.warning("integrations upsert exception: %s", exc)
        return False
