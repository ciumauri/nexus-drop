"""Parsers de mineração HTTP (sem rede — fixtures)."""

from __future__ import annotations

from src.Application.Services.marketplace_spy.mining_page_parse import (
    candidates_from_meli_search_json,
    parse_magalu_next_products,
    parse_meli_lista_html,
)


def test_meli_search_json_basic():
    data = {
        "results": [
            {
                "id": "MLB123",
                "title": "Produto X",
                "permalink": "https://www.mercadolivre.com.br/x/p/MLB1",
                "price": 99.9,
                "sold_quantity": 10,
            }
        ]
    }
    c = candidates_from_meli_search_json(data, 5)
    assert len(c) == 1
    assert c[0].channel_id == "meli_br"
    assert c[0].listing_title == "Produto X"
    assert c[0].price_listing == 99.9
    assert c[0].raw_metadata.get("meli_id") == "MLB123"


def test_meli_lista_html_extracts_polycard_hrefs():
    html = """
    <a href="https://www.mercadolivre.com.br/foo-bar/p/MLB47436035#x&amp;wid=MLB4113927021&amp;sid=search">x</a>
    <a href="https://www.mercadolivre.com.br/foo-bar/p/MLB47436035#dup">dup</a>
    <a href="https://www.mercadolivre.com.br/other-item/p/MLB99999999">y</a>
    """
    c = parse_meli_lista_html(html, limit=10)
    assert len(c) == 2
    assert "MLB4113927021" in (c[0].raw_metadata.get("meli_id") or "")
    assert c[0].listing_url.startswith("https://www.mercadolivre.com.br/foo-bar/p/MLB47436035")


def test_magalu_next_products_path():
    nx = {
        "props": {
            "pageProps": {
                "data": {
                    "search": {
                        "products": [
                            {
                                "path": "/fone-x/p/abc/ea",
                                "description": "Fone X",
                                "id": "p1",
                                "price": {"bestPrice": "19.90"},
                            }
                        ]
                    }
                }
            }
        }
    }
    c = parse_magalu_next_products(nx, limit=5)
    assert len(c) == 1
    assert c[0].channel_id == "magalu_br"
    assert c[0].listing_title == "Fone X"
    assert c[0].listing_url == "https://www.magazineluiza.com.br/fone-x/p/abc/ea"
    assert c[0].price_listing == 19.9
