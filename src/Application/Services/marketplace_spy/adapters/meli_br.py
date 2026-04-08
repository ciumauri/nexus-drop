"""Mercado Livre (Brasil) — JSON de API e HTML de listagens (Playwright).

Isolado: alterações ML não devem tocar Amazon, Shopee ou Magalu.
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


def _meli_currency_ok_for_br(cc: str) -> bool:
    t = (cc or "").strip().upper()
    return t in ("", "BRL")


def _meli_float_price(pv: Any) -> float | None:
    if pv is None:
        return None
    try:
        x = float(pv)
    except (TypeError, ValueError):
        return None
    return x if x > 0 else None


def _meli_register_ld_offer(url: str, price: Any, currency: str, urls_out: List[str], prices: Dict[str, float]) -> None:
    if not isinstance(url, str) or not re.search(r"mercadolivre\.com\.br/.+/p/MLB\d+", url, re.I):
        return
    key = url.split("#")[0].strip()
    if not _meli_currency_ok_for_br(currency):
        return
    pl = _meli_float_price(price)
    urls_out.append(key)
    if pl is not None:
        prices[key] = pl


def _meli_ld_json_urls_and_prices(html: str) -> tuple[List[str], Dict[str, float]]:
    """URLs `/p/MLB…` e preço BRL por URL a partir de ``application/ld+json`` (Schema.org)."""
    urls_out: List[str] = []
    prices: Dict[str, float] = {}
    for m in re.finditer(
        r'<script[^>]+type\s*=\s*["\']application/ld\+json["\'][^>]*>(.*?)</script>',
        html,
        re.I | re.DOTALL,
    ):
        raw = (m.group(1) or "").strip()
        if not raw:
            continue
        try:
            data = json.loads(raw)
        except json.JSONDecodeError:
            continue

        def _from_product(node: Dict[str, Any]) -> None:
            typ = node.get("@type")
            is_prod = typ == "Product" or (isinstance(typ, list) and "Product" in typ)
            if not is_prod:
                return
            off = node.get("offers")
            if isinstance(off, dict):
                u = off.get("url")
                cc = str(off.get("priceCurrency") or "")
                pv = off.get("price")
                if isinstance(u, str):
                    _meli_register_ld_offer(u, pv, cc, urls_out, prices)
            elif isinstance(off, list):
                for o in off:
                    if not isinstance(o, dict):
                        continue
                    u = o.get("url")
                    if not isinstance(u, str):
                        continue
                    cc = str(o.get("priceCurrency") or "")
                    pv = o.get("price")
                    _meli_register_ld_offer(u, pv, cc, urls_out, prices)

        if isinstance(data, dict):
            graph = data.get("@graph")
            if isinstance(graph, list):
                for node in graph:
                    if isinstance(node, dict):
                        _from_product(node)
            _from_product(data)
        elif isinstance(data, list):
            for node in data:
                if isinstance(node, dict):
                    _from_product(node)
                    g2 = node.get("@graph")
                    if isinstance(g2, list):
                        for n2 in g2:
                            if isinstance(n2, dict):
                                _from_product(n2)
    return urls_out, prices


def _meli_listing_urls_from_ld_json(html: str) -> List[str]:
    urls, _ = _meli_ld_json_urls_and_prices(html)
    return urls


def _meli_price_for_listing_url(base: str, prices: Dict[str, float]) -> float | None:
    if base in prices:
        return prices[base]
    m_cat = re.search(r"/p/(MLB\d+)\b", base, re.I)
    if not m_cat:
        return None
    cat = m_cat.group(1).upper()
    for k, v in prices.items():
        if cat in k.upper():
            return v
    return None


def parse_meli_lista_html(html: str, *, limit: int) -> List[MarketplaceTrendCandidate]:
    """Extrai anúncios da lista ML: hrefs, JSON-LD Product/offers.url, produto.mercadolivre…/MLB-…"""
    text = html.replace("&amp;", "&")
    raw_hrefs: List[str] = []
    _ld_urls, ld_prices = _meli_ld_json_urls_and_prices(text)
    raw_hrefs.extend(_ld_urls)
    for pat in (
        r'href="(https://www\.mercadolivre\.com\.br/[^"]+/p/MLB\d+[^"]*)',
        r"href='(https://www\.mercadolivre\.com\.br/[^']+/p/MLB\d+[^']*)",
        r'href="(https://produto\.mercadolivre\.com\.br/MLB-\d+[^"#]*)',
        r"href='(https://produto\.mercadolivre\.com\.br/MLB-\d+[^'#]*)",
    ):
        raw_hrefs.extend(re.findall(pat, text, flags=re.I))
    for m in re.finditer(
        r"(https://produto\.mercadolivre\.com\.br/MLB-\d+)(?:[/?#\"'\s]|$)",
        text,
        flags=re.I,
    ):
        raw_hrefs.append(m.group(1))
    seen: set[str] = set()
    out: List[MarketplaceTrendCandidate] = []
    for raw in raw_hrefs:
        frag = raw
        base = raw.split("#")[0].strip().rstrip("\\")
        if base in seen:
            continue
        seen.add(base)
        if re.search(r"/p/MLB\d+", base, re.I):
            slug_m = re.search(r"mercadolivre\.com\.br/(.+)/p/(MLB\d+)\b", base, re.I)
            slug = slug_m.group(1) if slug_m else "item"
            title = unquote(slug.replace("-", " "))[:500]
            wid_m = re.search(r"wid=(MLB\d+)", frag)
            catalog_id = slug_m.group(2) if slug_m else ""
            meli_id = wid_m.group(1) if wid_m else catalog_id
        else:
            im = re.search(r"/MLB-(\d+)(?:-([^/?#]+))?", base, re.I)
            if im:
                meli_id = f"MLB{im.group(1)}"
                slug_t = (im.group(2) or "").replace("-", " ")
                title = unquote(slug_t)[:500] if slug_t else f"MLB {im.group(1)}"
            else:
                meli_id = ""
                title = "Mercado Livre"
        pl_meli = _meli_price_for_listing_url(base, ld_prices)
        out.append(
            MarketplaceTrendCandidate(
                channel_id="meli_br",
                listing_title=title or "Mercado Livre",
                listing_url=base,
                price_listing=pl_meli,
                currency_listing="BRL",
                is_trending=True,
                raw_metadata={"meli_id": meli_id, "source": "lista_html"},
            )
        )
        if len(out) >= limit:
            break
    return out
