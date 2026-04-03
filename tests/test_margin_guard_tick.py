from unittest.mock import patch

import pytest

from src.Application.Services.margin_guard_tick import run_margin_guard_tick


def test_margin_guard_disabled(monkeypatch: pytest.MonkeyPatch):
    monkeypatch.setenv("NEXUS_MARGIN_GUARD_DISABLED", "1")
    out = run_margin_guard_tick()
    assert out["status"] == "disabled"
    assert out["pipeline"] == "SH-1"


def test_margin_guard_stub_when_lock_acquired(monkeypatch: pytest.MonkeyPatch):
    monkeypatch.delenv("NEXUS_MARGIN_GUARD_DISABLED", raising=False)
    with patch(
        "src.Infrastructure.sh_margin_lock.try_acquire_sh_margin_tick_lock",
        return_value=(True, "tok"),
    ):
        out = run_margin_guard_tick()
    assert out["status"] == "stub"
    assert out["campaigns_checked"] == 0
    assert out["price_sources"]["aliexpress"]["pipeline"] == "SH-2"
    assert out["margin_policy"]["pipeline"] == "SH-3"


def test_margin_guard_skipped_when_lock_held(monkeypatch: pytest.MonkeyPatch):
    monkeypatch.delenv("NEXUS_MARGIN_GUARD_DISABLED", raising=False)
    with patch(
        "src.Infrastructure.sh_margin_lock.try_acquire_sh_margin_tick_lock",
        return_value=(False, None),
    ):
        out = run_margin_guard_tick()
    assert out["status"] == "skipped"
    assert out["reason"] == "lock_held"
