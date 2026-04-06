"""Coleta real (HTTP) de candidatos a mineração reversa — ML, Shopee BR, Amazon.com.br, Magalu.

As fontes são APIs páginas públicas; podem falhar (anti-bot, HTML alterado). Em falha devolve lista vazia.
"""

from __future__ import annotations

import json
import logging
import re
from typing import Any, Dict, List
from urllib.parse import quote_plus

import httpx

from src.Application.Schemas.reverse_mining import MarketplaceTrendCandidate
from src.Infrastructure.Config.runtime_settings import get_runtime_int, get_runtime_str

logger = logging.getLogger(__name__)

_DEFAULT_UA = (
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
    "(KHTML, like Gecko) Chrome/122.0.0.0 Safari/537.36"
)


def _limit() -> int:
    return max(3, min(30, get_runtime_int("NEXUS_SPY_ITEMS_PER_CHANNEL", 8)))


def _timeout() -> float:
    return float(max(5, min(60, get_runtime_int("NEXUS_SPY_HTTP_TIMEOUT_SEC", 22))))


def _client() -> httpx.Client:
    return httpx.Client(
        timeout=_timeout(),
        headers={"User-Agent": _DEFAULT_UA, "Accept-Language": "pt-BR,pt;q=0.9"},
        follow_redirects=True,
    )


def collect_meli_br_candidates() -> List[MarketplaceTrendCandidate]:
    """Mercado Livre: API pública sites/MLB/search."""
    lim = _limit()
    cat = get_runtime_str("NEXUS_SPY_MELI_CATEGORY_ID", "").strip()
    q = get_runtime_str("NEXUS_SPY_MELI_QUERY", "celular").strip() or "celular"
    try:
        with _client() as c:
            params: Dict[str, Any] = {"sort": "sold_quantity_desc", "limit": lim}
            if cat:
                params["category"] = cat
            else:
                params["q"] = q
            r = c.get("https://api.mercadolibre.com/sites/MLB/search", params=params)
            r.raise_for_status()
            data = r.json()
        out: List[MarketplaceTrendCandidate] = []
        for it in (data.get("results") or [])[:lim]:
            iid = str(it.get("id", ""))
            title = (it.get("title") or "").strip() or f"MLB {iid}"
            url = (it.get("permalink") or "").strip() or f"https://produto.mercadolivre.com.br/MLB-{iid}"
            price = it.get("price")
            sold = it.get("sold_quantity")
            try:
                pl = float(price) if price is not None else None
            except (TypeError, ValueError):
                pl = None
            try:
                isold = int(sold) if sold is not None else None
            except (TypeError, ValueError):
                isold = None
            thumb = it.get("thumbnail")
            out.append(
                MarketplaceTrendCandidate(
                    channel_id="meli_br",
                    listing_title=title[:500],
                    listing_url=url,
                    indicative_sold_30d=isold,
                    price_listing=pl,
                    currency_listing="BRL",
                    image_url=str(thumb) if thumb else None,
                    is_trending=True,
                    raw_metadata={"meli_id": iid},
                )
            )
        return out
    except Exception as e:
        logger.warning("http_spies meli_br: %s", e)
        return []


def collect_shopee_br_candidates() -> List[MarketplaceTrendCandidate]:
    """Shopee BR: endpoint de busca usado pelo site (pode mudar)."""
    kw = get_runtime_str("NEXUS_SPY_SHOPEE_QUERY", "fone bluetooth").strip() or "fone bluetooth"
    lim = _limit()
    try:
        with _client() as c:
            r = c.get(
                "https://shopee.com.br/api/v4/search/search_items",
                params={
                    "by": "sales",
                    "keyword": kw,
                    "limit": lim,
                    "newest": 0,
                    "page_type": "search",
                    "scenario": "PAGE_GLOBAL_SEARCH",
                },
                headers={"Referer": f"https://shopee.com.br/search?keyword={quote_plus(kw)}"},
            )
            r.raise_for_status()
            data = r.json()
        items = (data.get("items") or data.get("data", {}).get("items") or [])[:lim]
        out: List[MarketplaceTrendCandidate] = []
        for row in items:
            basic = row.get("item_basic") or row
            iid = basic.get("itemid") or basic.get("item_id")
            sid = basic.get("shopid") or basic.get("shop_id")
            name = (basic.get("name") or "").strip() or "Shopee item"
            raw_price = basic.get("price") or basic.get("price_min")
            sold = basic.get("sold") or basic.get("historical_sold")
            try:
                # Shopee BR: preço em unidades * 10^5
                if raw_price is not None:
                    pl = float(raw_price) / 100_000.0
                else:
                    pl = None
            except (TypeError, ValueError):
                pl = None
            try:
                isold = int(sold) if sold is not None else None
            except (TypeError, ValueError):
                isold = None
            url = (
                f"https://shopee.com.br/product/{sid}/{iid}"
                if sid and iid
                else f"https://shopee.com.br/search?keyword={quote_plus(kw)}"
            )
            out.append(
                MarketplaceTrendCandidate(
                    channel_id="shopee_br",
                    listing_title=name[:500],
                    listing_url=url,
                    indicative_sold_30d=isold,
                    price_listing=pl,
                    currency_listing="BRL",
                    is_trending=True,
                    raw_metadata={"itemid": iid, "shopid": sid},
                )
            )
        return out
    except Exception as e:
        logger.warning("http_spies shopee_br: %s", e)
        return []


