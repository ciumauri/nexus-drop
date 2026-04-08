"""Contrato das respostas JSON das rotas admin de mineração (lógica real AM-3/AM-2 em modo stub)."""

from __future__ import annotations

import re
from unittest.mock import MagicMock

import pytest
from fastapi.testclient import TestClient

from src.Application.Services.marketplace_spy.registry import list_registered_marketplace_spy_ids


@pytest.fixture
def client_admin_real_mining(monkeypatch):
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
    from src.main import app

    return TestClient(app)


def _assert_marketplace_spy_shape(spy: dict, *, expect_channel_ids: set[str] | None = None) -> None:
    assert spy.get("status") == "ok"
    assert spy.get("strategy") == "multi_marketplace_spy"
    assert spy.get("spy_mode") in ("stub", "playwright")
    assert spy.get("spy_scope") in ("all", "channels")
    assert isinstance(spy.get("spy_channels_run"), list)
    assert isinstance(spy.get("channels"), dict)
    assert isinstance(spy.get("candidates_total"), int)
    assert isinstance(spy.get("max_persists_per_tick"), int)
    assert spy["max_persists_per_tick"] >= 0
    assert isinstance(spy.get("stub_persist_attempted"), int)
    assert isinstance(spy.get("stub_persist_details"), list)

    registered = set(list_registered_marketplace_spy_ids())
    pids = expect_channel_ids if expect_channel_ids is not None else registered
    assert set(spy["channels"].keys()) == pids
    assert set(spy.get("spy_channels_run") or []) == pids
    if expect_channel_ids is not None:
        assert spy.get("spy_scope") == "channels"
    else:
        assert spy.get("spy_scope") == "all"
    for pid, meta in spy["channels"].items():
        assert pid in registered
        if "error" in meta:
            assert isinstance(meta["error"], str)
            assert "display_name" in meta
        else:
            assert isinstance(meta.get("count"), int)
            assert isinstance(meta.get("display_name"), str)
            assert meta["count"] >= 0

    total_from_channels = sum(
        spy["channels"][p].get("count", 0)
        if "error" not in spy["channels"][p]
        else 0
        for p in pids
    )
    assert spy["candidates_total"] == total_from_channels

    for row in spy["stub_persist_details"]:
        assert "channel_id" in row
        assert row["channel_id"] in registered
        assert "mining_persist" in row or "stub_persist" in row


def _assert_aliexpress_shape(ali: dict) -> None:
    assert ali.get("status") == "stub"
    assert ali.get("pipeline") == "AM-2"
    assert isinstance(ali.get("items_queued"), int)
    assert isinstance(ali.get("message"), str)
    assert "mining_persist" in ali
    assert "stub_persist" in ali
    if ali.get("stub_persist_reason") == "dedup_window":
        assert isinstance(ali.get("stub_persist_hours"), (int, float))
        assert isinstance(ali.get("mining_persist_hint"), str)


def test_execute_sync_both_jobs_validates_marketplace_spy_and_aliexpress(client_admin_real_mining):
    res = client_admin_real_mining.post(
        "/tenant/admin/mining/execute-sync",
        params={"user_id": "admin-user"},
        json={},
    )
    assert res.status_code == 200
    body = res.json()
    assert body["ok"] is True
    assert body["jobs"] == ["marketplace_spy", "aliexpress"]
    assert body["message"]

    _assert_marketplace_spy_shape(body["marketplace_spy"])
    _assert_aliexpress_shape(body["aliexpress"])

    assert body["marketplace_spy"]["spy_mode"] == "stub"
    assert body["marketplace_spy"]["candidates_total"] == 4
    assert body["marketplace_spy"]["max_persists_per_tick"] == 200
    assert body["marketplace_spy"]["stub_persist_attempted"] == 4
    assert len(body["marketplace_spy"]["stub_persist_details"]) == 4


