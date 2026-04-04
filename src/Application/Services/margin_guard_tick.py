"""SH-1 — gancho MarginGuard no pulso horário (sem APIs de marketplace ainda)."""

from __future__ import annotations

import logging
from typing import Any, Dict

from src.Infrastructure.Config.runtime_settings import get_runtime_bool

logger = logging.getLogger(__name__)


def run_margin_guard_tick() -> Dict[str, Any]:
    """
    Invocado por `nexus.beat_tick`. Sem Redis ou com lock livre: regista stub.
    Com lock já detido por outro worker: devolve skipped.
    Opt-out: NEXUS_MARGIN_GUARD_DISABLED=1.
    """
    disabled = get_runtime_bool("NEXUS_MARGIN_GUARD_DISABLED", default=False)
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
        load_margin_watchlist_preview,
    )

    snapshot = load_margin_guard_db_snapshot()
    preview = load_margin_watchlist_preview(limit=15)
    n_eligible = snapshot.get("campaigns_eligible", 0)
    thin = int(preview.get("thin_margin_count") or 0)
    ev = int(preview.get("evaluated_with_price") or 0)
    logger.info(
        "margin_guard_tick: SH-1 — %s campanhas eligible, %s pubs OK; preview %s linhas, %s margem < limiar",
        n_eligible,
        snapshot.get("publications_success_count", 0),
        len(preview.get("rows") or []),
        thin,
    )

    from src.Application.Services.aliexpress_price_stub import (
        run_aliexpress_price_pipeline_stub,
    )
    from src.Application.Services.margin_guard_activity import (
        maybe_log_thin_margin_events,
    )
    from src.Application.Services.margin_policy_stub import (
        run_margin_policy_check_stub,
    )

    activity = maybe_log_thin_margin_events(preview)

    from src.Application.Services.margin_guard_published_heal import (
        run_published_margin_heal,
    )

    published_heal = run_published_margin_heal()

    return {
        "status": "stub",
        "pipeline": "SH-1",
        "campaigns_checked": n_eligible,
        "db_snapshot": snapshot,
        "margin_watchlist_preview": preview,
        "margin_activity": activity,
        "published_heal": published_heal,
        "message": "Snapshot + pré-visualização margem (custo vs prices.USD); republicação automática só com NEXUS_MARGIN_GUARD_AUTO_REPRICE.",
        "price_sources": {"aliexpress": run_aliexpress_price_pipeline_stub()},
        "margin_policy": run_margin_policy_check_stub(
            thin_margin_candidates=thin,
            pricing_rows_evaluated=ev,
        ),
    }
