import pytest

from src.Application.Services.margin_policy_stub import run_margin_policy_check_stub


def test_sh3_stub_default_threshold(monkeypatch: pytest.MonkeyPatch):
    monkeypatch.delenv("NEXUS_MARGIN_ALERT_PCT", raising=False)
    out = run_margin_policy_check_stub()
    assert out["pipeline"] == "SH-3"
    assert out["status"] == "stub"
    assert out["threshold_pct"] == 15.0
    assert out["violations_found"] == 0


def test_sh3_threshold_from_env(monkeypatch: pytest.MonkeyPatch):
    monkeypatch.setenv("NEXUS_MARGIN_ALERT_PCT", "22.5")
    out = run_margin_policy_check_stub()
    assert out["threshold_pct"] == 22.5


def test_sh3_threshold_clamped(monkeypatch: pytest.MonkeyPatch):
    monkeypatch.setenv("NEXUS_MARGIN_ALERT_PCT", "150")
    out = run_margin_policy_check_stub()
    assert out["threshold_pct"] == 99.0


def test_sh3_violations_from_preview_counts():
    out = run_margin_policy_check_stub(
        thin_margin_candidates=2,
        pricing_rows_evaluated=4,
    )
    assert out["violations_found"] == 2
    assert out["pricing_rows_evaluated"] == 4
    assert "4 linha(s)" in out["message"]
