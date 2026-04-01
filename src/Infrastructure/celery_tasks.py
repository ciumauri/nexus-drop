"""Tarefas Celery: bulk de campanhas e publicação em lote."""

from __future__ import annotations

from typing import Any, Dict, List

from src.Application.Services.bulk_campaign_service import run_bulk_for_products
from src.Application.Services.bulk_publish_service import run_publish_bulk_for_user
from src.Infrastructure.celery_app import app as celery_app
from src.nexus_runtime import get_orchestrator, get_publish_usecase


@celery_app.task(bind=True, name="nexus.campaign_bulk")
def campaign_bulk_task(
    self,
    user_id: str,
    product_ids: List[int],
    target_markets: List[str],
    publish: bool,
) -> Dict[str, Any]:
    orch = get_orchestrator()
    pub = get_publish_usecase()
    summary = run_bulk_for_products(
        user_id=user_id,
        product_ids=product_ids,
        target_markets=target_markets,
        publish=publish,
        orchestrator=orch,
        publish_usecase=pub,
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


@celery_app.task(bind=True, name="nexus.publish_bulk")
def publish_bulk_task(
    self,
    user_id: str,
    campaign_ids: List[int],
    target_markets: List[str],
) -> Dict[str, Any]:
    pub = get_publish_usecase()
    return run_publish_bulk_for_user(
        user_id=user_id,
        campaign_ids=campaign_ids,
        target_markets=target_markets,
        publish_usecase=pub,
    )
