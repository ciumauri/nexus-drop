from src.Application.Services.listing_price_snapshot import normalize_listing_prices_for_db


def test_normalize_empty():
    assert normalize_listing_prices_for_db(None) is None
    assert normalize_listing_prices_for_db({}) is None


def test_normalize_uppercase_keys():
    out = normalize_listing_prices_for_db({"usd": 10.5, "BRL": 55.0, "bad": "x"})
    assert out == {"USD": 10.5, "BRL": 55.0}
