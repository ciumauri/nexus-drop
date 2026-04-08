"""Gancho AM-2 — descoberta AliExpress (placeholder).

Sem chamadas de rede: ponto de extensão para listas/API quando licença e rate limits
estiverem definidos; persistência futura via `MinedProductDraft` + repositório `products`.
"""

from __future__ import annotations

import logging
from typing import Any, Dict, Optional

from src.Application.Services.mining_stub_persist import try_persist_stub_mined_product
from src.Infrastructure.Config.runtime_settings import (
    get_runtime_bool,
    get_runtime_float,
    get_runtime_str,
)

logger = logging.getLogger(__name__)

# Até existir pipeline AM-2 com SKU real, o stub aponta para o site oficial (URL real, não .invalid).
_DEFAULT_AM2_STUB_LISTING_URL = "https://www.aliexpress.com/"


def _am2_stub_external_url() -> str:
    raw = get_runtime_str("NEXUS_AM2_STUB_LISTING_URL", "").strip()
    if raw.startswith("http") and "stub.nexus-drop.invalid" not in raw.lower():
        return raw[:2048]
    return _DEFAULT_AM2_STUB_LISTING_URL


def run_aliexpress_mining_scan_stub(requester_user_id: Optional[str] = None) -> Dict[str, Any]:
    """Invocado pelo worker Celery (`nexus.mining_aliexpress_tick`) ou execute-sync admin."""
    logger.info(
        "aliexpress_mining_scan_stub: ingest desativado — definir pipeline AM-2 (API/scraper)"
    )
    listing = _am2_stub_external_url()
    persist_demo = get_runtime_bool("NEXUS_AM2_STUB_PERSIST", default=False)
    base_msg = (
        "AM-2 ainda sem extração de SKU no código. Por defeito não se grava produto na vitrine; "
        "define NEXUS_AM2_STUB_PERSIST=true (env ou admin) para inserir uma linha demo com "
        f"NEXUS_AM2_STUB_LISTING_URL ou, se vazio, {_DEFAULT_AM2_STUB_LISTING_URL}."
    )
    out: Dict[str, Any] = {
        "status": "stub",
        "pipeline": "AM-2",
        "items_queued": 0,
        "message": base_msg,
    }
    if not persist_demo:
        out.update(
            {
                "mining_persist": "skipped",
                "stub_persist": "skipped",
                "stub_persist_reason": "am2_stub_persist_off",
                "mining_persist_hint": (
                    "Defina NEXUS_AM2_STUB_PERSIST=true para voltar ao comportamento demo (1 produto por tick, "
                    "respeitando dedup), ou NEXUS_MINING_ALIEXPRESS_DISABLED=true para saltar o job."
                ),
            }
        )
        return out

    stub_cost = get_runtime_float("NEXUS_AM2_STUB_COST_USD", 0.0)
    if stub_cost <= 0:
        out["message"] = (
            base_msg
            + " Com persistência ligada, define NEXUS_AM2_STUB_COST_USD > 0 (custo fornecedor USD da linha demo)."
        )
        out.update(
            {
                "mining_persist": "skipped",
                "stub_persist": "skipped",
                "stub_persist_reason": "am2_stub_cost_missing",
                "mining_persist_hint": (
                    "NEXUS_AM2_STUB_COST_USD deve ser > 0 para gravar produto demo (custo AliExpress em USD)."
                ),
            }
        )
        return out

    out["message"] = (
        "AM-2 em modo demo: grava um produto stub por execução (dedup por URL). "
        f"URL: {listing[:120]}{'…' if len(listing) > 120 else ''}"
    )
    out.update(
        try_persist_stub_mined_product(
            source="aliexpress_stub",
            name="[AM-2 demo] AliExpress — marketplace (SKU quando pipeline estiver ativo)",
            external_url=listing,
            cost_usd=stub_cost,
            requester_user_id=requester_user_id,
            is_trending=True,
        )
    )
    return out
