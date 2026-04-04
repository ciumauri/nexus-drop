"""Mapeia pedidos bulk assíncronos → task_id Celery (Redis) para idempotência e dedup rápido."""

from __future__ import annotations

import hashlib
import json
import os
from typing import List, Optional

import redis

from src.Infrastructure.Config.runtime_settings import get_runtime_int

_PREFIX_IDEMP = "nexus:idemp:"
_PREFIX_FP = "nexus:bulk_fp:"
_KEY_MAX_LEN = 128


def _idempotency_ttl() -> int:
    return max(60, get_runtime_int("NEXUS_IDEMPOTENCY_TTL", 86400))


def _fingerprint_ttl() -> int:
    return max(30, get_runtime_int("NEXUS_BULK_FINGERPRINT_TTL", 600))


def _client() -> Optional[redis.Redis]:
    url = (os.getenv("REDIS_URL") or "").strip()
    if not url:
        return None
    return redis.from_url(url, decode_responses=True)


def normalize_idempotency_key(raw: Optional[str]) -> Optional[str]:
    if raw is None:
        return None
    s = raw.strip()
    if not s or len(s) > _KEY_MAX_LEN:
        return None
    if not all(c.isalnum() or c in "-_" for c in s):
        return None
    return s


def campaign_bulk_fingerprint(
    user_id: str,
    product_ids: List[int],
    target_markets: List[str],
    publish: bool,
) -> str:
    payload = {
        "user_id": user_id,
        "product_ids": sorted(product_ids),
        "target_markets": sorted(m.upper() for m in target_markets),
        "publish": publish,
    }
    b = json.dumps(payload, sort_keys=True, separators=(",", ":")).encode()
    return hashlib.sha256(b).hexdigest()


def publish_bulk_fingerprint(
    user_id: str,
    campaign_ids: List[int],
    target_markets: List[str],
) -> str:
    payload = {
        "user_id": user_id,
        "campaign_ids": sorted(campaign_ids),
        "target_markets": sorted(m.upper() for m in target_markets),
    }
    b = json.dumps(payload, sort_keys=True, separators=(",", ":")).encode()
    return hashlib.sha256(b).hexdigest()


def campaign_images_fingerprint(
    user_id: str,
    campaign_id: int,
    sins: Optional[List[str]],
) -> str:
    """Mesma normalização que o async task: `sins` None ou vazio → todas as chaves elegíveis."""
    norm = sorted(sins) if sins else None
    payload = {"user_id": user_id, "campaign_id": campaign_id, "sins": norm}
    b = json.dumps(payload, sort_keys=True, separators=(",", ":")).encode()
    return hashlib.sha256(b).hexdigest()


def _idem_key_hash(idem: str) -> str:
    return hashlib.sha256(idem.encode("utf-8")).hexdigest()[:32]


def lookup_bulk_task_id(
    *,
    user_id: str,
    kind: str,
    idempotency_key: Optional[str],
    body_fingerprint: str,
) -> Optional[str]:
    """Devolve task_id se já existir mapeamento; caso contrário None."""
    r = _client()
    if r is None:
        return None
    if idempotency_key:
        k = f"{_PREFIX_IDEMP}{kind}:{user_id}:{_idem_key_hash(idempotency_key)}"
    else:
        k = f"{_PREFIX_FP}{kind}:{user_id}:{body_fingerprint}"
    try:
        tid = r.get(k)
        return tid if tid else None
    except redis.RedisError:
        return None


def store_bulk_task_mapping(
    *,
    user_id: str,
    kind: str,
    task_id: str,
    idempotency_key: Optional[str],
    body_fingerprint: str,
) -> None:
    r = _client()
    if r is None:
        return
    ttl = _idempotency_ttl() if idempotency_key else _fingerprint_ttl()
    if idempotency_key:
        k = f"{_PREFIX_IDEMP}{kind}:{user_id}:{_idem_key_hash(idempotency_key)}"
    else:
        k = f"{_PREFIX_FP}{kind}:{user_id}:{body_fingerprint}"
    try:
        r.setex(k, ttl, task_id)
    except redis.RedisError:
        pass
