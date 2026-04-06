import pytest

from src.Application.Services.aliexpress_mining_stub import run_aliexpress_mining_scan_stub


def test_stub_returns_stub_status(monkeypatch: pytest.MonkeyPatch):
    monkeypatch.setattr(
        "src.Application.Services.aliexpress_mining_stub.try_persist_stub_mined_product",
        lambda **kw: {"mining_persist": "off", "stub_persist": "off"},
    )
    out = run_aliexpress_mining_scan_stub()
    assert out["status"] == "stub"
    assert out["pipeline"] == "AM-2"
    assert out["items_queued"] == 0
    assert out["stub_persist"] == "off"
