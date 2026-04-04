"""
Orquestrador multi-canal: percorre todos os `MarketplaceSpyProvider` habilitados.

Novos marketplaces: implementar `MarketplaceSpyProvider`, `register_marketplace_spy_provider(...)`.
Nenhuma alteração obrigatória neste ficheiro nem no task Celery.
"""

from __future__ import annotations

import logging
import os
from typing import Any, Dict, List

from src.Application.Schemas.reverse_mining import MarketplaceTrendCandidate
from src.Application.Services.mining_stub_persist import try_persist_stub_mined_product
from src.Application.Services.marketplace_spy.registry import iter_enabled_marketplace_spies

logger = logging.getLogger(__name__)


def _max_stub_persists_per_tick() -> int:
    raw = (os.getenv("NEXUS_MARKETPLACE_SPY_MAX_STUB_PERSISTS_PER_TICK") or "1").strip()
    try:
        n = int(raw)
        return max(0, min(50, n))
    except ValueError:
        return 1


def run_marketplace_spy_tick() -> Dict[str, Any]:
    """
    Worker único para “radar de demanda” em N marketplaces.

    Retorno agregado para logs / futuro activity_log; persistência stub opcional (demo).
    """
    per_channel: Dict[str, Any] = {}
    merged: List[MarketplaceTrendCandidate] = []

    for provider in iter_enabled_marketplace_spies():
        pid = provider.provider_id
        try:
            cands = provider.collect_candidates()
        except Exception as e:
            logger.exception("marketplace_spy: falha no provider %s", pid)
            per_channel[pid] = {"error": str(e)[:500], "display_name": provider.display_name}
            continue
        per_channel[pid] = {
            "display_name": provider.display_name,
            "count": len(cands),
        }
        merged.extend(cands)

    persist_cap = _max_stub_persists_per_tick()
    persisted = 0
    persist_results: List[Dict[str, Any]] = []
    for c in merged[:persist_cap] if persist_cap else []:
        # Um produto demo por canal aceite (dedup separado por `source` em mining_stub_persist)
        name = f"[spy:{c.channel_id}] {c.listing_title[:200]}"
        pr = try_persist_stub_mined_product(
            source=f"spy_stub_{c.channel_id}",
            name=name,
            external_url=c.listing_url or f"https://stub.nexus-drop.invalid/{c.channel_id}",
            cost_usd=float(os.getenv("NEXUS_SPY_STUB_COST_USD") or "9.99"),
        )
        persist_results.append({"channel_id": c.channel_id, **pr})
        persisted += 1

    return {
        "status": "ok",
        "strategy": "multi_marketplace_spy",
        "channels": per_channel,
        "candidates_total": len(merged),
        "stub_persist_attempted": persisted,
        "stub_persist_details": persist_results,
    }
