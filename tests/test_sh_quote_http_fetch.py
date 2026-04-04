from src.Infrastructure.sh_quote_http_fetch import (
    extract_price_usd_from_html,
    url_allowed_for_fetch,
)


def _pad(s: str) -> str:
    return "x" * 220 + s


def test_extract_sku_price_val():
    html = _pad('foo "skuPriceVal":"19.99" bar')
    assert extract_price_usd_from_html(html) == 19.99


def test_extract_original_price_value():
    html = _pad('"originalPrice":{"value":8.5,"currency":"USD"}')
    assert extract_price_usd_from_html(html) == 8.5


def test_url_allowed_aliexpress():
    assert url_allowed_for_fetch("https://www.aliexpress.com/item/123.html") is True


def test_url_blocked_random():
    assert url_allowed_for_fetch("https://evil.com/x") is False
