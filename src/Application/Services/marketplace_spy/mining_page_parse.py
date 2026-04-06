"""Parsers puros de páginas de marketplace (HTML/JSON) — sem rede.

Usados pelo Playwright e por testes unitários.
"""

from __future__ import annotations

import json
import re
from typing import Any, Dict, List
from urllib.parse import unquote

from src.Application.Schemas.reverse_mining import MarketplaceTrendCandidate


def candidates_from_meli_search_json(data: Dict[str, Any], lim: int) -> List[MarketplaceTrendCandidate]:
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


def parse_meli_lista_html(html: str, *, limit: int) -> List[MarketplaceTrendCandidate]:
    """Extrai anúncios da página lista do ML (polycard /p/MLB…)."""
    text = html.replace("&amp;", "&")
    hrefs = re.findall(
        r'href="(https://www\.mercadolivre\.com\.br/[^"]+/p/MLB\d+(?:#[^"]*)?)"',
        text,
    )
    seen: set[str] = set()
    out: List[MarketplaceTrendCandidate] = []
    for raw in hrefs:
        base = raw.split("#")[0].strip()
        if base in seen:
            continue
        seen.add(base)
        slug_m = re.search(r"mercadolivre\.com\.br/(.+)/p/(MLB\d+)\b", base)
        slug = slug_m.group(1) if slug_m else "item"
        title = unquote(slug.replace("-", " "))[:500]
        wid_m = re.search(r"wid=(MLB\d+)", raw)
        catalog_id = slug_m.group(2) if slug_m else ""
        meli_id = wid_m.group(1) if wid_m else catalog_id
        out.append(
            MarketplaceTrendCandidate(
                channel_id="meli_br",
                listing_title=title,
                listing_url=base,
                price_listing=None,
                currency_listing="BRL",
                is_trending=True,
                raw_metadata={"meli_id": meli_id or catalog_id, "source": "lista_html"},
            )
        )
        if len(out) >= limit:
            break
    return out


def parse_magalu_next_products(nx: Dict[str, Any], *, limit: int) -> List[MarketplaceTrendCandidate]:
    """Usa o caminho estável do Next.js na busca Magalu."""
    products = (
        nx.get("props", {})
        .get("pageProps", {})
        .get("data", {})
        .get("search", {})
        .get("products")
    )
    if not isinstance(products, list):
        return []
    out: List[MarketplaceTrendCandidate] = []
    base_host = "https://www.magazineluiza.com.br"
    for p in products[:limit]:
        if not isinstance(p, dict):
            continue
        path = (p.get("path") or "").strip()
        if not path:
            continue
        if not path.startswith("/"):
            path = "/" + path
        title = (p.get("description") or "").strip() or path
        url = base_host + path.split("?")[0]
        pl: float | None = None
        price_block = p.get("price")
        if isinstance(price_block, dict):
            for key in ("bestPrice", "price", "fullPrice"):
                rawp = price_block.get(key)
                if rawp is None:
                    continue
                try:
                    pl = float(rawp)
                    break
                except (TypeError, ValueError):
                    try:
                        pl = float(str(rawp).replace(",", "."))
                        break
                    except (TypeError, ValueError):
                        continue
        pid = str(p.get("id", "") or "")
        out.append(
            MarketplaceTrendCandidate(
                channel_id="magalu_br",
                listing_title=title[:500],
                listing_url=url,
                price_listing=pl,
                currency_listing="BRL",
                is_trending=True,
                raw_metadata={"magalu_id": pid} if pid else {},
            )
        )
    return out


def magalu_walk_legacy(obj: Any, depth: int = 0) -> List[Dict[str, Any]]:
    """Fallback genérico se a estrutura Next mudar."""
    if depth > 14 or obj is None:
        return []
    found: List[Dict[str, Any]] = []
    if isinstance(obj, dict):
        if "url" in obj and "title" in obj and isinstance(obj.get("title"), str):
            found.append(obj)
        for v in obj.values():
            found.extend(magalu_walk_legacy(v, depth + 1))
    elif isinstance(obj, list):
        for v in obj:
            found.extend(magalu_walk_legacy(v, depth + 1))
    return found


def candidates_from_magalu_walk(raw_list: List[Dict[str, Any]], *, limit: int) -> List[MarketplaceTrendCandidate]:
    out: List[MarketplaceTrendCandidate] = []
    seen: set[str] = set()
    for p in raw_list[: limit * 4]:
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
        if len(out) >= limit:
            break
    return out


def parse_amazon_search_asin_html(html: str, *, limit: int) -> List[MarketplaceTrendCandidate]:
    asins: List[str] = []
    for m in re.finditer(r'data-asin="([A-Z0-9]{10})"', html):
        a = m.group(1)
        if a not in asins and a != "B000000000":
            asins.append(a)
        if len(asins) >= limit:
            break
    return [
        MarketplaceTrendCandidate(
            channel_id="amazon_com_br",
            listing_title=f"Amazon.com.br {asin}",
            listing_url=f"https://www.amazon.com.br/dp/{asin}",
            price_listing=None,
            currency_listing="BRL",
            is_trending=True,
            raw_metadata={"asin": asin},
        )
        for asin in asins
    ]


