"""Associa task_id Celery ao user_id (Redis) para GET /tasks/{id} só pelo dono."""

from __future__ import annotations

import os
from typing import Optional

import redis

_OWNER_PREFIX = "nexus:task_owner:"
_DEFAULT_TTL = 86400


def _client() -> Optional[redis.Redis]:
    url = (os.getenv("REDIS_URL") or "").strip()
    if not url:
        return None
    return redis.from_url(url, decode_responses=True)


def task_owner_set(task_id: str, user_id: str, ttl_seconds: int = _DEFAULT_TTL) -> bool:
    r = _client()
    if r is None:
        return False
    try:
        r.setex(f"{_OWNER_PREFIX}{task_id}", ttl_seconds, user_id)
        return True
    except redis.RedisError:
        return False


def task_owner_get(task_id: str) -> Optional[str]:
    r = _client()
    if r is None:
        return None
    try:
        return r.get(f"{_OWNER_PREFIX}{task_id}")
    except redis.RedisError:
        return None


def task_owner_delete(task_id: str) -> None:
    r = _client()
    if r is None:
        return
    try:
        r.delete(f"{_OWNER_PREFIX}{task_id}")
    except redis.RedisError:
        pass
