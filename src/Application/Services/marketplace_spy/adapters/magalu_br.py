"""Magazine Luiza — ``__NEXT_DATA__``, walk e hrefs HTML (Playwright).

Isolado: alterações Magalu não devem tocar ML, Shopee ou Amazon.
"""

from __future__ import annotations

import json
import re
from typing import Any, Dict, List
from urllib.parse import unquote, urlparse

from src.Application.Schemas.reverse_mining import MarketplaceTrendCandidate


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
