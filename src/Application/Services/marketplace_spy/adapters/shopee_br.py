"""Shopee Brasil — JSON search_items, hrefs, HTML e URLs de produto (Playwright).

Isolado: alterações Shopee não devem tocar ML, Magalu ou Amazon.
"""

from __future__ import annotations

import re
import unicodedata
from typing import Any, Dict, List
from urllib.parse import unquote

from src.Application.Schemas.reverse_mining import MarketplaceTrendCandidate


def _shopee_br_slug_prefix(title: str) -> str:
    """Segmento antes de ``-i.shopid.itemid`` (Shopee BR não usa ``/product/shop/item``)."""
    t = unicodedata.normalize("NFKD", (title or "").strip())
    t = t.encode("ascii", "ignore").decode("ascii")
    t = re.sub(r"[^a-zA-Z0-9]+", "-", t).strip("-").lower()
    return t if t else "p"


def shopee_br_product_url(shopid: str | int, itemid: str | int, *, title: str = "") -> str:
    """URL canónica de página de produto Shopee BR: ``https://shopee.com.br/{slug}-i.{shopid}.{itemid}``."""
    slug = _shopee_br_slug_prefix(title)
    return f"https://shopee.com.br/{slug}-i.{shopid}.{itemid}"


def candidates_from_shopee_search_items_json(data: Dict[str, Any], lim: int) -> List[MarketplaceTrendCandidate]:
    """Parse do JSON `search_items` (API v4, `version=2` no pedido — vê rede Shopee BR)."""
    items = data.get("items")
    if items is None:
        items = (data.get("data") or {}).get("items") or []
    if not isinstance(items, list):
        return []
    out: List[MarketplaceTrendCandidate] = []
    for row in items[:lim]:
        if not isinstance(row, dict):
            continue
        basic: Dict[str, Any]
        if "item" in row and isinstance(row["item"], dict):
            inner = row["item"]
            ib = inner.get("item_basic")
            basic = ib if isinstance(ib, dict) else inner
        elif isinstance(row.get("item_basic"), dict):
            basic = row["item_basic"]
        else:
            basic = row
        iid = (
            basic.get("itemid")
            or basic.get("item_id")
            or row.get("itemid")
            or row.get("item_id")
        )
        sid = (
            basic.get("shopid")
            or basic.get("shop_id")
            or row.get("shopid")
            or row.get("shop_id")
        )
        name = (basic.get("name") or row.get("name") or "").strip() or "Shopee item"
        raw_price = basic.get("price") or basic.get("price_min")
        sold = basic.get("sold") or basic.get("historical_sold")
        pl: float | None = None
        if raw_price is not None:
            try:
                rp = float(raw_price)
                pl = (rp / 100_000.0) if rp >= 1000 else rp
            except (TypeError, ValueError):
                pl = None
        try:
            isold = int(sold) if sold is not None else None
        except (TypeError, ValueError):
            isold = None
        if not sid or not iid:
            continue
        url = shopee_br_product_url(sid, iid, title=name)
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
    """Extrai shopid/itemid de URLs Shopee BR: path termina em ``-i.{shopid}.{itemid}`` (formato real do site)."""
    seen: set[tuple[str, str]] = set()
    out: List[MarketplaceTrendCandidate] = []
    pat = re.compile(r"-i\.(\d+)\.(\d+)", re.I)
    for raw in hrefs:
        h = unquote((raw or "").strip())
        if h.startswith("//"):
            h = "https:" + h
        if not h or "shopee.com.br" not in h.lower():
            continue
        m = pat.search(h)
        if not m:
            continue
        shopid, itemid = m.group(1), m.group(2)
        key = (shopid, itemid)
        if key in seen:
            continue
        seen.add(key)
        base = h.split("?", 1)[0].split("#", 1)[0].strip()
        url = base if base.lower().startswith("http") else f"https://shopee.com.br/{base.lstrip('/')}"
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


def candidates_from_shopee_dom_rows(rows: List[Any], *, limit: int) -> List[MarketplaceTrendCandidate]:
    """Converte saída do evaluate no browser (preço → ancestral → link)."""
    out: List[MarketplaceTrendCandidate] = []
    seen: set[str] = set()
    pat_i = re.compile(r"-i\.(\d+)\.(\d+)", re.I)
    for row in rows:
        if len(out) >= limit:
            break
        if not isinstance(row, dict):
            continue
        permalink = str(row.get("permalink") or "").strip()
        if not permalink or not pat_i.search(permalink):
            continue
        permalink = permalink.split("?")[0].split("#")[0].strip()
        if permalink in seen:
            continue
        seen.add(permalink)
        title = str(row.get("title") or "").strip() or "Shopee item"
        try:
            price = float(row.get("price"))
        except (TypeError, ValueError):
            continue
        if price <= 0:
            continue
        thumb = row.get("thumbnail")
        sv = row.get("salesVolume") or row.get("sales_volume")
        meta: Dict[str, Any] = {"source": "shopee_dom_eval"}
        if sv:
            meta["sales_hint"] = str(sv).strip()
        m = pat_i.search(permalink)
        if m:
            meta["shopid"], meta["itemid"] = m.group(1), m.group(2)
        out.append(
            MarketplaceTrendCandidate(
                channel_id="shopee_br",
                listing_title=title[:500],
                listing_url=permalink,
                price_listing=price,
                currency_listing="BRL",
                image_url=str(thumb).strip() if thumb else None,
                is_trending=True,
                raw_metadata=meta,
            )
        )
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
                listing_url=shopee_br_product_url(shopid, itemid),
                price_listing=None,
                currency_listing="BRL",
                is_trending=True,
                raw_metadata={
                    "itemid": int(itemid) if itemid.isdigit() else itemid,
                    "shopid": int(shopid) if shopid.isdigit() else shopid,
                },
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
