"""Fachada retrocompatível: cada marketplace tem o seu módulo em ``adapters/``.

- ``adapters/meli_br.py`` — Mercado Livre
- ``adapters/shopee_br.py`` — Shopee BR
- ``adapters/magalu_br.py`` — Magazine Luiza
- ``adapters/amazon_br.py`` — Amazon.com.br

Testes e código legado podem continuar a importar deste ficheiro.
"""

from __future__ import annotations

from typing import List

from src.Application.Schemas.reverse_mining import MarketplaceTrendCandidate
from src.Application.Services.marketplace_spy.adapters.amazon_br import (
    collect_amazon_br_candidates_from_html,
)
from src.Application.Services.marketplace_spy.adapters.magalu_br import (
    candidates_from_magalu_walk,
    magalu_next_from_html,
    magalu_walk_legacy,
    parse_magalu_next_any_products,
    parse_magalu_next_products,
    parse_magalu_product_links_html,
)
from src.Application.Services.marketplace_spy.adapters.meli_br import (
    candidates_from_meli_search_json,
    parse_meli_lista_html,
)
from src.Application.Services.marketplace_spy.adapters.shopee_br import (
    candidates_from_shopee_dom_rows,
    candidates_from_shopee_hrefs,
    candidates_from_shopee_search_items_json,
    parse_shopee_search_html,
    shopee_br_product_url,
)


def parse_amazon_search_asin_html(html: str, *, limit: int) -> List[MarketplaceTrendCandidate]:
    return collect_amazon_br_candidates_from_html(html, limit=limit)


__all__ = [
    "candidates_from_magalu_walk",
    "candidates_from_meli_search_json",
    "candidates_from_shopee_dom_rows",
    "candidates_from_shopee_hrefs",
    "candidates_from_shopee_search_items_json",
    "collect_amazon_br_candidates_from_html",
    "magalu_next_from_html",
    "magalu_walk_legacy",
    "parse_amazon_search_asin_html",
    "parse_magalu_next_any_products",
    "parse_magalu_next_products",
    "parse_magalu_product_links_html",
    "parse_meli_lista_html",
    "parse_shopee_search_html",
    "shopee_br_product_url",
]
