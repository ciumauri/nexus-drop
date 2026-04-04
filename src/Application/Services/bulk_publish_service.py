"""Publicação em lote de campanhas persistidas (reutilizável por FastAPI e Celery)."""

from __future__ import annotations

from concurrent.futures import ThreadPoolExecutor, as_completed
from typing import Any, Callable, Dict, List, Optional

from src.Application.Services.bulk_campaign_service import (
    BULK_MAX_ITEMS,
    bulk_parallel_max_workers,
    campaign_orm_to_publish_data,
    _persist_publications,
)
from src.Application.Services.listing_price_snapshot import (
    normalize_listing_prices_for_db,
)
from src.Application.UseCases.publish_campaign_usecase import PublishCampaignUseCase
from src.Infrastructure.External.supabase_activity_log import log_nexus_activity
from src.Infrastructure.Persistence.database import SessionLocal
from src.Infrastructure.Persistence.repositories import CampaignRepository


def _publish_one_campaign(
    user_id: str,
    campaign_id: int,
    target_markets: List[str],
    publish_usecase: PublishCampaignUseCase,
) -> Dict[str, Any]:
    db = SessionLocal()
    try:
        cr = CampaignRepository(db)
        row = cr.get_by_id_with_product(campaign_id=campaign_id, user_id=user_id)
        if row is None:
            return {
                "campaign_id": campaign_id,
                "success": False,
                "error": "Campanha não encontrada.",
                "marketplaces_attempted": 0,
                "marketplaces_ok": 0,
            }
        campaign, product = row
        try:
            pdata = campaign_orm_to_publish_data(campaign, product, target_markets)
            pub_results = publish_usecase.execute(pdata, user_id=user_id)
        except Exception as e:
            return {
                "campaign_id": campaign_id,
                "success": False,
                "error": str(e),
                "marketplaces_attempted": 0,
                "marketplaces_ok": 0,
            }
        attempted = len(pub_results)
        ok_n = sum(1 for r in pub_results if r.success)
        if attempted == 0:
            return {
                "campaign_id": campaign_id,
                "success": False,
                "error": "Nenhum marketplace configurado para os mercados pedidos.",
                "marketplaces_attempted": 0,
                "marketplaces_ok": 0,
            }
        try:
            _persist_publications(
                user_id,
                campaign_id,
                pub_results,
                listing_prices=normalize_listing_prices_for_db(pdata.prices),
            )
        except Exception:
            pass
        errs = [
            f"{r.marketplace}: {r.error or 'erro'}"
            for r in pub_results
            if not r.success
        ]
        err_msg = "; ".join(errs)[:500] if errs else None
        return {
            "campaign_id": campaign_id,
            "success": (ok_n == attempted),
            "error": err_msg,
            "marketplaces_attempted": attempted,
            "marketplaces_ok": ok_n,
        }
    finally:
        db.close()


def run_publish_bulk_for_user(
    user_id: str,
    campaign_ids: List[int],
    target_markets: List[str],
    publish_usecase: PublishCampaignUseCase,
    progress_callback: Optional[Callable[[int, int], None]] = None,
) -> Dict[str, Any]:
    ids = list(dict.fromkeys(campaign_ids))
    if len(ids) > BULK_MAX_ITEMS:
        raise ValueError(f"No máximo {BULK_MAX_ITEMS} campanhas por pedido.")

    workers = bulk_parallel_max_workers(len(ids))
    n = len(ids)
    if progress_callback:
        progress_callback(0, n)

    if workers <= 1:
        out: List[Dict[str, Any]] = []
        for i, cid in enumerate(ids):
            out.append(
                _publish_one_campaign(user_id, cid, target_markets, publish_usecase)
            )
            if progress_callback:
                progress_callback(i + 1, n)
    else:
        by_cid: Dict[int, Dict[str, Any]] = {}
        done = 0
        with ThreadPoolExecutor(max_workers=workers) as pool:
            fut_to_cid = {
                pool.submit(
                    _publish_one_campaign,
                    user_id,
                    cid,
                    target_markets,
                    publish_usecase,
                ): cid
                for cid in ids
            }
            for fut in as_completed(fut_to_cid):
                cid = fut_to_cid[fut]
                try:
                    by_cid[cid] = fut.result()
                except Exception as e:
                    by_cid[cid] = {
                        "campaign_id": cid,
                        "success": False,
                        "error": str(e),
                        "marketplaces_attempted": 0,
                        "marketplaces_ok": 0,
                    }
                done += 1
                if progress_callback:
                    progress_callback(done, n)
        out = [by_cid[cid] for cid in ids]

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
