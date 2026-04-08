"""Parsers de mineração HTTP (sem rede — fixtures)."""

from __future__ import annotations

from src.Application.Services.marketplace_spy.mining_page_parse import (
    candidates_from_meli_search_json,
    candidates_from_shopee_dom_rows,
    candidates_from_shopee_search_items_json,
    parse_amazon_search_asin_html,
    parse_magalu_next_any_products,
    parse_magalu_next_products,
    parse_magalu_product_links_html,
    parse_meli_lista_html,
)


def test_amazon_serp_title_from_aria_label():
    html = """
    <div data-asin="B09XJL4B9H" data-component-type="s-search-result">
      <a aria-label="Electrolux Kit 12 Potes Herméticos" class="a-link-normal"
         href="/dp/B09XJL4B9H/ref=sr_1_1">
        <span class="a-size-medium">Electrolux Kit 12 Potes Herméticos</span>
      </a>
    </div>
    """
    c = parse_amazon_search_asin_html(html, limit=5)
    assert len(c) == 1
    assert c[0].raw_metadata.get("asin") == "B09XJL4B9H"
    assert "Electrolux" in c[0].listing_title
    assert "Amazon.com.br" not in c[0].listing_title
    assert c[0].listing_url.endswith("/dp/B09XJL4B9H")


def test_amazon_serp_title_fallback_span_without_aria():
    html = """
    <div data-asin="B0CL8H7GJL">
      <h2 class="a-size-base-plus"><a href="/dp/B0CL8H7GJL">
        <span class="a-size-medium a-color-base a-text-normal">Fone Bluetooth XYZ modelo Pro</span>
      </a></h2>
    </div>
    """
    c = parse_amazon_search_asin_html(html, limit=5)
    assert len(c) == 1
    assert "Fone Bluetooth" in c[0].listing_title


def test_amazon_accepts_lowercase_data_asin():
    html = '<div data-asin="b09xjl4b9h"><a href="/dp/b09xjl4b9h">x</a></div>'
    c = parse_amazon_search_asin_html(html, limit=5)
    assert len(c) == 1
    assert c[0].raw_metadata.get("asin") == "B09XJL4B9H"


def test_amazon_finds_asin_from_dp_url_without_data_asin():
    html = '<html><a href="https://www.amazon.com.br/dp/B0CL8H7GJL?ref=sr_1_1">Ver</a></html>'
    c = parse_amazon_search_asin_html(html, limit=5)
    assert len(c) == 1
    assert c[0].raw_metadata.get("asin") == "B0CL8H7GJL"
    assert c[0].listing_url == "https://www.amazon.com.br/dp/B0CL8H7GJL"


def test_amazon_serp_extracts_brl_price_a_offscreen():
    html = """
    <div data-asin="B0TEST1234" data-component-type="s-search-result">
      <span class="a-offscreen">R$&nbsp;1.234,56</span>
      <a aria-label="Item com preço" href="/dp/B0TEST1234">x</a>
    </div>
    """
    c = parse_amazon_search_asin_html(html, limit=5)
    assert len(c) == 1
    assert c[0].raw_metadata.get("asin") == "B0TEST1234"
    assert c[0].price_listing == 1234.56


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


def test_collect_meli_uses_http_get_html_not_playwright(monkeypatch):
    """ML: scrape só com GET do HTML da listagem (sem Chromium para este canal)."""
    sample = """<html><script type="application/ld+json">{"@context":"https://schema.org","@graph":[
      {"@type":"Product","name":"Fone X","offers":{"url":"https://www.mercadolivre.com.br/fone/p/MLB999888"}}
    ]}</script></html>"""
    monkeypatch.setattr(
        "src.Application.Services.marketplace_spy.playwright_spies._meli_scrape_list_page_html",
        lambda _url, _t: sample,
    )
    monkeypatch.setattr(
        "src.Application.Services.marketplace_spy.playwright_spies._meli_list_urls_to_try",
        lambda: ["https://lista.mercadolivre.com.br/categoria-teste"],
    )
    from src.Application.Services.marketplace_spy.playwright_spies import _collect_meli

    got = _collect_meli(object(), 5, 10_000)
    assert len(got) == 1
    assert "MLB999888" in (got[0].listing_url or "")


