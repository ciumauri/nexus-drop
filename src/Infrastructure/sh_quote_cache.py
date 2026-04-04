"""SH-4 — cache Redis JSON para cotações / preços (extensão de SH-2)."""

from __future__ import annotations

import hashlib
import json
import logging
import os
from typing import Any, Dict, Optional

import redis

from src.Infrastructure.Config.runtime_settings import get_runtime_int

logger = logging.getLogger(__name__)

_PREFIX = "nexus:sh:quote:"


def _default_ttl() -> int:
    return max(30, get_runtime_int("NEXUS_SH_QUOTE_CACHE_TTL_SEC", 3600))


def _client() -> Optional[redis.Redis]:
    url = (os.getenv("REDIS_URL") or "").strip()
    if not url:
        return None
    return redis.from_url(url, decode_responses=True)


def quote_cache_redis_ok() -> bool:
    return _client() is not None


def quote_cache_key_for_url(url: str) -> str:
    """Chave estável por URL (hash); evita chaves Redis gigantes."""
    norm = (url or "").strip()
    h = hashlib.sha256(norm.encode("utf-8")).hexdigest()[:48]
    return f"{_PREFIX}url:{h}"


def quote_cache_get_json(cache_key: str) -> Optional[Dict[str, Any]]:
    r = _client()
    if r is None:
        return None
    try:
        raw = r.get(cache_key)
        if not raw:
            return None
        return json.loads(raw)
    except (redis.RedisError, json.JSONDecodeError, TypeError) as e:
        logger.debug("quote_cache get %s: %s", cache_key[-20:], e)
        return None


def quote_cache_set_json(
    cache_key: str,
    data: Dict[str, Any],
    ttl_sec: Optional[int] = None,
) -> bool:
    r = _client()
    if r is None:
        return False
    ttl = ttl_sec if ttl_sec is not None else _default_ttl()
    ttl = max(30, min(int(ttl), 86400 * 7))
    try:
        payload = json.dumps(data, separators=(",", ":"))
        return bool(r.setex(cache_key, ttl, payload))
    except (redis.RedisError, TypeError, ValueError) as e:
        logger.warning("quote_cache set falhou: %s", e)
        return False


def quote_cache_get_for_product_url(url: str) -> Optional[Dict[str, Any]]:
    return quote_cache_get_json(quote_cache_key_for_url(url))


def quote_cache_set_for_product_url(
    url: str,
    data: Dict[str, Any],
    ttl_sec: Optional[int] = None,
) -> bool:
    return quote_cache_set_json(
        quote_cache_key_for_url(url),
        data,
        ttl_sec=ttl_sec,
    )
