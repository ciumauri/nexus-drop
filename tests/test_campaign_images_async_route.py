"""POST /campaign/by-id/{id}/images/generate/async — aceita tarefa Celery."""

from __future__ import annotations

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
    fake_ar = MagicMock()
    fake_ar.id = "task-img-1"
    monkeypatch.setattr(
        "src.main.campaign_images_task.delay",
        lambda *a, **k: fake_ar,
    )
    monkeypatch.setattr(
        "src.main.task_owner_set",
        lambda tid, uid: True,
    )
    from src.main import app

    return TestClient(app)


def test_images_generate_async_accepted(client):
    r = client.post(
        "/campaign/by-id/99/images/generate/async",
        json={},
        params={"user_id": "u1"},
    )
    assert r.status_code == 202
    body = r.json()
    assert body["task_id"] == "task-img-1"
    assert "/tasks/" in body["poll_path"]
    assert body.get("stream_path", "").endswith("/events")
