"""Amazon.com.br — candidatos a partir de HTML de busca / bestsellers (Playwright).

Mantido isolado: alterações aqui não devem tocar ML, Shopee ou Magalu.
"""

from __future__ import annotations

import re
from html import unescape as html_unescape
from typing import List, Optional

from src.Application.Schemas.reverse_mining import MarketplaceTrendCandidate

_PLACEHOLDER_ASINS = frozenset({"B000000000", "XXXXXXXXXX"})


def _normalize_asin(raw: str) -> str | None:
    if not raw or len(raw) != 10:
        return None
    u = raw.strip().upper()
    if not re.match(r"^[A-Z0-9]{10}$", u):
        return None
    if u in _PLACEHOLDER_ASINS:
        return None
    return u


def _asins_in_document_order(html: str) -> List[str]:
    """Ordem de aparição: ``data-asin`` (várias grafias) e depois URLs ``/dp/``, ``/gp/product/``."""
    text = html.replace("&amp;", "&")
    seen: set[str] = set()
    ordered: List[str] = []

    def _add(raw: str) -> None:
        a = _normalize_asin(raw)
        if a and a not in seen:
            seen.add(a)
            ordered.append(a)

    for m in re.finditer(
        r"""data-asin\s*=\s*(["'])([A-Za-z0-9]{10})\1""",
        text,
        re.I,
    ):
        _add(m.group(2))

    for m in re.finditer(r"/dp/([A-Za-z0-9]{10})(?=[/?\"'\s&]|$)", text, re.I):
        _add(m.group(1))

    for m in re.finditer(r"/gp/product/([A-Za-z0-9]{10})(?=[/?\"'\s&]|$)", text, re.I):
        _add(m.group(1))

    return ordered


def _clean_listing_title(raw: str) -> str:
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


def _title_from_serp_snippet(snippet: str, asin: str) -> str:
    esc = re.escape(asin)
    for pat in (
        rf'<a[^>]*aria-label="([^"]{{8,900}})"[^>]*href="[^"]*/dp/{esc}',
        rf'<a[^>]*href="[^"]*/dp/{esc}[^"]*"[^>]*aria-label="([^"]{{8,900}})"',
    ):
        mm = re.search(pat, snippet, re.I | re.DOTALL)
        if mm:
            t = _clean_listing_title(mm.group(1))
            if len(t) >= 8 and not t.lower().startswith("ir para"):
                return t
    span_patterns = (
        re.compile(r'<h2[^>]*>[\s\S]*?<span[^>]*>([^<]{8,900})</span>', re.I),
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
            t = _clean_listing_title(mm.group(1))
            if len(t) >= 8:
                return t
    return ""


def _parse_brl_money_token(raw: str) -> Optional[float]:
    """Fragmento tipo ``1.234,56`` ou ``89,90`` (formato BR em SERP Amazon)."""
    s = (raw or "").strip()
    s = re.sub(r"[^\d.,]", "", s)
    if not s or not re.search(r"\d", s):
        return None
    if "," in s:
        s = s.replace(".", "").replace(",", ".")
    else:
        s = s.replace(".", "")
    try:
        v = float(s)
    except ValueError:
        return None
    return v if v > 0 else None


def _price_brl_from_amazon_serp_snippet(snippet: str) -> Optional[float]:
    """Primeiro preço R$ plausível no cartão (a-offscreen, classes a-price*, texto)."""
    for m in re.finditer(
        r'class="[^"]*a-offscreen[^"]*"[^>]*>\s*R\$\s*([^<]+)',
        snippet,
        re.I,
    ):
        v = _parse_brl_money_token(m.group(1))
        if v and v < 1_000_000:
            return v
    m = re.search(
        r'class="[^"]*a-price-whole[^"]*"[^>]*>([\s\S]{0,40}?)</span>',
        snippet,
        re.I,
    )
    if m:
        whole = html_unescape(m.group(1))
        whole_d = re.sub(r"[^\d]", "", whole)
        frac_m = re.search(
            r'a-price-fraction[^>]*>([\s\S]{0,10}?)</span>',
            snippet[m.start() : m.start() + 800],
            re.I,
        )
        frac = "00"
        if frac_m:
            frac = re.sub(r"[^\d]", "", html_unescape(frac_m.group(1)))[:2] or "00"
        if whole_d:
            try:
                w = int(whole_d)
                f = int(frac.ljust(2, "0")[:2])
                return float(f"{w}.{f:02d}")
            except ValueError:
                pass
    for m in re.finditer(
        r"R\$\s*(\d{1,3}(?:\.\d{3})*,\d{2}|\d+,\d{2})",
        snippet,
        re.I,
    ):
        v = _parse_brl_money_token(m.group(1))
        if v and 0.01 <= v < 1_000_000:
            return v
    return None


def _snippet_for_asin(text: str, asin: str) -> str:
    a_low = asin.lower()
    idx = text.find(f'data-asin="{asin}"')
    if idx < 0:
        idx = text.find(f"data-asin='{asin}'")
    if idx < 0:
        idx = text.lower().find(f'data-asin="{a_low}"')
    if idx < 0:
        idx = text.lower().find(f"/dp/{a_low}")
    if idx < 0:
        idx = text.find(asin)
    if idx < 0:
        return text[: min(len(text), 12_000)]
    start = max(0, idx - 400)
    return text[start : idx + 9000]


def collect_amazon_br_candidates_from_html(html: str, *, limit: int) -> List[MarketplaceTrendCandidate]:
    """
    Extrai ASINs do HTML (atributo ``data-asin`` e links ``/dp/`` / ``/gp/product/``).

    Título: tenta texto do cartão (aria-label / spans); se falhar, mantém fallback estável
    ``Amazon.com.br {ASIN}`` para não quebrar a pipeline quando o markup muda.
    """
    text = html.replace("&amp;", "&")
    asins = _asins_in_document_order(html)
    out: List[MarketplaceTrendCandidate] = []
    for asin in asins:
        if len(out) >= limit:
            break
        snippet = _snippet_for_asin(text, asin)
        title = _title_from_serp_snippet(snippet, asin)
        if not title:
            title = f"Amazon.com.br {asin}"
        pl = _price_brl_from_amazon_serp_snippet(snippet)
        out.append(
            MarketplaceTrendCandidate(
                channel_id="amazon_com_br",
                listing_title=title[:500],
                listing_url=f"https://www.amazon.com.br/dp/{asin}",
                price_listing=pl,
                currency_listing="BRL",
                is_trending=True,
                raw_metadata={"asin": asin},
            )
        )
    return out
