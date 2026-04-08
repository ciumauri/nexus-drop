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


def _meli_embedded_splinter_prices(html: str) -> Dict[str, float]:
    """Preço BRL por URL canónica a partir de JSON embutido (ex. página /mais-vendidos, carrosséis splinter).

    Não há ``application/ld+json`` nem poly-card nessa variante; o estado vem como
    ``"permalink"`` + ``"price"`` em blobs escapados (``\\u002F``).
    """
    t = html.replace("\\u002F", "/").replace("\u002F", "/")
    out: Dict[str, float] = {}
    for m in re.finditer(
        r'"permalink"\s*:\s*"(https://www\.mercadolivre\.com\.br/[^"]+/p/MLB\d+)',
        t,
        re.I,
    ):
        base = m.group(1).split("#")[0].strip()
        window = t[m.end() : m.end() + 3200]
        pm = re.search(r'"price"\s*:\s*([0-9]+(?:\.[0-9]+)?)', window)
        if not pm:
            continue
        pl = _meli_float_price(pm.group(1))
        if pl is not None:
            out[base] = pl
    return out


def _meli_dom_price_near_listing_href(html: str, listing_base: str) -> float | None:
    """Se o Schema.org não trouxe `offers.price`, lê o poly-card (andes-money-amount / aria-label).

    Cobre HTML sem JSON-LD completo ou com mapa desalinhado, quando o grid ainda mostra R$ no DOM.
    """
    base = listing_base.split("#")[0].strip()
    pos = -1
    for prefix in (f'href="{base}', f"href='{base}"):
        pos = html.find(prefix)
        if pos >= 0:
            break
    if pos < 0:
        return None
    window = html[pos : pos + 6500]
    best: float | None = None
    for m in re.finditer(
        r'aria-label="[^"]*?(\d+)\s+reais\s+com\s+(\d+)\s+centavos"',
        window,
        re.I,
    ):
        v = int(m.group(1)) + int(m.group(2)) / 100.0
        best = v if best is None else max(best, v)
    if best is not None:
        return best
    ag = re.search(r'aria-label="Agora:\s*(\d+)\s+reais"', window, re.I)
    if ag:
        return float(ag.group(1))
    cur = re.search(
        r'poly-price__current(.{0,1200}?)(?:</div>|</span></div>)',
        window,
        re.DOTALL | re.I,
    )
    sub = cur.group(1) if cur else window
    frac_m = re.search(
        r'andes-money-amount__fraction"[^>]*>([\d.]+)</span>',
        sub,
        re.I,
    )
    if not frac_m:
        return None
    try:
        whole = float(frac_m.group(1).replace(".", "").replace(",", ""))
    except ValueError:
        return None
    cents_m = re.search(
        r'andes-money-amount__cents"[^>]*>(\d+)</span>',
        sub,
        re.I,
    )
    if cents_m:
        whole += int(cents_m.group(1)) / 100.0
    return whole if whole > 0 else None


def parse_meli_lista_html(html: str, *, limit: int) -> List[MarketplaceTrendCandidate]:
    """Extrai anúncios da lista ML: hrefs, JSON-LD Product/offers.url, produto.mercadolivre…/MLB-…"""
    text = html.replace("&amp;", "&")
    raw_hrefs: List[str] = []
    _ld_urls, ld_prices = _meli_ld_json_urls_and_prices(text)
    embed_prices = _meli_embedded_splinter_prices(text)
    merged_prices: Dict[str, float] = {**embed_prices, **ld_prices}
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
        pl_meli = _meli_price_for_listing_url(base, merged_prices)
        meta: Dict[str, Any] = {"meli_id": meli_id, "source": "lista_html"}
        base_key = base.split("#")[0].strip()
        if pl_meli is not None and base_key not in ld_prices and base_key in embed_prices:
            meta["ml_price_source"] = "splinter_json"
        if pl_meli is None and re.search(r"/p/MLB\d+", base, re.I):
            dom_p = _meli_dom_price_near_listing_href(text, base)
            if dom_p is not None:
                pl_meli = dom_p
                meta["ml_price_source"] = "dom"
        out.append(
            MarketplaceTrendCandidate(
                channel_id="meli_br",
                listing_title=title or "Mercado Livre",
                listing_url=base,
                price_listing=pl_meli,
                currency_listing="BRL",
                is_trending=True,
                raw_metadata=meta,
            )
        )
        if len(out) >= limit:
            break
    return out
