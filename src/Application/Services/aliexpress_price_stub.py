"""SH-2 — cotação AliExpress (placeholder até API/scraper com CAPTCHA/rate limits)."""

from __future__ import annotations

import logging
from typing import Any, Dict

from src.Infrastructure.sh_quote_cache import (
    quote_cache_get_for_product_url,
    quote_cache_key_for_url,
    quote_cache_redis_ok,
)

logger = logging.getLogger(__name__)

# URL canónica do stub até existir fila por produto; SH-2 real usará URLs reais.
_STUB_SOURCE_URL = "https://stub.nexus-drop.invalid/aliexpress/pipeline"


def run_aliexpress_price_pipeline_stub() -> Dict[str, Any]:
    """
    Ponto de extensão para preço por URL/SKU (SH-2). Invocado pelo pulso MarginGuard (SH-1)
    quando o lock Redis é adquirido. Consulta cache SH-4 se existir entrada (ex. após fetch futuro).
    """
    cache_key = quote_cache_key_for_url(_STUB_SOURCE_URL)
    cached = quote_cache_get_for_product_url(_STUB_SOURCE_URL)
    redis_ok = quote_cache_redis_ok()

    logger.info(
        "aliexpress_price_stub: SH-2 sem HTTP — Redis quote layer=%s hit=%s",
        "ok" if redis_ok else "absent",
        cached is not None,
    )

    out: Dict[str, Any] = {
        "status": "stub",
        "pipeline": "SH-2",
        "price_usd": None,
        "currency": None,
        "message": "Placeholder: nenhum preço obtido (sem scraper/API).",
        "quote_cache_redis": redis_ok,
        "quote_cache_hit": cached is not None,
        "quote_cache_key_hint": cache_key[-16:],
    }
    if cached and isinstance(cached.get("price_usd"), (int, float)):
        out["price_usd"] = float(cached["price_usd"])
        out["currency"] = cached.get("currency")
        out["message"] = "Valor servido do cache Redis (SH-4)."
    return out
