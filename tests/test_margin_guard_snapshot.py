from unittest.mock import patch

from src.Application.Services.margin_guard_snapshot import (
    implied_margin_pct,
    load_margin_guard_db_snapshot,
)


def test_implied_margin_pct_formula():
    assert implied_margin_pct(10.0, 20.0) == 50.0
    assert implied_margin_pct(10.0, 10.0) == 0.0
    assert implied_margin_pct(10.0, None) is None
    assert implied_margin_pct(10.0, 0.0) is None


def test_snapshot_on_db_error_returns_zeros():
    with patch(
        "src.Application.Services.margin_guard_snapshot.SessionLocal",
        side_effect=RuntimeError("db down"),
    ):
        out = load_margin_guard_db_snapshot()
    assert out["campaigns_eligible"] == 0
    assert out["publications_success_count"] == 0
    assert "error" in out
