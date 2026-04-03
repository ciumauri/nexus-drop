"""SH-1 — gancho MarginGuard no pulso horário (sem APIs de marketplace ainda)."""

from __future__ import annotations

import logging
import os
from typing import Any, Dict

logger = logging.getLogger(__name__)


def run_margin_guard_tick() -> Dict[str, Any]:
    """
    Invocado por `nexus.beat_tick`. Sem Redis ou com lock livre: regista stub.
    Com lock já detido por outro worker: devolve skipped.
    Opt-out: NEXUS_MARGIN_GUARD_DISABLED=1.
    """
    disabled = os.getenv("NEXUS_MARGIN_GUARD_DISABLED", "").strip().lower() in (
        "1",
        "true",
        "yes",
    )
    if disabled:
        return {
            "status": "disabled",
            "pipeline": "SH-1",
            "campaigns_checked": 0,
        }

    from src.Infrastructure.sh_margin_lock import try_acquire_sh_margin_tick_lock

    acquired, _token = try_acquire_sh_margin_tick_lock()
    if not acquired:
        logger.info("margin_guard_tick: lock ativo — outro worker já correu o pulso SH.")
        return {
            "status": "skipped",
            "reason": "lock_held",
            "pipeline": "SH-1",
            "campaigns_checked": 0,
        }

    from src.Application.Services.margin_guard_snapshot import (
        load_margin_guard_db_snapshot,
    )

    snapshot = load_margin_guard_db_snapshot()
    n_eligible = snapshot.get("campaigns_eligible", 0)
    logger.info(
        "margin_guard_tick: stub SH-1 — %s campanhas ready/published, %s publicações OK (sem análise de margem)",
        n_eligible,
        snapshot.get("publications_success_count", 0),
    )

    from src.Application.Services.aliexpress_price_stub import (
        run_aliexpress_price_pipeline_stub,
    )
    from src.Application.Services.margin_policy_stub import (
        run_margin_policy_check_stub,
    )

    return {
        "status": "stub",
        "pipeline": "SH-1",
        "campaigns_checked": n_eligible,
        "db_snapshot": snapshot,
        "message": "Placeholder: contagens DB apenas; análise de margem/custo pendente.",
        "price_sources": {"aliexpress": run_aliexpress_price_pipeline_stub()},
        "margin_policy": run_margin_policy_check_stub(),
    }
