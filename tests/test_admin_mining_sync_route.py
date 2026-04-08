"""POST /tenant/admin/mining/execute-sync — admin; corre lógica in-process (mock)."""

from __future__ import annotations

from unittest.mock import MagicMock

import pytest
from fastapi.testclient import TestClient


@pytest.fixture
def client_admin(monkeypatch):
    monkeypatch.setattr(
        "src.Infrastructure.Auth.user_id.is_supabase_jwt_enforced",
        lambda: False,
    )
    monkeypatch.setattr(
        "src.Infrastructure.Auth.platform_admin.is_platform_admin",
        lambda db, uid: uid == "admin-user",
    )
    monkeypatch.setattr(
        "src.Infrastructure.Persistence.database.SessionLocal",
        lambda: MagicMock(),
    )
    monkeypatch.setattr(
        "src.Application.Services.marketplace_spy.service.run_marketplace_spy_tick",
        lambda requester_user_id=None, spy_channel_ids=None: {"status": "ok", "candidates_total": 3},
    )
    monkeypatch.setattr(
        "src.Application.Services.aliexpress_mining_stub.run_aliexpress_mining_scan_stub",
        lambda requester_user_id=None: {"status": "stub", "pipeline": "AM-2"},
    )
    from src.main import app

    return TestClient(app)


def test_sync_forbidden(monkeypatch):
    monkeypatch.setattr(
        "src.Infrastructure.Auth.user_id.is_supabase_jwt_enforced",
        lambda: False,
    )
    monkeypatch.setattr(
        "src.Infrastructure.Auth.platform_admin.is_platform_admin",
        lambda db, uid: False,
    )
    monkeypatch.setattr(
        "src.Infrastructure.Persistence.database.SessionLocal",
        lambda: MagicMock(),
    )
    from src.main import app

    res = TestClient(app).post(
        "/tenant/admin/mining/execute-sync",
        params={"user_id": "u"},
        json={"jobs": ["marketplace_spy"]},
    )
    assert res.status_code == 403


def test_sync_both(client_admin):
    res = client_admin.post(
        "/tenant/admin/mining/execute-sync",
        params={"user_id": "admin-user"},
        json={},
    )
    assert res.status_code == 200
    body = res.json()
    assert body["ok"] is True
    assert body["marketplace_spy"]["candidates_total"] == 3
    assert body["aliexpress"]["pipeline"] == "AM-2"


def test_sync_spy_disabled(monkeypatch):
    monkeypatch.setattr(
        "src.Infrastructure.Auth.user_id.is_supabase_jwt_enforced",
        lambda: False,
    )
    monkeypatch.setattr(
        "src.Infrastructure.Auth.platform_admin.is_platform_admin",
        lambda db, uid: uid == "admin-user",
    )
    monkeypatch.setattr(
        "src.Infrastructure.Persistence.database.SessionLocal",
        lambda: MagicMock(),
    )
    monkeypatch.setattr(
        "src.Infrastructure.Config.runtime_settings.get_runtime_bool",
        lambda key, default=False: True if key == "NEXUS_MINING_SHOPEE_DISABLED" else default,
    )
    from src.main import app

    res = TestClient(app).post(
        "/tenant/admin/mining/execute-sync",
        params={"user_id": "admin-user"},
        json={"jobs": ["marketplace_spy"]},
    )
    assert res.status_code == 200
    assert res.json()["marketplace_spy"]["skipped"] is True
