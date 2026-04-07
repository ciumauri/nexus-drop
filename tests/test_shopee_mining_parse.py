"""Parsers Shopee (URLs e JSON escapado) — sem rede."""

from __future__ import annotations

from src.Application.Services.marketplace_spy.mining_page_parse import (
    candidates_from_shopee_hrefs,
    candidates_from_shopee_search_items_json,
    parse_shopee_search_html,
)


def test_candidates_from_shopee_hrefs_i_suffix():
    hrefs = [
        "https://shopee.com.br/produto-x-i.111.222",
        "https://shopee.com.br/outro-slug-i.333.444?foo=1",
    ]
    c = candidates_from_shopee_hrefs(hrefs, limit=10)
    assert len(c) == 2
    urls = {x.listing_url for x in c}
    assert "https://shopee.com.br/produto-x-i.111.222" in urls
    assert "https://shopee.com.br/outro-slug-i.333.444" in urls


def test_candidates_from_shopee_hrefs_ignores_non_shopee_and_fake_product_path():
    hrefs = [
        "https://shopee.com.br/product/1/2",
        "https://example.com/x-i.9.9",
    ]
    assert candidates_from_shopee_hrefs(hrefs, limit=10) == []


def test_parse_shopee_unicode_escaped_json():
    blob = r'foo "https:\/\/shopee.com.br\/nome-i.555666.777888888" bar'
    c = parse_shopee_search_html(blob, limit=5)
    assert len(c) == 1
    assert "555666" in c[0].listing_url
    assert "777888888" in c[0].listing_url


def test_candidates_from_shopee_search_items_json_v4():
    data = {
        "items": [
            {
                "item_basic": {
                    "itemid": 999,
                    "shopid": 888,
                    "name": "Produto X",
                    "price": 19900000,
                    "sold": 10,
                }
            }
        ]
    }
    c = candidates_from_shopee_search_items_json(data, 5)
    assert len(c) == 1
    assert c[0].listing_title.startswith("Produto X")
    assert c[0].listing_url == "https://shopee.com.br/produto-x-i.888.999"
    assert c[0].price_listing == 199.0


def test_parse_shopee_embedded_itemid_shopid():
    html = '{"itemid":42, "x": 1, "shopid":99}'
    c = parse_shopee_search_html(html, limit=5)
    assert len(c) == 1
    assert c[0].raw_metadata["itemid"] == 42
    assert c[0].raw_metadata["shopid"] == 99
