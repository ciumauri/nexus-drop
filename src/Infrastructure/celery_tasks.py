"""Tarefas Celery: bulk, publicação em lote e geração de imagens (DALL·E)."""

from __future__ import annotations

import logging
import os
from typing import Any, Dict, List, Optional

from src.Application.Services.aliexpress_mining_stub import run_aliexpress_mining_scan_stub
from src.Application.Services.margin_guard_activity import (
    maybe_log_sh_user_snapshot_stored,
)
from src.Application.Services.margin_guard_tick import run_margin_guard_tick
from src.Application.Services.sh_quote_refresh import run_sh_quote_refresh_tick
from src.Application.Services.shopee_mining_stub import run_shopee_mining_scan_stub
from src.Application.Services.bulk_campaign_service import run_bulk_for_products
from src.Application.Services.bulk_publish_service import run_publish_bulk_for_user
from src.Application.Services.campaign_images_job import run_campaign_images_job
from src.Infrastructure.Config.runtime_settings import get_runtime_bool
from src.Infrastructure.celery_app import app as celery_app
from src.Infrastructure.sh_user_margin_snapshot import (
    store_user_margin_snapshots_from_tick,
)
from src.nexus_runtime import get_orchestrator, get_publish_usecase

_log = logging.getLogger(__name__)


def _sec(env_name: str, default: str) -> int:
    return int(os.getenv(env_name, default))


@celery_app.task(
    bind=True,
    name="nexus.campaign_bulk",
    soft_time_limit=_sec("NEXUS_CELERY_CAMPAIGN_BULK_SOFT_LIMIT", "3600"),
    time_limit=_sec("NEXUS_CELERY_CAMPAIGN_BULK_TIME_LIMIT", "3900"),
)
def campaign_bulk_task(
    self,
    user_id: str,
    product_ids: List[int],
    target_markets: List[str],
    publish: bool,
) -> Dict[str, Any]:
    orch = get_orchestrator()
    pub = get_publish_usecase()

    def report(done: int, total: int) -> None:
        if total <= 0:
            return
        pct = min(99, int(100 * done / total))
        self.update_state(
            state="PROGRESS",
            meta={"current": done, "total": total, "progress": pct},
        )

    summary = run_bulk_for_products(
        user_id=user_id,
        product_ids=product_ids,
        target_markets=target_markets,
        publish=publish,
        orchestrator=orch,
        publish_usecase=pub,
        progress_callback=report,
    )
    return {
        "results": [
            {
                "product_id": r.product_id,
                "campaign_id": r.campaign_id,
                "success": r.success,
                "error": r.error,
                "published": r.published,
            }
            for r in summary.results
        ],
        "total": len(summary.results),
        "ok": summary.ok_count,
    }


@celery_app.task(
    bind=True,
    name="nexus.publish_bulk",
    soft_time_limit=_sec("NEXUS_CELERY_PUBLISH_BULK_SOFT_LIMIT", "1200"),
    time_limit=_sec("NEXUS_CELERY_PUBLISH_BULK_TIME_LIMIT", "1500"),
)
def publish_bulk_task(
    self,
    user_id: str,
    campaign_ids: List[int],
    target_markets: List[str],
) -> Dict[str, Any]:
    pub = get_publish_usecase()

    def report(done: int, total: int) -> None:
        if total <= 0:
            return
        pct = min(99, int(100 * done / total))
        self.update_state(
            state="PROGRESS",
            meta={"current": done, "total": total, "progress": pct},
        )

    return run_publish_bulk_for_user(
        user_id=user_id,
        campaign_ids=campaign_ids,
        target_markets=target_markets,
        publish_usecase=pub,
        progress_callback=report,
    )


