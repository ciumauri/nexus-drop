from unittest.mock import MagicMock, patch

import pytest

from src.Infrastructure import sh_user_margin_snapshot as snap


def test_store_skips_when_not_stub():
    fake = MagicMock()
    with patch.object(snap, "_client", return_value=fake):
        out = snap.store_user_margin_snapshots_from_tick({"status": "skipped"})
    fake.setex.assert_not_called()
    assert out == []


def test_store_writes_per_user(monkeypatch: pytest.MonkeyPatch):
    monkeypatch.delenv("NEXUS_SH_USER_MARGIN_SNAPSHOT_DISABLED", raising=False)
    fake = MagicMock()
    margin = {
        "status": "stub",
        "margin_watchlist_preview": {
            "threshold_pct": 15.0,
            "rows": [
                {
                    "campaign_user_id": "u1",
                    "campaign_id": 1,
                    "product_id": 10,
                    "below_threshold": True,
                    "implied_margin_pct": 5.0,
                    "list_price_usd": 20.0,
                    "cost_usd": 18.0,
                },
                {
                    "campaign_user_id": "u1",
                    "campaign_id": 2,
                    "product_id": 11,
                    "below_threshold": False,
                    "implied_margin_pct": 40.0,
                    "list_price_usd": 30.0,
                    "cost_usd": 10.0,
                },
            ],
        },
        "margin_policy": {"violations_found": 1},
    }
    with patch.object(snap, "_client", return_value=fake):
        written = snap.store_user_margin_snapshots_from_tick(margin)
    assert fake.setex.call_count == 1
    assert len(written) == 1
    assert written[0]["user_id"] == "u1"
    assert written[0]["thin_margin_count"] == 1
    assert written[0]["preview_row_count"] == 2
    key = fake.setex.call_args[0][0]
    assert key.endswith("u1")


def test_get_parses_json():
    fake = MagicMock()
    fake.get.return_value = '{"updated_at":"t","thin_margin_count":2}'
    with patch.object(snap, "_client", return_value=fake):
        out = snap.get_user_margin_snapshot("u1")
    assert out["thin_margin_count"] == 2
