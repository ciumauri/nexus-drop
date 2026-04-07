"""Parsers puros de páginas de marketplace (HTML/JSON) — sem rede.

Usados pelo Playwright e por testes unitários.
"""

from __future__ import annotations

import json
import re
import unicodedata
from html import unescape as html_unescape
from html import unescape as html_unescape
from typing import Any, Dict, List
from urllib.parse import unquote, urlparse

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


def parse_magalu_next_any_products(nx: Dict[str, Any], *, limit: int) -> List[MarketplaceTrendCandidate]:
    """Busca em `__NEXT_DATA__` páginas que não usam `data.search.products` (ex.: mais-vendidos)."""
    direct = parse_magalu_next_products(nx, limit=limit)
    if direct:
        return direct
    hits: List[Dict[str, Any]] = []

    def _walk(o: Any, depth: int) -> None:
        if depth > 22 or len(hits) >= limit * 6:
            return
        if isinstance(o, dict):
            path = o.get("path")
            if not (isinstance(path, str) and path.startswith("/") and "/p/" in path):
                for key in ("url", "productUrl", "href", "link"):
                    u = o.get(key)
                    if isinstance(u, str) and "magazineluiza.com.br" in u.lower() and "/p/" in u:
                        try:
                            pth = urlparse(u.split("#")[0]).path
                        except Exception:
                            pth = ""
                        if pth.startswith("/") and re.search(r"/p/\d+/", pth):
                            path = pth
                            o = {**o, "path": pth}
                            break
            if isinstance(path, str) and path.startswith("/") and "/p/" in path:
                title = (
                    (o.get("description") or o.get("title") or o.get("name") or "").strip()
                )
                if title or len(path) > 12:
                    hits.append(o)
            for v in o.values():
                _walk(v, depth + 1)
        elif isinstance(o, list):
            for v in o:
                _walk(v, depth + 1)

    _walk(nx.get("props", {}), 0)
    seen_path: set[str] = set()
    uniq: List[Dict[str, Any]] = []
    for h in hits:
        p = (h.get("path") or "").strip()
        if not p or p in seen_path:
            continue
        seen_path.add(p)
        uniq.append(h)
        if len(uniq) >= limit:
            break
    base_host = "https://www.magazineluiza.com.br"
    out: List[MarketplaceTrendCandidate] = []
    for p in uniq[:limit]:
        path = (p.get("path") or "").strip()
        if not path.startswith("/"):
            path = "/" + path
        title = (p.get("description") or p.get("title") or p.get("name") or path).strip()[:500]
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
                listing_title=title,
                listing_url=url,
                price_listing=pl,
                currency_listing="BRL",
                is_trending=True,
                raw_metadata={"magalu_id": pid} if pid else {},
            )
        )
    return out


def parse_magalu_product_links_html(html: str, *, limit: int) -> List[MarketplaceTrendCandidate]:
    """Fallback: hrefs no HTML — PDP clássico ``.../jk/....html`` e formato novo ``.../p/{id}/te/cod/``."""
    blob = html.replace("\\u002F", "/").replace("\\/", "/")
    urls: List[str] = re.findall(
        r"https://www\.magazineluiza\.com\.br[^\s\"'<>?]+?\.html",
        blob,
        flags=re.I,
    )
    urls += re.findall(
        r"https://www\.magazineluiza\.com\.br/[\w\-]+/[\w\-]+/p/\d+/jk/[\w\-]+(?:\.html)?",
        blob,
        flags=re.I,
    )
    urls += re.findall(
        r"https://www\.magazineluiza\.com\.br/[\w\-]+/p/\d+/[\w\-]+/[\w\-]+/?(?=[\s\"'<>]|\?|$)",
        blob,
        flags=re.I,
    )
    for rel in re.findall(r'href="(/[^"<>]*/p/\d+/jk/[^"<>]+\.html)"', blob, flags=re.I):
        urls.append("https://www.magazineluiza.com.br" + rel.split("#")[0])
    for rel in re.findall(
        r'href="(/[\w\-]+/p/\d+/[\w\-]+/[\w\-]+/?)(?:\?[^"#]*)?"',
        blob,
        flags=re.I,
    ):
        urls.append("https://www.magazineluiza.com.br" + rel.split("#")[0].rstrip("/") + "/")
    seen: set[str] = set()
    out: List[MarketplaceTrendCandidate] = []
    for raw in urls:
        u = unquote(raw.split("#")[0].strip())
        if not u.startswith("https://www.magazineluiza.com.br"):
            continue
        low = u.lower()
        if any(x in low for x in ("/ajuda", "/login", "/institucional", "/atendimento", "/black-friday")):
            continue
        if not re.search(r"/p/\d+/", u):
            continue
        dedup = low.split("?")[0].rstrip("/")
        if dedup in seen:
            continue
        seen.add(dedup)
        slug_part = u.replace("https://www.magazineluiza.com.br/", "").lstrip("/").split("/")[0]
        slug = slug_part.replace("-", " ")[:500] if slug_part else "Magazine Luiza"
        out.append(
            MarketplaceTrendCandidate(
                channel_id="magalu_br",
                listing_title=slug or "Magazine Luiza",
                listing_url=u,
                price_listing=None,
                currency_listing="BRL",
                is_trending=True,
                raw_metadata={"source": "html_href"},
            )
        )
        if len(out) >= limit:
            break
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
        url = (p.get("url") or p.get("href") or p.get("path") or "").strip()
        title = (p.get("title") or p.get("name") or p.get("description") or "").strip()
        if not url:
            continue
        if not title:
            title = (url.split("/")[-1] or "produto").replace("-", " ")[:500]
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


