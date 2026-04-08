"""Preços em bulk/publish: JSON com null não deve quebrar float()."""

from __future__ import annotations

from src.Application.Services.bulk_campaign_service import _campaign_dict_to_publish_data


def test_campaign_dict_strips_null_prices_and_keeps_brl():
    cd = {
        "product": {
            "name": "Minerado",
            "cost_usd": None,
            "listing_price_brl": 199.9,
            "prices": {"BRL": 199.9, "USD": None},
            "aliexpress_url": None,
        },
        "copies": {},
        "strategy": {},
    }
    data = _campaign_dict_to_publish_data(cd, ["MELI"])
    assert data.prices["BRL"] == 199.9
    assert "USD" not in data.prices


def test_campaign_dict_null_only_prices_falls_back_to_listing_brl():
    cd = {
        "product": {
            "name": "X",
            "cost_usd": None,
            "listing_price_brl": 50.0,
            "prices": {"USD": None},
            "aliexpress_url": None,
        },
        "copies": {},
        "strategy": {},
    }
    data = _campaign_dict_to_publish_data(cd, ["MELI"])
    assert data.prices.get("BRL") == 50.0
