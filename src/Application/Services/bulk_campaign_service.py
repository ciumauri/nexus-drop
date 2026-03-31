"""Processamento em lote: gerar campanha por produto existente e publicar opcionalmente."""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, Dict, List, Optional

from src.Application.UseCases.publish_campaign_usecase import (
    CampaignData,
    PublishCampaignUseCase,
)
from src.Application.Services.nexus_orchestrator import NexusOrchestrator
from src.Infrastructure.External.supabase_activity_log import log_nexus_activity
from src.Infrastructure.Persistence.models import Campaign, Product


BULK_MAX_ITEMS = 30
_PLACEHOLDER_IMAGE = "https://placehold.co/600x600/png?text=Nexus+Drop"


@dataclass
class BulkItemResult:
    product_id: int
    campaign_id: Optional[int] = None
    success: bool = False
    error: Optional[str] = None
    published: Optional[int] = None


@dataclass
class BulkRunSummary:
    results: List[BulkItemResult] = field(default_factory=list)

    @property
    def ok_count(self) -> int:
        return sum(1 for r in self.results if r.success)


def _extract_campaign_id(strategy: Any) -> Optional[int]:
    if not isinstance(strategy, dict):
        return None
    ca = strategy.get("cognitive_arbitrage")
    if not isinstance(ca, dict):
        return None
    cid = ca.get("campaign_id")
    return int(cid) if isinstance(cid, int) else None


def campaign_orm_to_publish_data(
    campaign: Campaign,
    product: Product,
    target_markets: List[str],
) -> CampaignData:
    """Monta `CampaignData` a partir de linhas persistidas (campaign + product)."""
    cdict: Dict[str, Any] = {
        "product": {
            "name": product.name,
            "cost_usd": product.cost_usd,
            "prices": product.prices or {},
            "aliexpress_url": product.aliexpress_url,
        },
        "copies": campaign.copies or {},
    }
    return _campaign_dict_to_publish_data(cdict, target_markets)


def _campaign_dict_to_publish_data(
    campaign: Dict[str, Any],
    target_markets: List[str],
) -> CampaignData:
    product = campaign["product"]
    copies_raw = campaign.get("copies") or {}
    normalized: Dict[str, Dict[str, str]] = {}
    for k, v in copies_raw.items():
        if isinstance(v, dict):
            normalized[str(k)] = {str(kk): str(vv) for kk, vv in v.items()}  # type: ignore[misc]
        else:
            normalized[str(k)] = {
                "headline_mobile": str(v),
                "body_text": "",
                "cta_text": "Comprar",
            }
    prices = product.get("prices") or {}
    if not isinstance(prices, dict) or not prices:
        c = float(product.get("cost_usd") or 0)
        prices = {"USD": c, "BRL": c * 5.5, "EUR": c * 0.92}
    images: List[str] = []
    u = product.get("aliexpress_url")
    if isinstance(u, str) and u.startswith("http"):
        images = [u]
    if not images:
        images = [_PLACEHOLDER_IMAGE]
    return CampaignData(
        product_name=str(product.get("name") or "Produto"),
        product_description="",
        prices={str(k): float(v) for k, v in prices.items()},
        images=images,
        copies=normalized,
        target_markets=target_markets,
    )


def _persist_publications(
    user_id: str,
    campaign_id: int,
    publish_results: List[Any],
) -> None:
    from src.Infrastructure.Persistence.database import SessionLocal
    from src.Infrastructure.Persistence.repositories import PublicationRepository

    db = SessionLocal()
    try:
        pr = PublicationRepository(db)
        for r in publish_results:
            pr.create(
                {
                    "user_id": user_id,
                    "campaign_id": campaign_id,
                    "marketplace": r.marketplace,
                    "product_id": r.product_id,
                    "url": r.url,
                    "success": r.success,
                    "error_message": r.error,
                }
            )
    finally:
        db.close()


def run_bulk_for_products(
    *,
    user_id: str,
    product_ids: List[int],
    target_markets: List[str],
    publish: bool,
    orchestrator: NexusOrchestrator,
    publish_usecase: PublishCampaignUseCase,
) -> BulkRunSummary:
    ids: List[int] = list(dict.fromkeys(product_ids))
    if len(ids) > BULK_MAX_ITEMS:
        raise ValueError(f"No máximo {BULK_MAX_ITEMS} produtos por pedido.")
    if not ids:
        raise ValueError("product_ids não pode ser vazio.")

    summary = BulkRunSummary()

    for pid in ids:
        row = BulkItemResult(product_id=pid)
        try:
            campaign = orchestrator.generate_campaign(
                {
                    "existing_product_id": pid,
                    "user_id": user_id,
                    "target_markets": target_markets,
                    "persist": True,
                    "aliexpress_description": "",
                }
            )
            cid = _extract_campaign_id(campaign.get("strategy"))
            row.campaign_id = cid
            row.success = cid is not None

            if publish and cid is not None:
                pdata = _campaign_dict_to_publish_data(campaign, target_markets)
                pub_results = publish_usecase.execute(pdata)
                row.published = sum(1 for r in pub_results if r.success)
                try:
                    _persist_publications(user_id, cid, pub_results)
                except Exception:
                    pass
                if any(not r.success for r in pub_results):
                    row.error = "; ".join(
                        f"{r.marketplace}: {r.error or 'erro'}" for r in pub_results if not r.success
                    )
        except Exception as e:
            row.success = False
            row.error = str(e)
        summary.results.append(row)

    failed: List[Dict[str, Any]] = []
    for r in summary.results:
        if not r.success:
            failed.append(
                {
                    "product_id": r.product_id,
                    "error": (r.error or "")[:500],
                }
            )

    log_nexus_activity(
        user_id,
        f"Bulk concluído: {summary.ok_count}/{len(summary.results)} campanhas geradas",
        "success" if summary.ok_count == len(summary.results) else "warning",
        {
            "source": "campaign/bulk",
            "publish": publish,
            "total": len(summary.results),
            "ok_count": summary.ok_count,
            "failed_count": len(failed),
            "failed": failed[:25],
        },
    )

    return summary
