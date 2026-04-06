"""Resumo AM-3 em activity_logs quando há UUID alvo configurado."""

from __future__ import annotations

from unittest.mock import patch

import pytest

from src.Infrastructure.Config.runtime_settings import invalidate_runtime_settings_cache


@pytest.fixture(autouse=True)
def _clear_runtime_cache():
    invalidate_runtime_settings_cache()
    yield
    invalidate_runtime_settings_cache()


def test_spy_tick_logs_when_activity_user_env_set(monkeypatch: pytest.MonkeyPatch):
    monkeypatch.setenv("NEXUS_MARKETPLACE_SPY_MODE", "stub")
    monkeypatch.setenv(
        "NEXUS_MINING_ACTIVITY_LOG_USER_ID",
        "aaaaaaaa-bbbb-4ccc-dddd-eeeeeeeeeeee",
    )
    invalidate_runtime_settings_cache()
    captured: list[dict] = []

    def _fake_log(user_id: str, message: str, level: str = "info", metadata=None):
        captured.append(
            {"user_id": user_id, "message": message, "level": level, "metadata": metadata or {}}
        )
        return True

    with patch(
        "src.Application.Services.marketplace_spy.service.log_nexus_activity",
        side_effect=_fake_log,
    ):
        from src.Application.Services.marketplace_spy.service import run_marketplace_spy_tick

        run_marketplace_spy_tick()

    assert len(captured) == 1
    assert captured[0]["user_id"] == "aaaaaaaa-bbbb-4ccc-dddd-eeeeeeeeeeee"
    assert "Radar AM-3" in captured[0]["message"]
    assert captured[0]["metadata"].get("source") == "marketplace_spy"
    assert captured[0]["metadata"].get("mode") == "stub"
    assert "channel_counts" in captured[0]["metadata"]


def test_spy_tick_prefers_requester_over_env(monkeypatch: pytest.MonkeyPatch):
    monkeypatch.setenv("NEXUS_MARKETPLACE_SPY_MODE", "stub")
    monkeypatch.setenv(
        "NEXUS_MINING_ACTIVITY_LOG_USER_ID",
        "aaaaaaaa-bbbb-4ccc-dddd-eeeeeeeeeeee",
    )
    invalidate_runtime_settings_cache()
    captured: list[str] = []

    with patch(
        "src.Application.Services.marketplace_spy.service.log_nexus_activity",
        side_effect=lambda uid, *a, **k: captured.append(uid) or True,
    ):
        from src.Application.Services.marketplace_spy.service import run_marketplace_spy_tick

        run_marketplace_spy_tick(requester_user_id="bbbbbbbb-bbbb-4bbb-bbbb-bbbbbbbbbbbb")

    assert captured == ["bbbbbbbb-bbbb-4bbb-bbbb-bbbbbbbbbbbb"]


def test_spy_tick_skips_log_without_valid_user(monkeypatch: pytest.MonkeyPatch):
    monkeypatch.setenv("NEXUS_MARKETPLACE_SPY_MODE", "stub")
    monkeypatch.delenv("NEXUS_MINING_ACTIVITY_LOG_USER_ID", raising=False)
    invalidate_runtime_settings_cache()

    with patch(
        "src.Application.Services.marketplace_spy.service.log_nexus_activity",
        side_effect=AssertionError("nao deve chamar"),
    ):
        from src.Application.Services.marketplace_spy.service import run_marketplace_spy_tick

        run_marketplace_spy_tick()
