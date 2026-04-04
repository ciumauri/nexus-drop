"""POST /campaign/by-id/{id}/images/generate — mock OpenAI + repositório."""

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
    monkeypatch.setattr(
        "src.main.is_openai_image_configured",
        lambda: True,
    )

    fake_campaign = SimpleNamespace(
        id=42,
        user_id="tenant-a",
        product_id=1,
        image_prompts={"INVEJA": "A luxury watch prompt", "GULA": "Another"},
        generated_images=None,
        copies={},
        strategy_config={},
        created_at=None,
        updated_at=None,
    )
    fake_product = SimpleNamespace(
        name="X",
        cost_usd=1.0,
        prices={},
        aliexpress_url=None,
    )

    class FakeCampaignRepo:
        def __init__(self, _db):
            pass

        def get_by_id_with_product(self, **kwargs):
            if kwargs.get("campaign_id") != 42:
                return None
            if kwargs.get("user_id") != "tenant-a":
                return None
            return (fake_campaign, fake_product)

        def merge_generated_images(self, **kwargs):
            new = kwargs["new_images"]
            fake_campaign.generated_images = {
                **(fake_campaign.generated_images or {}),
                **new,
            }
            return fake_campaign

    monkeypatch.setattr(
        "src.Application.Services.campaign_images_job.CampaignRepository",
        FakeCampaignRepo,
    )
    monkeypatch.setattr(
        "src.Application.Services.campaign_images_job.SessionLocal",
        lambda: MagicMock(),
    )

    def fake_gen(prompts, only_keys=None, **kw):
        keys = list(only_keys) if only_keys else list(prompts.keys())
        out = {
            k: {
                "url": f"https://cdn.example/img-{k}.png",
                "model": "dall-e-3",
                "size": "1024x1024",
                "quality": "standard",
            }
            for k in keys
            if k in prompts
        }
        return out, {}

    monkeypatch.setattr(
        "src.Application.Services.campaign_images_job.generate_images_for_prompts",
        fake_gen,
    )

    from src.main import app

    return TestClient(app)


def test_generate_images_ok(client):
    r = client.post(
        "/campaign/by-id/42/images/generate",
        json={"sins": ["INVEJA"]},
        params={"user_id": "tenant-a"},
    )
    assert r.status_code == 200
    body = r.json()
    assert body["campaign_id"] == 42
    assert "INVEJA" in body["generated"]
    assert body["generated"]["INVEJA"]["url"].endswith("INVEJA.png")
    assert "generated_at" in body["generated"]["INVEJA"]


def test_generate_images_no_prompts(client, monkeypatch):
    from src.main import app

    fake_campaign = SimpleNamespace(
        id=43,
        user_id="tenant-a",
        product_id=1,
        image_prompts={},
        generated_images=None,
        copies={},
        strategy_config={},
        created_at=None,
        updated_at=None,
    )
    fake_product = SimpleNamespace(
        name="X",
        cost_usd=1.0,
        prices={},
        aliexpress_url=None,
    )

    class FakeRepo:
        def __init__(self, _db):
            pass

        def get_by_id_with_product(self, **kwargs):
            return (fake_campaign, fake_product)

    monkeypatch.setattr(
        "src.Application.Services.campaign_images_job.CampaignRepository",
        FakeRepo,
    )
    monkeypatch.setattr(
        "src.Application.Services.campaign_images_job.SessionLocal",
        lambda: MagicMock(),
    )
    monkeypatch.setattr(
        "src.Application.Services.campaign_images_job.is_openai_image_configured",
        lambda: True,
    )
    tc = TestClient(app)
    r = tc.post(
        "/campaign/by-id/43/images/generate",
        json={},
        params={"user_id": "tenant-a"},
    )
    assert r.status_code == 400
