"""PATCH único /tenant/opportunities/{id}/status regista atividade (AL-4)."""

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
        id=9,
        user_id="tenant-a",
        status="open",
        product_id=None,
        name="Item demo",
        cost_usd=5.0,
        source="stub",
        external_url=None,
        mined_at=None,
        cognitive_selection=None,
    )

    fake_db = MagicMock()
    chain = MagicMock()
    fake_db.query.return_value = chain
    chain.filter.return_value = chain
    chain.first.return_value = opp

    monkeypatch.setattr(
        "src.Infrastructure.Persistence.database.SessionLocal",
        lambda: fake_db,
    )

    from src.main import app

    return TestClient(app), opp


def test_opportunity_single_patch_logs_activity(client, monkeypatch):
    recorded: list[tuple] = []

    def cap(*args, **kwargs):
        recorded.append((args, kwargs))
        return True

    monkeypatch.setattr("src.main.log_nexus_activity", cap)
    tc, opp = client
    res = tc.patch(
        "/tenant/opportunities/9/status",
        params={"user_id": "tenant-a"},
        json={"status": "dismissed"},
    )
    assert res.status_code == 200
    assert opp.status == "dismissed"
    assert len(recorded) == 1
    args, _kw = recorded[0]
    assert args[0] == "tenant-a"
    assert "Item demo" in args[1]
    assert "dismissed" in args[1]
    assert args[2] == "info"
    assert args[3].get("opportunity_id") == 9
