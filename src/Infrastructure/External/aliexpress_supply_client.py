"""Cliente mínimo de cotação AliExpress / URL de fornecedor (SH-2).

Hoje: lê `price_usd` do cache Redis SH-4 (`quote_cache_*_for_product_url`).
Extensão futura: Dropshipping Open Platform / scraper com rate-limit e parsing.
"""

from __future__ import annotations

from typing import Any, Dict, Optional

from src.Infrastructure.sh_quote_cache import quote_cache_get_for_product_url


def get_listing_price_usd_from_quote_cache(product_url: str) -> Optional[float]:
    """Devolve preço USD em cache para a URL do anúncio, ou None."""
    url = (product_url or "").strip()
    if not url:
        return None
    data = quote_cache_get_for_product_url(url)
    if not isinstance(data, dict):
        return None
    p = data.get("price_usd")
    try:
        if p is None:
            return None
        v = float(p)
        return v if v > 0 else None
    except (TypeError, ValueError):
        return None


def quote_cache_snapshot_for_url(product_url: str) -> Dict[str, Any]:
    """Metadados para observabilidade (sem expor payload completo)."""
    url = (product_url or "").strip()
    price = get_listing_price_usd_from_quote_cache(url)
    return {
        "url_present": bool(url),
        "cache_hit": price is not None,
        "price_usd": price,
    }
