from src.Application.Services.aliexpress_mining_stub import run_aliexpress_mining_scan_stub


def test_stub_returns_stub_status():
    out = run_aliexpress_mining_scan_stub()
    assert out["status"] == "stub"
    assert out["pipeline"] == "AM-2"
    assert out["items_queued"] == 0
    assert out["stub_persist"] == "off"