@celery_app.task(
    bind=True,
    name="nexus.campaign_images",
    soft_time_limit=_sec("NEXUS_CELERY_CAMPAIGN_IMAGES_SOFT_LIMIT", "900"),
    time_limit=_sec("NEXUS_CELERY_CAMPAIGN_IMAGES_TIME_LIMIT", "1200"),
)
def campaign_images_task(
    self,
    user_id: str,
    campaign_id: int,
    sins: Optional[List[str]] = None,
) -> Dict[str, Any]:
    """IMG-1 async: DALL·E + Storage + merge em `generated_images`."""

    def report(done: int, total: int) -> None:
        if total <= 0:
            return
        pct = min(99, int(100 * done / total))
        self.update_state(
            state="PROGRESS",
            meta={"current": done, "total": total, "progress": pct},
        )

    res = run_campaign_images_job(
        user_id=user_id,
        campaign_id=campaign_id,
        sins=sins,
        require_openai=True,
        progress_callback=report,
    )
    if not res.get("success"):
        code = res.get("code") or "error"
        detail = res.get("detail")
        msg = f"{code}"
        if detail:
            msg = f"{code}: {detail}"
        raise RuntimeError(msg[:4000])
    return res


@celery_app.task(name="nexus.beat_tick")
def beat_tick() -> Dict[str, Any]:
    """Pulso agendado (Celery Beat); inclui stub SH-1 (MarginGuard) + lock Redis SH-4."""
    _log.info("nexus.beat_tick")
    margin = run_margin_guard_tick()
    snap_summaries = store_user_margin_snapshots_from_tick(margin)
    snap_act = maybe_log_sh_user_snapshot_stored(snap_summaries)
    return {
        "ok": True,
        "task": "nexus.beat_tick",
        "margin_guard": margin,
        "user_margin_snapshot": snap_summaries,
        "margin_snapshot_activity": snap_act,
    }


@celery_app.task(name="nexus.mining_aliexpress_tick")
def mining_aliexpress_tick() -> Dict[str, Any]:
    """AM-2: scan AliExpress (stub até haver API/scraper e persistência)."""
    if get_runtime_bool("NEXUS_MINING_ALIEXPRESS_DISABLED", default=False):
        return {"ok": True, "task": "nexus.mining_aliexpress_tick", "skipped": True, "reason": "disabled"}
    return run_aliexpress_mining_scan_stub()


@celery_app.task(name="nexus.mining_shopee_tick")
def mining_shopee_tick() -> Dict[str, Any]:
    """AM-3: radar multi-marketplace (registry `marketplace_spy`; nome da task mantido por compat)."""
    if get_runtime_bool("NEXUS_MINING_SHOPEE_DISABLED", default=False):
        return {"ok": True, "task": "nexus.mining_shopee_tick", "skipped": True, "reason": "disabled"}
    return run_shopee_mining_scan_stub()


@celery_app.task(name="nexus.mining_marketplace_spy_tick")
def mining_marketplace_spy_tick(spy_channel_ids: Optional[List[str]] = None) -> Dict[str, Any]:
    """AM-3 explícito: mesmo orquestrador que o beat `nexus.mining_shopee_tick`."""
    if get_runtime_bool("NEXUS_MINING_SHOPEE_DISABLED", default=False):
        return {
            "ok": True,
            "task": "nexus.mining_marketplace_spy_tick",
            "skipped": True,
            "reason": "disabled",
        }
    from src.Application.Services.marketplace_spy.service import run_marketplace_spy_tick

    return run_marketplace_spy_tick(spy_channel_ids=spy_channel_ids)


@celery_app.task(name="nexus.sh_quote_refresh_tick")
def sh_quote_refresh_tick() -> Dict[str, Any]:
    """SH-2: preencher Redis quote cache (HTTP opt-in) para URLs de campanhas publicadas."""
    enabled = get_runtime_bool("NEXUS_SH_QUOTE_REFRESH_ENABLED", default=False)
    disabled = get_runtime_bool("NEXUS_SH_QUOTE_REFRESH_DISABLED", default=False)
    if not enabled or disabled:
        return {
            "ok": True,
            "task": "nexus.sh_quote_refresh_tick",
            "skipped": True,
            "reason": "disabled_or_not_enabled",
        }
    _log.info("nexus.sh_quote_refresh_tick")
    return run_sh_quote_refresh_tick()