def _clean_amazon_listing_title(raw: str) -> str:
    t = html_unescape(raw)
    t = re.sub(r"<[^>]+>", " ", t)
    t = " ".join(t.split())
    low = t.lower()
    for junk in (
        "patrocinado",
        "sponsored",
        "anúncio",
        "publicidade",
    ):
        if low.startswith(junk):
            t = t[len(junk) :].lstrip(" :–-").strip()
            low = t.lower()
    return t[:500].strip()


def _amazon_title_from_serp_snippet(snippet: str, asin: str) -> str:
    """Título junto ao cartão de resultado (aria-label no link /dp, depois spans típicos)."""
    esc = re.escape(asin)
    for pat in (
        rf'<a[^>]*aria-label="([^"]{{8,900}})"[^>]*href="[^"]*/dp/{esc}',
        rf'<a[^>]*href="[^"]*/dp/{esc}[^"]*"[^>]*aria-label="([^"]{{8,900}})"',
    ):
        mm = re.search(pat, snippet, re.I | re.DOTALL)
        if mm:
            t = _clean_amazon_listing_title(mm.group(1))
            if len(t) >= 8 and not t.lower().startswith("ir para"):
                return t
    span_patterns = (
        re.compile(
            r'<h2[^>]*>[\s\S]*?<span[^>]*>([^<]{8,900})</span>',
            re.I,
        ),
        re.compile(
            r'<span[^>]*class="[^"]*a-size-medium[^"]*a-color-base[^"]*"[^>]*>([^<]{8,900})</span>',
            re.I,
        ),
        re.compile(
            r'<span[^>]*class="[^"]*a-size-base-plus[^"]*"[^>]*>([^<]{8,900})</span>',
            re.I,
        ),
    )
    for rx in span_patterns:
        mm = rx.search(snippet)
        if mm:
            t = _clean_amazon_listing_title(mm.group(1))
            if len(t) >= 8:
                return t
    return ""


def parse_amazon_search_asin_html(html: str, *, limit: int) -> List[MarketplaceTrendCandidate]:
    """Resultados de busca / bestsellers: ``data-asin`` + título visível no cartão (não só o ASIN)."""
    text = html.replace("&amp;", "&")
    seen: set[str] = set()
    out: List[MarketplaceTrendCandidate] = []
    for m in re.finditer(r'data-asin="([A-Z0-9]{10})"', text):
        asin = m.group(1)
        if asin == "B000000000" or asin in seen:
            continue
        start = max(0, m.start() - 400)
        snippet = text[start : m.start() + 9000]
        title = _amazon_title_from_serp_snippet(snippet, asin)
        if not title:
            title = f"Produto Amazon ({asin})"
        seen.add(asin)
        out.append(
            MarketplaceTrendCandidate(
                channel_id="amazon_com_br",
                listing_title=title[:500],
                listing_url=f"https://www.amazon.com.br/dp/{asin}",
                price_listing=None,
                currency_listing="BRL",
                is_trending=True,
                raw_metadata={"asin": asin},
            )
        )
        if len(out) >= limit:
            break
    return out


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
                # API costuma enviar em unidades mínimas (×100000); valores baixos ≈ já em reais.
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
    """Converte saída do evaluate no browser (estilo scraper Puppeteer: preço → ancestral → link)."""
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
