"""Lock Redis para o pulso horário de self-healing (SH-4): evita corridas entre workers."""

from __future__ import annotations

import os
import uuid
from typing import Optional

import redis

_KEY = "nexus:sh:margin_tick_lock"
# Beat horário: TTL < 1h para o próximo tick poder adquirir.
_TTL_SEC = int(os.getenv("NEXUS_SH_MARGIN_LOCK_TTL_SEC", "3300"))


def _client() -> Optional[redis.Redis]:
    url = (os.getenv("REDIS_URL") or "").strip()
    if not url:
        return None
    return redis.from_url(url, decode_responses=True)


def try_acquire_sh_margin_tick_lock() -> tuple[bool, Optional[str]]:
    """
    SET NX + EX. Sem Redis: (True, None) — modo dev sem broker.
    Retorna (ok, token) para libertação opcional (não usada no stub horário).
    """
    r = _client()
    if r is None:
        return True, None
    token = str(uuid.uuid4())
    try:
        ok = bool(r.set(_KEY, token, nx=True, ex=max(60, _TTL_SEC)))
        return ok, token if ok else None
    except redis.RedisError:
        return True, None