def test_execute_sync_spy_meli_channel_only(client_admin_real_mining):
    res = client_admin_real_mining.post(
        "/tenant/admin/mining/execute-sync",
        params={"user_id": "admin-user"},
        json={"jobs": ["marketplace_spy"], "spy_channel_ids": ["meli_br"]},
    )
    assert res.status_code == 200
    body = res.json()
    spy = body["marketplace_spy"]
    _assert_marketplace_spy_shape(spy, expect_channel_ids={"meli_br"})
    assert spy["candidates_total"] == 1
    assert spy["stub_persist_attempted"] == 1
    assert len(spy["stub_persist_details"]) == 1


def test_execute_sync_spy_channel_ids_without_spy_job_400(client_admin_real_mining):
    res = client_admin_real_mining.post(
        "/tenant/admin/mining/execute-sync",
        params={"user_id": "admin-user"},
        json={"jobs": ["aliexpress"], "spy_channel_ids": ["meli_br"]},
    )
    assert res.status_code == 400


def test_execute_sync_spy_unknown_channel_400(client_admin_real_mining):
    res = client_admin_real_mining.post(
        "/tenant/admin/mining/execute-sync",
        params={"user_id": "admin-user"},
        json={"jobs": ["marketplace_spy"], "spy_channel_ids": ["nope_br"]},
    )
    assert res.status_code == 400


def test_execute_sync_spy_only_aliexpress_null(client_admin_real_mining):
    res = client_admin_real_mining.post(
        "/tenant/admin/mining/execute-sync",
        params={"user_id": "admin-user"},
        json={"jobs": ["marketplace_spy"]},
    )
    assert res.status_code == 200
    body = res.json()
    assert body["jobs"] == ["marketplace_spy"]
    assert body["marketplace_spy"] is not None
    _assert_marketplace_spy_shape(body["marketplace_spy"])
    assert body["aliexpress"] is None


def test_execute_sync_aliexpress_only_marketplace_spy_null(client_admin_real_mining):
    res = client_admin_real_mining.post(
        "/tenant/admin/mining/execute-sync",
        params={"user_id": "admin-user"},
        json={"jobs": ["aliexpress"]},
    )
    assert res.status_code == 200
    body = res.json()
    assert body["jobs"] == ["aliexpress"]
    assert body["marketplace_spy"] is None
    _assert_aliexpress_shape(body["aliexpress"])


def test_mining_run_response_task_ids_look_valid(client_admin_real_mining, monkeypatch):
    monkeypatch.setattr(
        "src.Infrastructure.celery_tasks.mining_aliexpress_tick.delay",
        lambda *_a, **_kw: MagicMock(id="11111111-1111-4111-8111-111111111111"),
    )
    monkeypatch.setattr(
        "src.Infrastructure.celery_tasks.mining_marketplace_spy_tick.delay",
        lambda *_a, **_kw: MagicMock(id="22222222-2222-4222-8222-222222222222"),
    )
    res = client_admin_real_mining.post(
        "/tenant/admin/mining/run",
        params={"user_id": "admin-user"},
        json={"jobs": ["marketplace_spy"]},
    )
    assert res.status_code == 200
    body = res.json()
    assert body["ok"] is True
    assert len(body["tasks"]) == 1
    assert body["tasks"][0]["task_name"] == "nexus.mining_marketplace_spy_tick"
    tid = body["tasks"][0]["task_id"]
    assert isinstance(tid, str) and len(tid) >= 8
    assert re.match(r"^[0-9a-f-]{36}$", tid, re.I)


def test_seed_demo_200_shape_when_service_succeeds(monkeypatch):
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
        return {
            "ok": True,
            "product_ids": [1, 2],
            "opportunity_ids": [],
            "error": None,
        }

    monkeypatch.setattr(
        "src.Application.Services.mining_admin_seed.run_admin_seed_demo_mined",
        _seed,
    )
    from src.main import app

    res = TestClient(app).post(
        "/tenant/admin/mining/seed-demo",
        params={"user_id": "admin-user"},
        json={"count": 2},
    )
    assert res.status_code == 200
    body = res.json()
    assert body["ok"] is True
    assert body["product_ids"] == [1, 2]
    assert body["opportunity_ids"] == []
    assert "Inseridos" in body["message"]
    assert "vitrine" in body["message"].lower()
    assert "2" in body["message"]
