import src.Application.Services.marketplace_spy  # noqa: F401 — regista stubs por defeito

from src.Application.Services.shopee_mining_stub import run_shopee_mining_scan_stub


def test_multi_spy_tick_returns_aggregated_channels():
    out = run_shopee_mining_scan_stub()
    assert out["status"] == "ok"
    assert out["strategy"] == "multi_marketplace_spy"
    assert out.get("spy_scope") == "all"
    assert isinstance(out.get("spy_channels_run"), list)
    assert len(out["spy_channels_run"]) == 4
    assert "channels" in out
    for pid in ("meli_br", "shopee_br", "amazon_com_br", "magalu_br"):
        assert pid in out["channels"]
        assert "count" in out["channels"][pid]
        assert out["channels"][pid]["count"] >= 1
    assert out["candidates_total"] >= 4


def test_stub_persist_structure_when_enabled(monkeypatch):
    monkeypatch.setenv("NEXUS_MARKETPLACE_SPY_MAX_STUB_PERSISTS_PER_TICK", "0")
    out = run_shopee_mining_scan_stub()
    assert out["stub_persist_attempted"] == 0