def candidates_from_shopee_search_items_json(data: Dict[str, Any], lim: int) -> List[MarketplaceTrendCandidate]:
    """Parse do JSON `search_items` (API v4) — mesmo formato que o browser obtém em XHR."""
    items = data.get("items")
    if items is None:
        items = (data.get("data") or {}).get("items") or []
    if not isinstance(items, list):
        return []
    out: List[MarketplaceTrendCandidate] = []
    for row in items[:lim]:
        if not isinstance(row, dict):
            continue
        basic = row.get("item_basic") or row
        iid = basic.get("itemid") or basic.get("item_id")
        sid = basic.get("shopid") or basic.get("shop_id")
        name = (basic.get("name") or "").strip() or "Shopee item"
        raw_price = basic.get("price") or basic.get("price_min")
        sold = basic.get("sold") or basic.get("historical_sold")
        try:
            pl = float(raw_price) / 100_000.0 if raw_price is not None else None
        except (TypeError, ValueError):
            pl = None
        try:
            isold = int(sold) if sold is not None else None
        except (TypeError, ValueError):
            isold = None
        if not sid or not iid:
            continue
        url = f"https://shopee.com.br/product/{sid}/{iid}"
        meta: Dict[str, Any] = {"itemid": iid, "shopid": sid}
        out.append(
            MarketplaceTrendCandidate(
                channel_id="shopee_br",
                listing_title=name[:500],
                listing_url=url,
                indicative_sold_30d=isold,
                price_listing=pl,
                currency_listing="BRL",
                is_trending=True,
                raw_metadata=meta,
            )
        )
    return out


def _normalize_shopee_html_blob(html: str) -> str:
    """Expande escapes frequentes em JSON/HTML embutido da Shopee."""
    t = html
    for a, b in (("\\u002f", "/"), ("\\/", "/"), ("\\u002e", "."), ("&amp;", "&")):
        t = t.replace(a, b)
    return t


def candidates_from_shopee_hrefs(hrefs: List[str], *, limit: int) -> List[MarketplaceTrendCandidate]:
    """Extrai shopid/itemid de hrefs absolutos (lista da DOM ou regex no HTML)."""
    seen: set[tuple[str, str]] = set()
    out: List[MarketplaceTrendCandidate] = []
    pat_i = re.compile(r"-i\.(\d+)\.(\d+)", re.I)
    pat_prod = re.compile(r"shopee\.com\.br/(?:[^/]+/)?product/(\d+)/(\d+)", re.I)
    for raw in hrefs:
        h = unquote((raw or "").strip())
        if not h:
            continue
        m = pat_i.search(h) or pat_prod.search(h)
        if not m:
            continue
        shopid, itemid = m.group(1), m.group(2)
        key = (shopid, itemid)
        if key in seen:
            continue
        seen.add(key)
        url = f"https://shopee.com.br/product/{shopid}/{itemid}"
        out.append(
            MarketplaceTrendCandidate(
                channel_id="shopee_br",
                listing_title=f"Shopee {itemid}"[:500],
                listing_url=url,
                indicative_sold_30d=None,
                price_listing=None,
                currency_listing="BRL",
                is_trending=True,
                raw_metadata={
                    "itemid": int(itemid) if itemid.isdigit() else itemid,
                    "shopid": int(shopid) if shopid.isdigit() else shopid,
                },
            )
        )
        if len(out) >= limit:
            break
    return out


def parse_shopee_search_html(html: str, *, limit: int) -> List[MarketplaceTrendCandidate]:
    """Extrai pares shopid/itemid do HTML/JSON de resultados Shopee BR."""
    t = _normalize_shopee_html_blob(html)
    hrefs = list(dict.fromkeys(re.findall(r"https://shopee\.com\.br/[^\s\"'<>)\]]+", t)))
    out = candidates_from_shopee_hrefs(hrefs, limit=limit)
    if len(out) >= limit:
        return out

    seen = {(str(c.raw_metadata.get("shopid")), str(c.raw_metadata.get("itemid"))) for c in out}

    def _add(shopid: str, itemid: str) -> None:
        nonlocal out
        key = (shopid, itemid)
        if key in seen:
            return
        seen.add(key)
        out.append(
            MarketplaceTrendCandidate(
                channel_id="shopee_br",
                listing_title=f"Shopee {itemid}"[:500],
                listing_url=f"https://shopee.com.br/product/{shopid}/{itemid}",
                price_listing=None,
                currency_listing="BRL",
                is_trending=True,
                raw_metadata={"itemid": int(itemid) if itemid.isdigit() else itemid, "shopid": int(shopid) if shopid.isdigit() else shopid},
            )
        )

    for m in re.finditer(r"shopee\.com\.br/(?:[\w%-]+)-i\.(\d+)\.(\d+)", t, re.I):
        _add(m.group(1), m.group(2))
        if len(out) >= limit:
            return out[:limit]

    for m in re.finditer(r'"itemid"\s*:\s*(\d+).*?"shopid"\s*:\s*(\d+)', t, re.DOTALL):
        _add(m.group(2), m.group(1))
        if len(out) >= limit:
            return out[:limit]
    for m in re.finditer(r'"shopid"\s*:\s*(\d+).*?"itemid"\s*:\s*(\d+)', t, re.DOTALL):
        _add(m.group(1), m.group(2))
        if len(out) >= limit:
            return out[:limit]

    for m in re.finditer(r"-i\.(\d+)\.(\d+)", t):
        _add(m.group(1), m.group(2))
        if len(out) >= limit:
            return out[:limit]

    return out[:limit]


def magalu_next_from_html(html: str) -> Dict[str, Any] | None:
    m = re.search(
        r'<script id="__NEXT_DATA__" type="application/json">(.+?)</script>',
        html,
        re.DOTALL,
    )
    if not m:
        return None
    try:
        return json.loads(m.group(1))
    except json.JSONDecodeError:
        return None
