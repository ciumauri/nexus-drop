"""Integração opcional: Redis (idempotência bulk) e smoke da API.

Correr com: ``RUN_INTEGRATION=1`` e ``REDIS_URL`` (e ``DATABASE_URL`` para ``/health``).
"""

from __future__ import annotations

import hashlib
import os
import uuid

import pytest
import redis

from src.Infrastructure.bulk_idempotency import (
    campaign_bulk_fingerprint,
    lookup_bulk_task_id,
    store_bulk_task_mapping,
)


def _integration_enabled() -> bool:
    return (os.getenv("RUN_INTEGRATION") or "").strip() == "1"


def _redis_url() -> str:
    return (os.getenv("REDIS_URL") or "").strip()


def _idem_redis_key(kind: str, user_id: str, idem: str) -> str:
    h = hashlib.sha256(idem.encode("utf-8")).hexdigest()[:32]
    return f"nexus:idemp:{kind}:{user_id}:{h}"


def _fp_redis_key(kind: str, user_id: str, fp: str) -> str:
    return f"nexus:bulk_fp:{kind}:{user_id}:{fp}"


skip_integration = pytest.mark.skipif(
    not _integration_enabled(),
    reason="defina RUN_INTEGRATION=1 para testes de integração",
)
skip_no_redis = pytest.mark.skipif(
    not _redis_url(),
    reason="REDIS_URL em falta",
)


@pytest.mark.integration
@skip_integration
@skip_no_redis
def test_redis_bulk_idempotency_idempotency_key_roundtrip():
    uid = f"itest-{uuid.uuid4().hex[:12]}"
    idem = f"idem-{uuid.uuid4().hex}"
    fp = campaign_bulk_fingerprint(uid, [1, 2], ["MELI"], False)
    tid = f"fake-task-{uuid.uuid4().hex}"
    kind = "campaign_bulk"
    r = redis.from_url(_redis_url(), decode_responses=True)
    key = _idem_redis_key(kind, uid, idem)
    try:
        store_bulk_task_mapping(
            user_id=uid,
            kind=kind,
            task_id=tid,
            idempotency_key=idem,
            body_fingerprint=fp,
        )
        got = lookup_bulk_task_id(
            user_id=uid,
            kind=kind,
            idempotency_key=idem,
            body_fingerprint=fp,
        )
        assert got == tid
    finally:
        r.delete(key)


@pytest.mark.integration
@skip_integration
@skip_no_redis
def test_redis_bulk_idempotency_fingerprint_roundtrip():
    uid = f"itest-{uuid.uuid4().hex[:12]}"
    fp = campaign_bulk_fingerprint(uid, [9, 7], ["meli"], True)
    tid = f"fake-task-{uuid.uuid4().hex}"
    kind = "publish_bulk"
    r = redis.from_url(_redis_url(), decode_responses=True)
    key = _fp_redis_key(kind, uid, fp)
    try:
        store_bulk_task_mapping(
            user_id=uid,
            kind=kind,
            task_id=tid,
            idempotency_key=None,
            body_fingerprint=fp,
        )
        got = lookup_bulk_task_id(
            user_id=uid,
            kind=kind,
            idempotency_key=None,
            body_fingerprint=fp,
        )
        assert got == tid
    finally:
        r.delete(key)


@pytest.mark.integration
@skip_integration
@skip_no_redis
def test_redis_ping():
    r = redis.from_url(_redis_url(), decode_responses=True)
    assert r.ping() is True


@pytest.mark.integration
@skip_integration
@pytest.mark.skipif(
    not (os.getenv("DATABASE_URL") or "").strip(),
    reason="DATABASE_URL em falta (import da app)",
)
def test_health_json_shape():
    from fastapi.testclient import TestClient

    from src.main import app

    client = TestClient(app)
    res = client.get("/health")
    assert res.status_code == 200
    body = res.json()
    assert body.get("status") == "healthy"
    services = body.get("services") or {}
    assert "redis_ping" in services
    assert "celery_broker" in services
