"""Gancho AM-2 — descoberta AliExpress (placeholder).

Sem chamadas de rede: ponto de extensão para listas/API quando licença e rate limits
estiverem definidos; persistência futura via `MinedProductDraft` + repositório `products`.
"""

from __future__ import annotations

import logging
from typing import Any, Dict

from src.Application.Services.mining_stub_persist import try_persist_stub_mined_product

logger = logging.getLogger(__name__)


def run_aliexpress_mining_scan_stub() -> Dict[str, Any]:
    """Invocado pelo worker Celery (`nexus.mining_aliexpress_tick`)."""
    logger.info(
        "aliexpress_mining_scan_stub: ingest desativado — definir pipeline AM-2 (API/scraper)"
    )
    out: Dict[str, Any] = {
        "status": "stub",
        "pipeline": "AM-2",
        "items_queued": 0,
        "message": "Placeholder: nenhum SKU processado.",
    }
    out.update(
        try_persist_stub_mined_product(
            source="aliexpress_stub",
            name="[stub AM-2] Oportunidade demo AliExpress",
            external_url="https://stub.nexus-drop.invalid/aliexpress/sample",
        )
    )
    return out
