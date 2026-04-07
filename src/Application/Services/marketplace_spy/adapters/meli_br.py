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


def _meli_listing_urls_from_ld_json(html: str) -> List[str]:
    """URLs `/p/MLB…` em ``application/ld+json`` (frontend search-nordic costuma encher o grafo Schema.org)."""
    out: List[str] = []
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

        def _urls_from_product(node: Dict[str, Any]) -> None:
            typ = node.get("@type")
            is_prod = typ == "Product" or (isinstance(typ, list) and "Product" in typ)
            if not is_prod:
                return
            off = node.get("offers")
            cand: List[str] = []
            if isinstance(off, dict) and isinstance(off.get("url"), str):
                cand.append(off["url"])
            elif isinstance(off, list):
                for o in off:
                    if isinstance(o, dict) and isinstance(o.get("url"), str):
                        cand.append(o["url"])
            for u in cand:
                if re.search(r"mercadolivre\.com\.br/.+/p/MLB\d+", u, re.I):
                    out.append(u.split("#")[0])

        if isinstance(data, dict):
            graph = data.get("@graph")
            if isinstance(graph, list):
                for node in graph:
                    if isinstance(node, dict):
                        _urls_from_product(node)
            _urls_from_product(data)
        elif isinstance(data, list):
            for node in data:
                if isinstance(node, dict):
                    _urls_from_product(node)
                    g2 = node.get("@graph")
                    if isinstance(g2, list):
                        for n2 in g2:
                            if isinstance(n2, dict):
                                _urls_from_product(n2)
    return out


def parse_meli_lista_html(html: str, *, limit: int) -> List[MarketplaceTrendCandidate]:
    """Extrai anúncios da lista ML: hrefs, JSON-LD Product/offers.url, produto.mercadolivre…/MLB-…"""
    text = html.replace("&amp;", "&")
    raw_hrefs: List[str] = []
    raw_hrefs.extend(_meli_listing_urls_from_ld_json(text))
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
        out.append(
            MarketplaceTrendCandidate(
                channel_id="meli_br",
                listing_title=title or "Mercado Livre",
                listing_url=base,
                price_listing=None,
                currency_listing="BRL",
                is_trending=True,
                raw_metadata={"meli_id": meli_id, "source": "lista_html"},
            )
        )
        if len(out) >= limit:
            break
    return out
