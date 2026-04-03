"""Gancho AM-3 — descoberta Shopee (placeholder).

Sem chamadas de rede: extensão futura para Open Platform / listas por região;
persistência alinhada a AM-2 (`MinedProductDraft` + `products`).
"""

from __future__ import annotations

import logging
import os
from typing import Any, Dict

from src.Application.Services.mining_stub_persist import try_persist_stub_mined_product

logger = logging.getLogger(__name__)


def run_shopee_mining_scan_stub() -> Dict[str, Any]:
    """Invocado pelo worker Celery (`nexus.mining_shopee_tick`)."""
    region = (os.getenv("NEXUS_MINING_SHOPEE_REGION") or "BR").strip().upper()
    logger.info(
        "shopee_mining_scan_stub: ingest desativado — definir pipeline AM-3 (API/região %s)",
        region,
    )
    out: Dict[str, Any] = {
        "status": "stub",
        "pipeline": "AM-3",
        "target_region": region,
        "items_queued": 0,
        "message": "Placeholder: nenhum SKU processado.",
    }
    out.update(
        try_persist_stub_mined_product(
            source="shopee_stub",
            name=f"[stub AM-3] Oportunidade demo Shopee ({region})",
            external_url=f"https://stub.nexus-drop.invalid/shopee/{region.lower()}",
        )
    )
    return out