def test_meli_lista_html_ld_json_graph():
    """Sem hrefs: só Schema.org @graph (como no frontend search-nordic)."""
    html = """
    <script type="application/ld+json">
    {"@context":"https://schema.org","@graph":[
      {"@type":"Product","name":"Fone X","offers":{
        "url":"https://www.mercadolivre.com.br/fone-x/p/MLB111",
        "price": 99.9,
        "priceCurrency": "BRL"
      }}
    ]}
    </script>
    """
    c = parse_meli_lista_html(html, limit=10)
    assert len(c) == 1
    assert c[0].listing_url == "https://www.mercadolivre.com.br/fone-x/p/MLB111"
    assert "fone" in c[0].listing_title.lower()
    assert c[0].price_listing == 99.9


def test_meli_lista_dom_fallback_when_ld_missing_price():
    """Grid com poly-card e andes-money-amount, sem offers.price no JSON-LD."""
    html = """
    <script type="application/ld+json">
    {"@context":"https://schema.org","@graph":[
      {"@type":"Product","name":"Fone X","offers":{
        "url":"https://www.mercadolivre.com.br/fone-x/p/MLB111",
        "priceCurrency":"BRL"
      }}
    ]}
    </script>
    <div class="andes-card poly-card poly-card--CORE">
    <a href="https://www.mercadolivre.com.br/fone-x/p/MLB111#polycard_client=search">Fone</a>
    <div class="poly-component__price">
    <span role="img" aria-label="876 reais com 67 centavos"></span>
    </div>
    <div class="poly-component__shipping">x</div>
    </div>
    """
    c = parse_meli_lista_html(html, limit=5)
    assert len(c) == 1
    assert c[0].price_listing == 876.67
    assert c[0].raw_metadata.get("ml_price_source") == "dom"


def test_meli_lista_mais_vendidos_embedded_permalink_price():
    """Página /mais-vendidos: JSON embutido (splinter) com permalink + price, sem ld+json."""
    html = r"""
    <script>window.__meli = {"permalink":"https:\u002F\u002Fwww.mercadolivre.com.br\u002Ffoo-item\u002Fp\u002FMLB11122233",
    "thumbnail":"x","price":88.5,"title":"Item Foo"}</script>
    <a href="https://www.mercadolivre.com.br/foo-item/p/MLB11122233">x</a>
    """
    c = parse_meli_lista_html(html, limit=5)
    assert len(c) == 1
    assert c[0].price_listing == 88.5
    assert c[0].raw_metadata.get("ml_price_source") == "splinter_json"


def test_meli_lista_ld_json_price_wins_over_dom():
    """Schema.org com preço continua canónico; não sobrescrever com DOM."""
    html = """
    <script type="application/ld+json">
    {"@context":"https://schema.org","@graph":[
      {"@type":"Product","name":"Fone X","offers":{
        "url":"https://www.mercadolivre.com.br/fone-x/p/MLB111",
        "price": 99.9,
        "priceCurrency": "BRL"
      }}
    ]}
    </script>
    <a href="https://www.mercadolivre.com.br/fone-x/p/MLB111#x">
    <div class="poly-component__price">
    <span aria-label="876 reais com 67 centavos"></span>
    </div>
    <div class="poly-component__shipping"></div>
    </a>
    """
    c = parse_meli_lista_html(html, limit=5)
    assert len(c) == 1
    assert c[0].price_listing == 99.9
    assert c[0].raw_metadata.get("ml_price_source") is None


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


def test_magalu_next_any_finds_nested_path():
    nx = {
        "props": {
            "pageProps": {
                "pageData": {
                    "rows": [
                        {
                            "path": "/tv-4k/p/xyz/jk/aa",
                            "description": "TV 4K",
                            "price": {"bestPrice": 1999.0},
                        }
                    ]
                }
            }
        }
    }
    c = parse_magalu_next_any_products(nx, limit=5)
    assert len(c) == 1
    assert c[0].listing_title == "TV 4K"
    assert "/p/" in c[0].listing_url


