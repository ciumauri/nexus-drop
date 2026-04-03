from src.Application.Services.aliexpress_price_stub import run_aliexpress_price_pipeline_stub


def test_sh2_stub_payload():
    out = run_aliexpress_price_pipeline_stub()
    assert out["status"] == "stub"
    assert out["pipeline"] == "SH-2"
    assert out["price_usd"] is None
