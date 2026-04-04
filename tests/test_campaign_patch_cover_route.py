"""PATCH /campaign/by-id/{id} — cover_image_sin (IMG-3)."""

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

    fake_campaign = SimpleNamespace(
        id=7,
        user_id="tenant-a",
        product_id=1,
        copies={},
        image_prompts={},
        strategy_config={"cover_image_sin": "GULA"},
        generated_images=None,
        created_at=None,
        updated_at=None,
    )
    fake_product = SimpleNamespace(
        name="X",
        cost_usd=1.0,
        prices={},
        aliexpress_url=None,
    )

    class FakeCR:
        def __init__(self, _db):
            pass

        def merge_strategy_config(self, **kwargs):
            assert kwargs["patch"] == {"cover_image_sin": "INVEJA"}
            fake_campaign.strategy_config = {"cover_image_sin": "INVEJA"}
            return (fake_campaign, fake_product)

    monkeypatch.setattr(
        "src.Infrastructure.Persistence.repositories.CampaignRepository",
        FakeCR,
    )
    monkeypatch.setattr(
        "src.Infrastructure.Persistence.database.SessionLocal",
        lambda: MagicMock(),
    )
    from src.main import app

    return TestClient(app)


def test_patch_cover_ok(client):
    r = client.patch(
        "/campaign/by-id/7",
        json={"cover_image_sin": "INVEJA"},
        params={"user_id": "tenant-a"},
    )
    assert r.status_code == 200
    body = r.json()
    assert body["strategy"]["cover_image_sin"] == "INVEJA"


def test_patch_invalid_sin(client):
    r = client.patch(
        "/campaign/by-id/7",
        json={"cover_image_sin": "WRONG"},
        params={"user_id": "tenant-a"},
    )
    assert r.status_code == 400
