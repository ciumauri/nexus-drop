from src.Application.Services.aliexpress_price_stub import run_aliexpress_price_pipeline_stub


def test_sh2_stub_payload():
    out = run_aliexpress_price_pipeline_stub()
    assert out["status"] == "stub"
    assert out["pipeline"] == "SH-2"
    assert out["price_usd"] is None
    assert "quote_cache_redis" in out
    assert out["quote_cache_hit"] is False


def test_sh2_stub_uses_cache_when_present():
    from unittest.mock import patch

    with patch(
        "src.Application.Services.aliexpress_price_stub.quote_cache_get_for_product_url",
        return_value={"price_usd": 7.5, "currency": "USD"},
    ):
        out = run_aliexpress_price_pipeline_stub()
    assert out["quote_cache_hit"] is True
    assert out["price_usd"] == 7.5
    assert out["currency"] == "USD"
