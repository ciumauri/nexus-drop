"""SH-2: HTTP opt-in para extrair preco USD de paginas de fornecedor (best-effort).

AliExpress serve muito conteudo via JS: tenta padroes comuns no HTML bruto.
Desligado por defeito (NEXUS_SH_QUOTE_HTTP_ENABLED).
"""

from __future__ import annotations

import logging
import os
import re
from typing import Any, Dict, List, Optional
from urllib.parse import urlparse

import httpx

logger = logging.getLogger(__name__)

_DEFAULT_UA = (
    "Mozilla/5.0 (compatible; NexusDrop/1.0) "
    "AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36"
)


def _allowed_hosts() -> List[str]:
    raw = (os.getenv("NEXUS_SH_QUOTE_HTTP_ALLOW_HOSTS") or "").strip()
    if raw:
        return [h.strip().lower() for h in raw.split(",") if h.strip()]
    return [
        "aliexpress.com",
        "www.aliexpress.com",
        "m.aliexpress.com",
        "aliexpress.us",
        "www.aliexpress.us",
    ]


def url_allowed_for_fetch(url: str) -> bool:
    try:
        p = urlparse((url or "").strip())
        if p.scheme not in ("http", "https") or not p.netloc:
            return False
        host = p.netloc.split(":")[0].lower()
        for h in _allowed_hosts():
            if host == h or host.endswith("." + h):
                return True
    except Exception:
        return False
    return False


def extract_price_usd_from_html(html: str) -> Optional[float]:
    if not html or len(html) < 200:
        return None
    patterns = [
        r'"originalPrice"\s*:\s*\{\s*"value"\s*:\s*([0-9]+(?:\.[0-9]+)?)',
        r'"skuPriceVal"\s*:\s*"([0-9]+(?:\.[0-9]+)?)"',
        r'"actMinPrice"\s*:\s*"?([0-9]+(?:\.[0-9]+)?)"?',
        r'"formatedActivityPrice"\s*:\s*"[^"]*?([0-9]+(?:\.[0-9]+)?)',
        r'"price"\s*:\s*"([0-9]+(?:\.[0-9]+)?)"\s*,\s*"currency"',
        r'"@type"\s*:\s*"Offer"[^}]{0,400}?"price"\s*:\s*"([0-9]+(?:\.[0-9]+)?)"',
        r'"@type"\s*:\s*"Product"[^}]{0,1200}?"price"\s*:\s*"([0-9]+(?:\.[0-9]+)?)"',
    ]
    for pat in patterns:
        m = re.search(pat, html, re.IGNORECASE | re.DOTALL)
        if m:
            try:
                v = float(m.group(1))
                if 0.01 <= v <= 500_000:
                    return round(v, 4)
            except (ValueError, IndexError):
                continue
    return None


def fetch_listing_html(url: str, *, timeout_sec: float) -> Optional[str]:
    if not url_allowed_for_fetch(url):
        logger.info("sh_quote_http: URL nao permitida — %s", url[:80])
        return None
    ua = (os.getenv("NEXUS_SH_QUOTE_HTTP_USER_AGENT") or _DEFAULT_UA).strip() or _DEFAULT_UA
    try:
        with httpx.Client(timeout=timeout_sec, follow_redirects=True) as client:
            r = client.get(url, headers={"User-Agent": ua, "Accept-Language": "en-US,en;q=0.9"})
        if r.status_code != 200:
            logger.debug("sh_quote_http: HTTP %s para %s", r.status_code, url[:60])
            return None
        return r.text
    except httpx.HTTPError as e:
        logger.debug("sh_quote_http: pedido falhou %s: %s", url[:60], e)
        return None


def fetch_price_usd_for_url(url: str) -> Dict[str, Any]:
    if not (os.getenv("NEXUS_SH_QUOTE_HTTP_ENABLED", "").strip().lower() in ("1", "true", "yes")):
        return {"ok": False, "reason": "http_disabled"}
    t_raw = (os.getenv("NEXUS_SH_QUOTE_HTTP_TIMEOUT_SEC") or "12").strip()
    try:
        timeout = max(3.0, min(45.0, float(t_raw)))
    except ValueError:
        timeout = 12.0
    html = fetch_listing_html(url, timeout_sec=timeout)
    if not html:
        return {"ok": False, "reason": "no_html"}
    price = extract_price_usd_from_html(html)
    if price is None:
        return {"ok": False, "reason": "no_price_in_html", "html_len": len(html)}
    return {"ok": True, "price_usd": price, "html_len": len(html)}
