"""SH-2 — cotação AliExpress (placeholder até API/scraper com CAPTCHA/rate limits)."""

from __future__ import annotations

import logging
from typing import Any, Dict

logger = logging.getLogger(__name__)


def run_aliexpress_price_pipeline_stub() -> Dict[str, Any]:
    """
    Ponto de extensão para preço por URL/SKU (SH-2). Invocado pelo pulso MarginGuard (SH-1)
    quando o lock Redis é adquirido.
    """
    logger.info("aliexpress_price_stub: SH-2 sem HTTP — definir fetch + cache Redis (SH-4)")
    return {
        "status": "stub",
        "pipeline": "SH-2",
        "price_usd": None,
        "currency": None,
        "message": "Placeholder: nenhum preço obtido (sem scraper/API).",
    }
