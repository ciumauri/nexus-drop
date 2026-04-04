"""SH-2 — preencher `sh_quote_cache` a partir de URLs de produtos em campanhas publicadas."""

from __future__ import annotations

import logging
import os
from typing import Any, Dict, List, Set

from sqlalchemy import or_

from src.Infrastructure.Persistence.database import SessionLocal
from src.Infrastructure.Persistence.models import Campaign, Product
from src.Infrastructure.sh_quote_cache import (
    quote_cache_get_for_product_url,
    quote_cache_set_for_product_url,
)
from src.Infrastructure.sh_quote_http_fetch import (
    fetch_price_usd_for_url,
    url_allowed_for_fetch,
)

logger = logging.getLogger(__name__)


def quote_refresh_enabled() -> bool:
    return (os.getenv("NEXUS_SH_QUOTE_REFRESH_ENABLED", "").strip().lower() in ("1", "true", "yes"))


def quote_refresh_max_urls() -> int:
    raw = (os.getenv("NEXUS_SH_QUOTE_REFRESH_MAX_URLS") or "12").strip()
    try:
        return max(1, min(80, int(raw)))
    except ValueError:
        return 12


def _supplier_url(product: Product) -> str:
    return (product.external_url or "").strip() or (product.aliexpress_url or "").strip()


def collect_urls_for_published_products(*, limit: int) -> List[str]:
    db = None
    seen: Set[str] = set()
    ordered: List[str] = []
    try:
        db = SessionLocal()
        q = (
            db.query(Product)
            .join(Campaign, Campaign.product_id == Product.id)
            .filter(Campaign.status == "published")
            .filter(
                or_(
                    Product.aliexpress_url.isnot(None),
                    Product.external_url.isnot(None),
                )
            )
            .order_by(Campaign.id.desc())
        )
        for prod in q.limit(limit * 4).all():
            u = _supplier_url(prod)
            if not u or u in seen:
                continue
            seen.add(u)
            ordered.append(u)
            if len(ordered) >= limit:
                break
        return ordered
    except Exception as e:
        logger.warning("sh_quote_refresh: query falhou: %s", e)
        return []
    finally:
        if db is not None:
            db.close()


def run_sh_quote_refresh_tick() -> Dict[str, Any]:
    """
    Para cada URL (até limite), se não houver cache com `price_usd`, tenta HTTP (se habilitado)
    e grava SH-4.
    """
    if not quote_refresh_enabled():
        return {"enabled": False}

    lim = quote_refresh_max_urls()
    urls = collect_urls_for_published_products(limit=lim)
    attempted = 0
    cache_writes = 0
    skipped_cached = 0
    skipped_fetch_fail = 0
    skipped_host = 0
    details: List[Dict[str, Any]] = []

    for url in urls:
        if not url_allowed_for_fetch(url):
            skipped_host += 1
            continue
        cached = quote_cache_get_for_product_url(url)
        if isinstance(cached, dict) and isinstance(cached.get("price_usd"), (int, float)):
            skipped_cached += 1
            continue
        attempted += 1
        out = fetch_price_usd_for_url(url)
        if not out.get("ok"):
            skipped_fetch_fail += 1
            details.append({"url_hint": url[-48:], **{k: out[k] for k in out if k != "ok"}})
            continue
        price = float(out["price_usd"])
        ok = quote_cache_set_for_product_url(
            url,
            {
                "price_usd": price,
                "currency": "USD",
                "source": "sh_quote_http_fetch",
            },
        )
        if ok:
            cache_writes += 1
        details.append({"url_hint": url[-48:], "cached": ok, "price_usd": price})

    return {
        "enabled": True,
        "urls_considered": len(urls),
        "skipped_already_cached": skipped_cached,
        "fetch_attempted": attempted,
        "cache_writes": cache_writes,
        "fetch_failed": skipped_fetch_fail,
        "skipped_host_not_allowed": skipped_host,
        "details": details[:25],
    }
