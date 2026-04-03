from unittest.mock import patch

import pytest

from src.Application.Services.margin_guard_activity import maybe_log_thin_margin_events


def test_activity_off_without_env(monkeypatch: pytest.MonkeyPatch):
    monkeypatch.delenv("NEXUS_THIN_MARGIN_ACTIVITY_LOG", raising=False)
    out = maybe_log_thin_margin_events({"thin_margin_count": 5, "rows": []})
    assert out["activity_log"] == "off"


def test_activity_skipped_when_no_thin(monkeypatch: pytest.MonkeyPatch):
    monkeypatch.setenv("NEXUS_THIN_MARGIN_ACTIVITY_LOG", "1")
    out = maybe_log_thin_margin_events({"thin_margin_count": 0, "rows": []})
    assert out["activity_log"] == "skipped"


def test_activity_sends_per_user(monkeypatch: pytest.MonkeyPatch):
    monkeypatch.setenv("NEXUS_THIN_MARGIN_ACTIVITY_LOG", "1")
    preview = {
        "thin_margin_count": 2,
        "threshold_pct": 15.0,
        "rows": [
            {
                "campaign_id": 10,
                "product_id": 1,
                "campaign_user_id": "user-a",
                "below_threshold": True,
                "implied_margin_pct": 5.0,
            },
            {
                "campaign_id": 11,
                "product_id": 2,
                "campaign_user_id": "user-a",
                "below_threshold": True,
                "implied_margin_pct": 8.0,
            },
            {
                "campaign_id": 12,
                "product_id": 3,
                "campaign_user_id": "user-b",
                "below_threshold": True,
                "implied_margin_pct": 3.0,
            },
        ],
    }
    calls = []

    def fake_log(uid, msg, level, metadata=None):
        calls.append((uid, level, metadata))
        return True

    with patch(
        "src.Application.Services.margin_guard_activity.log_nexus_activity",
        side_effect=fake_log,
    ):
        out = maybe_log_thin_margin_events(preview)
    assert out["activity_log"] == "sent"
    assert out["users_notified"] == 2
    assert len(calls) == 2
    assert calls[0][0] in ("user-a", "user-b")


def test_activity_skips_rows_without_user(monkeypatch: pytest.MonkeyPatch):
    monkeypatch.setenv("NEXUS_THIN_MARGIN_ACTIVITY_LOG", "1")
    preview = {
        "thin_margin_count": 1,
        "threshold_pct": 15.0,
        "rows": [
            {
                "campaign_id": 1,
                "below_threshold": True,
                "campaign_user_id": None,
            },
        ],
    }
    with patch(
        "src.Application.Services.margin_guard_activity.log_nexus_activity",
    ) as m:
        out = maybe_log_thin_margin_events(preview)
    assert out["reason"] == "no_user_id_on_thin_rows"
    m.assert_not_called()
