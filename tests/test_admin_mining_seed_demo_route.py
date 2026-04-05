"""POST /tenant/admin/mining/seed-demo — só admin; serviço mockado."""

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

    def _seed(uid: str, count: int):
        assert uid == "admin-user"
        assert count == 3
        return {
            "ok": True,
            "product_ids": [101, 102, 103],
            "opportunity_ids": [201, 202, 203],
            "error": None,
        }

    monkeypatch.setattr(
        "src.Application.Services.mining_admin_seed.run_admin_seed_demo_mined",
        _seed,
    )
    from src.main import app

    return TestClient(app)


@pytest.fixture
def client_non_admin(monkeypatch):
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

    return TestClient(app)


def test_seed_demo_forbidden(client_non_admin):
    res = client_non_admin.post(
        "/tenant/admin/mining/seed-demo",
        params={"user_id": "x"},
        json={"count": 1},
    )
    assert res.status_code == 403


def test_seed_demo_ok(client_admin):
    res = client_admin.post(
        "/tenant/admin/mining/seed-demo",
        params={"user_id": "admin-user"},
        json={"count": 3},
    )
    assert res.status_code == 200
    body = res.json()
    assert body["ok"] is True
    assert body["product_ids"] == [101, 102, 103]
    assert len(body["opportunity_ids"]) == 3


def test_seed_demo_service_error(client_admin, monkeypatch):
    monkeypatch.setattr(
        "src.Application.Services.mining_admin_seed.run_admin_seed_demo_mined",
        lambda uid, c: {"ok": False, "product_ids": [], "opportunity_ids": [], "error": "db down"},
    )
    res = client_admin.post(
        "/tenant/admin/mining/seed-demo",
        params={"user_id": "admin-user"},
        json={"count": 1},
    )
    assert res.status_code == 500
