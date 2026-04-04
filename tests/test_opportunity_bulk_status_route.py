"""PATCH /tenant/opportunities/bulk-status (tenant + validação)."""

from __future__ import annotations

from types import SimpleNamespace
from unittest.mock import MagicMock

import pytest
from fastapi.testclient import TestClient


@pytest.fixture
def client(monkeypatch):
    monkeypatch.setattr(
        "src.Infrastructure.Auth.user_id.is_supabase_jwt_enforced",
        lambda: False,
    )

    opp = SimpleNamespace(
        id=3,
        user_id="tenant-a",
        status="open",
        product_id=None,
        name="x",
        cost_usd=1.0,
        source="stub",
        external_url=None,
        mined_at=None,
        cognitive_selection=None,
    )

    fake_db = MagicMock()
    chain = MagicMock()
    fake_db.query.return_value = chain
    chain.filter.return_value = chain
    chain.all.return_value = [opp]

    monkeypatch.setattr(
        "src.Infrastructure.Persistence.database.SessionLocal",
        lambda: fake_db,
    )

    from src.main import app

    return TestClient(app), fake_db, opp


def test_opportunity_bulk_status_ok(client):
    tc, fake_db, opp = client
    res = tc.patch(
        "/tenant/opportunities/bulk-status",
        params={"user_id": "tenant-a"},
        json={"opportunity_ids": [3, 3], "status": "accepted"},
    )
    assert res.status_code == 200
    assert res.json() == {"updated": 1, "opportunity_ids": [3]}
    assert opp.status == "accepted"
    fake_db.commit.assert_called_once()


def test_opportunity_bulk_status_rejects_too_many_ids(client):
    tc, _, _ = client
    ids = list(range(1, 52))
    res = tc.patch(
        "/tenant/opportunities/bulk-status",
        params={"user_id": "tenant-a"},
        json={"opportunity_ids": ids, "status": "accepted"},
    )
    assert res.status_code == 422


def test_opportunity_bulk_status_invalid_status(client):
    tc, _, _ = client
    res = tc.patch(
        "/tenant/opportunities/bulk-status",
        params={"user_id": "tenant-a"},
        json={"opportunity_ids": [1], "status": "invalido"},
    )
    assert res.status_code == 400


def test_opportunity_bulk_status_logs_activity(client, monkeypatch):
    recorded: list[tuple] = []

    def cap(*args, **kwargs):
        recorded.append((args, kwargs))
        return True

    monkeypatch.setattr("src.main.log_nexus_activity", cap)
    tc, _, _ = client
    res = tc.patch(
        "/tenant/opportunities/bulk-status",
        params={"user_id": "tenant-a"},
        json={"opportunity_ids": [3], "status": "accepted"},
    )
    assert res.status_code == 200
    assert len(recorded) == 1
    args, _kw = recorded[0]
    assert args[0] == "tenant-a"
    assert args[1] == "1 oportunidade(s) → accepted"
    assert args[2] == "success"
    assert args[3].get("source") == "tenant/opportunities/bulk-status"
