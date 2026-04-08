"""Smoke da rota GET /product/{id} (tenant + 404)."""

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

    fake_db = MagicMock()

    class FakeRepo:
        def __init__(self, _db):
            pass

        def get_by_id(self, product_id: int):
            if product_id == 7:
                return SimpleNamespace(
                    id=7,
                    created_at=None,
                    name="Item",
                    cost_usd=12.5,
                    listing_price_brl=55.0,
                    prices={"USD": 24.0, "BRL": 55.0},
                    aliexpress_url="https://ali.example/i",
                    status="active",
                    source="stub",
                    external_url=None,
                    mined_at=None,
                    cognitive_selection=None,
                    seller_shortlist_at=None,
                    is_trending=True,
                    user_id="tenant-a",
                )
            return None

    monkeypatch.setattr(
        "src.Infrastructure.Persistence.database.SessionLocal",
        lambda: fake_db,
    )
    monkeypatch.setattr(
        "src.Infrastructure.Persistence.repositories.ProductRepository",
        FakeRepo,
    )

    from src.main import app

    return TestClient(app)


def test_get_product_ok(client):
    res = client.get("/product/7", params={"user_id": "tenant-a"})
    assert res.status_code == 200
    body = res.json()
    assert body["product_id"] == 7
    assert body["name"] == "Item"
    assert body["cost_usd"] == 12.5
    assert body["listing_price_brl"] == 55.0


def test_get_product_404(client):
    res = client.get("/product/999", params={"user_id": "tenant-a"})
    assert res.status_code == 404


def test_get_product_wrong_tenant(client):
    res = client.get("/product/7", params={"user_id": "other"})
    assert res.status_code == 403