def collect_amazon_br_candidates() -> List[MarketplaceTrendCandidate]:
    """Amazon.com.br: página de resultados (regex ASIN) — frágil mas sem PA-API."""
    q = get_runtime_str("NEXUS_SPY_AMAZON_QUERY", "fone bluetooth").strip() or "fone bluetooth"
    lim = _limit()
    try:
        with _client() as c:
            r = c.get(
                f"https://www.amazon.com.br/s?k={quote_plus(q)}",
                headers={"Accept": "text/html", "Accept-Language": "pt-BR"},
            )
            r.raise_for_status()
            html = r.text
        asins = []
        for m in re.finditer(r'data-asin="([A-Z0-9]{10})"', html):
            a = m.group(1)
            if a not in asins and a != "B000000000":
                asins.append(a)
            if len(asins) >= lim:
                break
        out: List[MarketplaceTrendCandidate] = []
        for asin in asins:
            out.append(
                MarketplaceTrendCandidate(
                    channel_id="amazon_com_br",
                    listing_title=f"Amazon.com.br {asin}",
                    listing_url=f"https://www.amazon.com.br/dp/{asin}",
                    price_listing=None,
                    currency_listing="BRL",
                    is_trending=True,
                    raw_metadata={"asin": asin},
                )
            )
        return out
    except Exception as e:
        logger.warning("http_spies amazon_com_br: %s", e)
        return []


def _magalu_products_from_next(obj: Any, depth: int = 0) -> List[Dict[str, Any]]:
    if depth > 14 or obj is None:
        return []
    found: List[Dict[str, Any]] = []
    if isinstance(obj, dict):
        if "url" in obj and "title" in obj and isinstance(obj.get("title"), str):
            found.append(obj)
        for v in obj.values():
            found.extend(_magalu_products_from_next(v, depth + 1))
    elif isinstance(obj, list):
        for v in obj:
            found.extend(_magalu_products_from_next(v, depth + 1))
    return found


def collect_magalu_br_candidates() -> List[MarketplaceTrendCandidate]:
    """Magazine Luiza: extrai JSON de __NEXT_DATA__ na página de busca."""
    q = get_runtime_str("NEXUS_SPY_MAGALU_QUERY", "fone bluetooth").strip() or "fone bluetooth"
    lim = _limit()
    try:
        with _client() as c:
            r = c.get(
                f"https://www.magazineluiza.com.br/busca/{quote_plus(q)}",
                headers={"Accept": "text/html"},
            )
            r.raise_for_status()
            html = r.text
        m = re.search(
            r'<script id="__NEXT_DATA__" type="application/json">(.+?)</script>',
            html,
            re.DOTALL,
        )
        if not m:
            return []
        nx = json.loads(m.group(1))
        raw_list = _magalu_products_from_next(nx)[: lim * 4]
        out: List[MarketplaceTrendCandidate] = []
        seen: set[str] = set()
        for p in raw_list:
            url = (p.get("url") or p.get("href") or "").strip()
            title = (p.get("title") or p.get("name") or "").strip()
            if not url or not title:
                continue
            if not url.startswith("http"):
                url = "https://www.magazineluiza.com.br" + (url if url.startswith("/") else f"/{url}")
            if url in seen:
                continue
            seen.add(url)
            price = p.get("price") or p.get("bestPrice") or p.get("listPrice")
            try:
                pl = float(price) if price is not None else None
            except (TypeError, ValueError):
                pl = None
            out.append(
                MarketplaceTrendCandidate(
                    channel_id="magalu_br",
                    listing_title=title[:500],
                    listing_url=url,
                    price_listing=pl,
                    currency_listing="BRL",
                    is_trending=True,
                    raw_metadata={},
                )
            )
            if len(out) >= lim:
                break
        return out
    except Exception as e:
        logger.warning("http_spies magalu_br: %s", e)
        return []


HTTP_COLLECTORS = {
    "meli_br": collect_meli_br_candidates,
    "shopee_br": collect_shopee_br_candidates,
    "amazon_com_br": collect_amazon_br_candidates,
    "magalu_br": collect_magalu_br_candidates,
}
