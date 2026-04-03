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
    snap = {"campaigns_eligible": 3, "publications_success_count": 2}
    prev = {
        "threshold_pct": 15.0,
        "limit": 15,
        "rows": [],
        "thin_margin_count": 1,
        "evaluated_with_price": 2,
    }
    with patch(
        "src.Infrastructure.sh_margin_lock.try_acquire_sh_margin_tick_lock",
        return_value=(True, "tok"),
    ), patch(
        "src.Application.Services.margin_guard_snapshot.load_margin_guard_db_snapshot",
        return_value=snap,
    ), patch(
        "src.Application.Services.margin_guard_snapshot.load_margin_watchlist_preview",
        return_value=prev,
    ):
        out = run_margin_guard_tick()
    assert out["status"] == "stub"
    assert out["campaigns_checked"] == 3
    assert out["db_snapshot"] == snap
    assert out["margin_watchlist_preview"] == prev
    assert out["margin_policy"]["violations_found"] == 1
    assert out["margin_policy"]["pricing_rows_evaluated"] == 2
    assert out["margin_activity"]["activity_log"] == "off"
    assert out["price_sources"]["aliexpress"]["pipeline"] == "SH-2"
    assert out["margin_policy"]["pipeline"] == "SH-3"
    assert out["published_heal"]["enabled"] is False


def test_margin_guard_skipped_when_lock_held(monkeypatch: pytest.MonkeyPatch):
    monkeypatch.delenv("NEXUS_MARGIN_GUARD_DISABLED", raising=False)
    with patch(
        "src.Infrastructure.sh_margin_lock.try_acquire_sh_margin_tick_lock",
        return_value=(False, None),
    ):
        out = run_margin_guard_tick()
    assert out["status"] == "skipped"
    assert out["reason"] == "lock_held"
