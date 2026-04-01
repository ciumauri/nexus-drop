"""Publicação em lote de campanhas persistidas (reutilizável por FastAPI e Celery)."""

from __future__ import annotations

from typing import Any, Dict, List

from src.Application.Services.bulk_campaign_service import (
    BULK_MAX_ITEMS,
    campaign_orm_to_publish_data,
    _persist_publications,
)
from src.Application.UseCases.publish_campaign_usecase import PublishCampaignUseCase
from src.Infrastructure.External.supabase_activity_log import log_nexus_activity
from src.Infrastructure.Persistence.database import SessionLocal
from src.Infrastructure.Persistence.repositories import CampaignRepository


def run_publish_bulk_for_user(
    user_id: str,
    campaign_ids: List[int],
    target_markets: List[str],
    publish_usecase: PublishCampaignUseCase,
) -> Dict[str, Any]:
    ids = list(dict.fromkeys(campaign_ids))
    if len(ids) > BULK_MAX_ITEMS:
        raise ValueError(f"No máximo {BULK_MAX_ITEMS} campanhas por pedido.")

    out: List[Dict[str, Any]] = []
    db = SessionLocal()
    try:
        cr = CampaignRepository(db)
        for cid in ids:
            row = cr.get_by_id_with_product(campaign_id=cid, user_id=user_id)
            if row is None:
                out.append(
                    {
                        "campaign_id": cid,
                        "success": False,
                        "error": "Campanha não encontrada.",
                        "marketplaces_attempted": 0,
                        "marketplaces_ok": 0,
                    }
                )
                continue
            campaign, product = row
            try:
                pdata = campaign_orm_to_publish_data(
                    campaign, product, target_markets
                )
                pub_results = publish_usecase.execute(pdata)
            except Exception as e:
                out.append(
                    {
                        "campaign_id": cid,
                        "success": False,
                        "error": str(e),
                        "marketplaces_attempted": 0,
                        "marketplaces_ok": 0,
                    }
                )
                continue
            attempted = len(pub_results)
            ok_n = sum(1 for r in pub_results if r.success)
            if attempted == 0:
                out.append(
                    {
                        "campaign_id": cid,
                        "success": False,
                        "error": "Nenhum marketplace configurado para os mercados pedidos.",
                        "marketplaces_attempted": 0,
                        "marketplaces_ok": 0,
                    }
                )
                continue
            try:
                _persist_publications(user_id, cid, pub_results)
            except Exception:
                pass
            errs = [
                f"{r.marketplace}: {r.error or 'erro'}"
                for r in pub_results
                if not r.success
            ]
            err_msg = "; ".join(errs)[:500] if errs else None
            out.append(
                {
                    "campaign_id": cid,
                    "success": (ok_n == attempted),
                    "error": err_msg,
                    "marketplaces_attempted": attempted,
                    "marketplaces_ok": ok_n,
                }
            )
    finally:
        db.close()

    ok_count = sum(1 for r in out if r["success"])
    failed = [r for r in out if not r["success"]]
    log_nexus_activity(
        user_id,
        f"Publicação em lote: {ok_count}/{len(out)} campanhas OK",
        "success" if ok_count == len(out) and out else "warning",
        {
            "source": "campaign/publish/bulk",
            "total": len(out),
            "ok_count": ok_count,
            "failed": [
                {"campaign_id": r["campaign_id"], "error": (r.get("error") or "")[:300]}
                for r in failed[:25]
            ],
        },
    )
    return {"results": out, "total": len(out), "ok": ok_count}
