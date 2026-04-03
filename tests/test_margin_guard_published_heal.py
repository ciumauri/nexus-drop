from types import SimpleNamespace
from unittest.mock import MagicMock, patch

import pytest

from src.Application.Services import margin_guard_published_heal as heal


def test_published_heal_disabled(monkeypatch: pytest.MonkeyPatch):
    monkeypatch.delenv("NEXUS_MARGIN_GUARD_PUBLISHED_HEAL", raising=False)
    out = heal.run_published_margin_heal()
    assert out == {"enabled": False}


def test_plan_row_cost_sync_when_margin_ok():
    # custo sobe ligeiramente mas margem ainda acima do limiar 15%
    plan = heal._plan_row(
        old_cost=10.0,
        new_cost=11.0,
        list_usd=20.0,
        threshold=15.0,
    )
    assert plan is not None
    assert plan["need_repricing"] is False
    assert plan["kind"] == "cost_sync"


def test_plan_row_repricing_when_margin_below():
    # list 20, custo fornecedor 18 → margem implícita 10% < limiar 15%
    plan = heal._plan_row(
        old_cost=10.0,
        new_cost=18.0,
        list_usd=20.0,
        threshold=15.0,
    )
    assert plan is not None
    assert plan["need_repricing"] is True
    assert plan["kind"] == "repricing"
    assert plan["implied_margin_pct"] < 15.0


def test_plan_row_none_when_no_cost_change():
    assert heal._plan_row(
        old_cost=10.0,
        new_cost=10.0,
        list_usd=50.0,
        threshold=15.0,
    ) is None


def test_campaign_margin_threshold_from_strategy(monkeypatch: pytest.MonkeyPatch):
    monkeypatch.delenv("NEXUS_MARGIN_ALERT_PCT", raising=False)
    c = SimpleNamespace(strategy_config={"margin_alert_pct": 22.0})
    assert heal.campaign_margin_threshold_pct(c) == 22.0


def test_run_heal_scans_empty(monkeypatch: pytest.MonkeyPatch):
    monkeypatch.setenv("NEXUS_MARGIN_GUARD_PUBLISHED_HEAL", "1")
    monkeypatch.delenv("NEXUS_MARGIN_GUARD_AUTO_REPRICE", raising=False)
    fake_sess = MagicMock()
    q = fake_sess.query.return_value
    q.join.return_value.filter.return_value.order_by.return_value.limit.return_value.all.return_value = (
        []
    )
    with patch.object(heal, "SessionLocal", return_value=fake_sess):
        out = heal.run_published_margin_heal()
    assert out["enabled"] is True
    assert out["scanned"] == 0
    fake_sess.close.assert_called_once()