def test_magalu_next_any_from_absolute_product_url():
    nx = {
        "props": {
            "pageProps": {
                "block": {
                    "card": {
                        "url": "https://www.magazineluiza.com.br/geladeira-x/p/99/te/gg/",
                        "title": "Geladeira X",
                    }
                }
            }
        }
    }
    c = parse_magalu_next_any_products(nx, limit=5)
    assert len(c) == 1
    assert c[0].listing_url.endswith("/geladeira-x/p/99/te/gg/")
    assert "Geladeira" in c[0].listing_title


def test_magalu_product_links_html():
    html = '<a href="https://www.magazineluiza.com.br/foo/p/1/jk/abc123.html">x</a>'
    c = parse_magalu_product_links_html(html, limit=5)
    assert len(c) == 1
    assert c[0].listing_url.endswith(".html")
    assert "/p/" in c[0].listing_url


def test_magalu_product_links_relative_href():
    html = '<a href="/smartphone/p/974561600/jk/abcdef0123456789.html">x</a>'
    c = parse_magalu_product_links_html(html, limit=5)
    assert len(c) == 1
    assert c[0].listing_url.startswith("https://www.magazineluiza.com.br/")
    assert "/p/" in c[0].listing_url


def test_magalu_product_links_pdp_te_segment():
    """Formato atual de PDP sem jk: /slug/p/{id}/te/cod/"""
    html = (
        '<a href="https://www.magazineluiza.com.br/smartphone-x/p/240005100/te/op60/">x</a>'
    )
    c = parse_magalu_product_links_html(html, limit=5)
    assert len(c) == 1
    assert "/p/240005100/" in c[0].listing_url
    assert "smartphone" in c[0].listing_title.lower()


def test_shopee_search_items_nested_item_basic():
    data = {
        "items": [
            {
                "item": {
                    "item_basic": {
                        "itemid": 101,
                        "shopid": 202,
                        "name": "Produto SRP",
                        "price": 5000000,
                    }
                }
            }
        ]
    }
    c = candidates_from_shopee_search_items_json(data, 5)
    assert len(c) == 1
    assert c[0].channel_id == "shopee_br"
    assert c[0].raw_metadata.get("itemid") == 101
    assert c[0].raw_metadata.get("shopid") == 202


def test_shopee_search_items_top_level_ids():
    data = {"items": [{"itemid": 303, "shopid": 404, "name": "Top"}]}
    c = candidates_from_shopee_search_items_json(data, 5)
    assert len(c) == 1
    assert "303" in c[0].listing_url or c[0].listing_url.endswith("/303")


def test_shopee_dom_rows_from_browser_eval():
    rows = [
        {
            "title": "Item A",
            "price": 49.9,
            "permalink": "https://shopee.com.br/foo-i.111.222",
            "thumbnail": "https://cf.shopee.com/x.jpg",
            "salesVolume": "1k",
        },
        {"title": "skip", "price": 0, "permalink": "https://shopee.com.br/x-i.1.2"},
    ]
    c = candidates_from_shopee_dom_rows(rows, limit=5)
    assert len(c) == 1
    assert c[0].listing_url == "https://shopee.com.br/foo-i.111.222"
    assert c[0].price_listing == 49.9
    assert c[0].raw_metadata.get("shopid") == "111"
    assert c[0].raw_metadata.get("source") == "shopee_dom_eval"


def test_meli_lista_produto_host():
    html = '<a href="https://produto.mercadolivre.com.br/MLB-1234567890-fone-x">x</a>'
    c = parse_meli_lista_html(html, limit=5)
    assert len(c) == 1
    assert "MLB-1234567890" in c[0].listing_url or "MLB1234567890" in (c[0].raw_metadata.get("meli_id") or "")
