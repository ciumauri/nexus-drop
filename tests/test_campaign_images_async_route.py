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


def test_images_generate_async_reuses_task_when_mapped(client, monkeypatch):
    monkeypatch.setattr(
        "src.main.lookup_bulk_task_id",
        lambda **kwargs: "task-reuse-img",
    )
    called = []

    def delay_should_not_run(*_a, **_k):
        called.append(1)
        raise AssertionError("delay não deve ser chamado quando há task existente")

    monkeypatch.setattr("src.main.campaign_images_task.delay", delay_should_not_run)
    r = client.post(
        "/campaign/by-id/42/images/generate/async",
        json={},
        params={"user_id": "u1"},
    )
    assert r.status_code == 202
    assert called == []
    body = r.json()
    assert body["task_id"] == "task-reuse-img"
    assert body.get("reused") is True
