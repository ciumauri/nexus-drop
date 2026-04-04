"""Redis: último resumo MarginGuard por utilizador (UI / SH-1 observabilidade)."""

from __future__ import annotations

import json
import logging
import os
from collections import defaultdict

from src.Infrastructure.Config.runtime_settings import get_runtime_bool, get_runtime_int
from datetime import datetime, timezone
from typing import Any, Dict, List, Optional

import redis

logger = logging.getLogger(__name__)

_KEY_PREFIX = "nexus:sh:user_margin:"


def _snapshot_ttl_sec() -> int:
    return max(60, get_runtime_int("NEXUS_SH_USER_MARGIN_SNAPSHOT_TTL_SEC", 7200))


def _client() -> Optional[redis.Redis]:
    url = (os.getenv("REDIS_URL") or "").strip()
    if not url:
        return None
    return redis.from_url(url, decode_responses=True)


def store_user_margin_snapshots_from_tick(
    margin_guard: Dict[str, Any],
) -> List[Dict[str, Any]]:
    """
    Grava um JSON por `campaign_user_id` presente no preview (último tick com status stub).
    Opt-out: NEXUS_SH_USER_MARGIN_SNAPSHOT_DISABLED=1
    """
    if get_runtime_bool("NEXUS_SH_USER_MARGIN_SNAPSHOT_DISABLED", default=False):
        return []
    if margin_guard.get("status") != "stub":
        return []
    preview = margin_guard.get("margin_watchlist_preview") or {}
    rows_in = preview.get("rows") or []
    if not rows_in:
        return []

    r = _client()
    if r is None:
        return []

    by_uid: Dict[str, List[Dict[str, Any]]] = defaultdict(list)
    for rrow in rows_in:
        uid = rrow.get("campaign_user_id")
        if not isinstance(uid, str) or not uid.strip():
            continue
        by_uid[uid].append(
            {
                "campaign_id": rrow.get("campaign_id"),
                "product_id": rrow.get("product_id"),
                "below_threshold": rrow.get("below_threshold"),
                "implied_margin_pct": rrow.get("implied_margin_pct"),
                "list_price_usd": rrow.get("list_price_usd"),
                "cost_usd": rrow.get("cost_usd"),
            }
        )

    ttl = max(300, min(int(_snapshot_ttl_sec()), 86400))
    mp = margin_guard.get("margin_policy") or {}
    now = datetime.now(timezone.utc).isoformat()
    written: List[Dict[str, Any]] = []
    for uid, rows in by_uid.items():
        thin = sum(1 for x in rows if x.get("below_threshold"))
        blob = {
            "updated_at": now,
            "threshold_pct": preview.get("threshold_pct"),
            "thin_margin_count": thin,
            "preview_rows": rows[:15],
            "margin_policy_violations": mp.get("violations_found"),
        }
        try:
            r.setex(f"{_KEY_PREFIX}{uid}", ttl, json.dumps(blob, separators=(",", ":")))
            written.append(
                {
                    "user_id": uid,
                    "thin_margin_count": thin,
                    "preview_row_count": len(rows),
                    "threshold_pct": preview.get("threshold_pct"),
                }
            )
        except redis.RedisError as e:
            logger.warning("user_margin_snapshot set falhou: %s", e)
    return written


def get_user_margin_snapshot(user_id: str) -> Optional[Dict[str, Any]]:
    r = _client()
    if r is None:
        return None
    try:
        raw = r.get(f"{_KEY_PREFIX}{user_id}")
        if not raw:
            return None
        return json.loads(raw)
    except (redis.RedisError, json.JSONDecodeError, TypeError):
        return None
