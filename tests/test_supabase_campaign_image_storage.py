"""IMG-2 — upload Supabase Storage (mock HTTP)."""

from __future__ import annotations

import pytest

from src.Infrastructure.External import supabase_campaign_image_storage as mod


@pytest.fixture
def env_storage(monkeypatch):
    monkeypatch.setenv("NEXT_PUBLIC_SUPABASE_URL", "https://proj.supabase.co")
    monkeypatch.setenv("SUPABASE_SERVICE_ROLE_KEY", "srkey")
    monkeypatch.setenv("NEXUS_IMAGE_STORAGE_UPLOAD", "1")
    monkeypatch.setenv("NEXUS_IMAGE_STORAGE_BUCKET", "nexus-campaign-images")


def test_enrich_no_op_without_flag(monkeypatch, env_storage):
    monkeypatch.delenv("NEXUS_IMAGE_STORAGE_UPLOAD", raising=False)
    stamped = {"INVEJA": {"url": "https://oai.test/1.png", "model": "dall-e-3"}}
    out = mod.enrich_stamped_images_with_storage(
        user_id="u1",
        campaign_id=9,
        stamped=stamped.copy(),
    )
    assert out == stamped


def test_persist_rewrites_url(monkeypatch, env_storage):
    calls = {"get": 0, "post": 0}

    class FakeResp:
        def __init__(self, ok=True, content=b"\x89PNG\r\n", code=200, text=""):
            self.is_success = ok
            self.content = content
            self.status_code = code
            self.text = text

    class FakeClient:
        def __init__(self, *a, **k):
            pass

        def __enter__(self):
            return self

        def __exit__(self, *a):
            pass

        def get(self, url, **k):
            calls["get"] += 1
            assert "oai.test" in url
            return FakeResp()

        def post(self, url, content=None, headers=None, **k):
            calls["post"] += 1
            assert "/storage/v1/object/nexus-campaign-images/" in url
            assert content == b"\x89PNG\r\n"
            return FakeResp()

    monkeypatch.setattr(mod.httpx, "Client", lambda **k: FakeClient())

    meta = mod.persist_dalle_entry_to_storage(
        user_id="tenant-a",
        campaign_id=3,
        sin_key="INVEJA",
        dalle_url="https://oai.test/1.png",
        existing_meta={"model": "dall-e-3"},
    )
    assert calls["get"] == 1
    assert calls["post"] == 1
    assert meta["url"].startswith("https://proj.supabase.co/storage/v1/object/public/")
    assert "tenant-a/3/INVEJA.png" in meta["url"] or "%" in meta["url"]
    assert meta.get("storage_path") == "tenant-a/3/INVEJA.png"
    assert meta["dalle_temporary_url"] == "https://oai.test/1.png"
