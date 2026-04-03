"""Gancho AM-2 — descoberta AliExpress (placeholder).

Sem chamadas de rede: ponto de extensão para listas/API quando licença e rate limits
estiverem definidos; persistência futura via `MinedProductDraft` + repositório `products`.
"""

from __future__ import annotations

import logging
from typing import Any, Dict

logger = logging.getLogger(__name__)


def run_aliexpress_mining_scan_stub() -> Dict[str, Any]:
    """Invocado pelo worker Celery (`nexus.mining_aliexpress_tick`)."""
    logger.info(
        "aliexpress_mining_scan_stub: ingest desativado — definir pipeline AM-2 (API/scraper)"
    )
    return {
        "status": "stub",
        "pipeline": "AM-2",
        "items_queued": 0,
        "message": "Placeholder: nenhum SKU processado.",
    }
