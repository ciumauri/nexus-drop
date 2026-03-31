"""Insere eventos em public.activity_logs via REST Supabase (service role).

Requer SUPABASE_URL + SUPABASE_SERVICE_ROLE_KEY. Sem credenciais, operações são no-op.
"""

from __future__ import annotations

import logging
import os
from typing import Any, Dict, Optional

import httpx

logger = logging.getLogger(__name__)

_VALID_LEVELS = frozenset({"info", "success", "warning", "error"})


def log_nexus_activity(
    user_id: str,
    message: str,
    level: str = "info",
    metadata: Optional[Dict[str, Any]] = None,
) -> bool:
    """Regista um evento visível no feed do dashboard (RLS: só o dono lê)."""
    if not user_id or not message:
        return False
    if level not in _VALID_LEVELS:
        level = "info"

    base = (os.getenv("SUPABASE_URL") or os.getenv("NEXT_PUBLIC_SUPABASE_URL") or "").strip().rstrip("/")
    key = (os.getenv("SUPABASE_SERVICE_ROLE_KEY") or "").strip()
    if not base or not key:
        return False

    url = f"{base}/rest/v1/activity_logs"
    payload = {
        "user_id": user_id,
        "message": message[:10000],
        "level": level,
        "metadata": metadata if metadata is not None else {},
    }
    headers = {
        "apikey": key,
        "Authorization": f"Bearer {key}",
        "Content-Type": "application/json",
        "Prefer": "return=minimal",
    }

    try:
        with httpx.Client(timeout=12.0) as client:
            r = client.post(url, json=payload, headers=headers)
        if not r.is_success:
            logger.warning(
                "activity_logs insert falhou: %s %s",
                r.status_code,
                r.text[:500],
            )
        return r.is_success
    except Exception as exc:  # pragma: no cover - rede
        logger.warning("activity_logs insert exceção: %s", exc)
        return False
