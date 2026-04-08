"""POST /tenant/admin/mining/run — só plataforma admin; enfileira Celery (mock)."""

from __future__ import annotations

from unittest.mock import MagicMock

import pytest
from fastapi.testclient import TestClient


def _mk_delay_mock(task_id: str):
    def _call(*_a, **_kw):
        r = MagicMock()
        r.id = task_id
        return r

    return MagicMock(side_effect=_call)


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
        "src.Infrastructure.celery_tasks.mining_aliexpress_tick.delay",
        _mk_delay_mock("task-ali"),
    )
    monkeypatch.setattr(
        "src.Infrastructure.celery_tasks.mining_marketplace_spy_tick.delay",
        _mk_delay_mock("task-spy"),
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


def test_mining_run_forbidden(client_non_admin):
    res = client_non_admin.post(
        "/tenant/admin/mining/run",
        params={"user_id": "regular"},
        json={"jobs": ["aliexpress"]},
    )
    assert res.status_code == 403


def test_mining_run_bad_job(client_admin):
    res = client_admin.post(
        "/tenant/admin/mining/run",
        params={"user_id": "admin-user"},
        json={"jobs": ["nope"]},
    )
    assert res.status_code == 400


def test_mining_run_both_default(client_admin):
    res = client_admin.post(
        "/tenant/admin/mining/run",
        params={"user_id": "admin-user"},
        json={},
    )
    assert res.status_code == 200
    body = res.json()
    assert body["ok"] is True
    assert len(body["tasks"]) == 2
    assert [t["task_name"] for t in body["tasks"]] == [
        "nexus.mining_marketplace_spy_tick",
        "nexus.mining_aliexpress_tick",
    ]


def test_mining_run_both_body_reordered_to_canonical(client_admin):
    """Pedido com AM-2 antes de AM-3 na lista → API enfileira na ordem reversa canónica."""
    res = client_admin.post(
        "/tenant/admin/mining/run",
        params={"user_id": "admin-user"},
        json={"jobs": ["aliexpress", "marketplace_spy"]},
    )
    assert res.status_code == 200
    assert [t["task_name"] for t in res.json()["tasks"]] == [
        "nexus.mining_marketplace_spy_tick",
        "nexus.mining_aliexpress_tick",
    ]


def test_mining_run_aliexpress_only(client_admin):
    res = client_admin.post(
        "/tenant/admin/mining/run",
        params={"user_id": "admin-user"},
        json={"jobs": ["aliexpress"]},
    )
    assert res.status_code == 200
    assert len(res.json()["tasks"]) == 1
    assert res.json()["tasks"][0]["task_name"] == "nexus.mining_aliexpress_tick"


def test_mining_run_spy_passes_spy_channel_ids_to_celery(client_admin, monkeypatch):
    spy_delay = _mk_delay_mock("task-spy-ch")
    monkeypatch.setattr(
        "src.Infrastructure.celery_tasks.mining_marketplace_spy_tick.delay",
        spy_delay,
    )
    res = client_admin.post(
        "/tenant/admin/mining/run",
        params={"user_id": "admin-user"},
        json={"jobs": ["marketplace_spy"], "spy_channel_ids": ["meli_br", "amazon_com_br"]},
    )
    assert res.status_code == 200
    spy_delay.assert_called_once()
    _args, kwargs = spy_delay.call_args
    assert kwargs.get("spy_channel_ids") == ["meli_br", "amazon_com_br"]
