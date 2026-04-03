from src.Application.Services.shopee_mining_stub import run_shopee_mining_scan_stub


def test_stub_returns_stub_status():
    out = run_shopee_mining_scan_stub()
    assert out["status"] == "stub"
    assert out["pipeline"] == "AM-3"
    assert out["items_queued"] == 0
    assert out["target_region"] == "BR"
    assert out["stub_persist"] == "off"


def test_stub_region_from_env(monkeypatch):
    monkeypatch.setenv("NEXUS_MINING_SHOPEE_REGION", "sg")
    out = run_shopee_mining_scan_stub()
    assert out["target_region"] == "SG"
