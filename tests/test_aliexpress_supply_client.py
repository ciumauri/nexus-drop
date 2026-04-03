from unittest.mock import patch

from src.Infrastructure.External.aliexpress_supply_client import (
    get_listing_price_usd_from_quote_cache,
)


def test_cache_hit_price():
    with patch(
        "src.Infrastructure.External.aliexpress_supply_client.quote_cache_get_for_product_url",
        return_value={"price_usd": 9.99, "currency": "USD"},
    ):
        v = get_listing_price_usd_from_quote_cache("https://example.com/p")
    assert v == 9.99


def test_cache_miss():
    with patch(
        "src.Infrastructure.External.aliexpress_supply_client.quote_cache_get_for_product_url",
        return_value=None,
    ):
        assert get_listing_price_usd_from_quote_cache("https://x.com") is None
