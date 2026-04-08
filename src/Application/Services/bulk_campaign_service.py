"""Processamento em lote: gerar campanha por produto existente e publicar opcionalmente."""

from __future__ import annotations

import os
from datetime import datetime, timezone
from concurrent.futures import ThreadPoolExecutor, as_completed
from dataclasses import dataclass, field
from typing import Any, Callable, Dict, List, Optional

from src.Application.UseCases.publish_campaign_usecase import (
    CampaignData,
    PublishCampaignUseCase,
)
from src.Application.Services.listing_price_snapshot import (
    normalize_listing_prices_for_db,
)
from src.Application.Services.nexus_orchestrator import NexusOrchestrator
from src.Infrastructure.Config.runtime_settings import get_runtime_int
from src.Infrastructure.External.supabase_activity_log import log_nexus_activity
from src.Infrastructure.Persistence.models import Campaign, Product


BULK_MAX_ITEMS = 30
BULK_CONCURRENCY_CAP = 8
_PLACEHOLDER_IMAGE = "https://placehold.co/600x600/png?text=Nexus+Drop"


def _image_url_from_generated_meta(meta: Any) -> Optional[str]:
    if not isinstance(meta, dict):
        return None
    u = meta.get("url")
    if isinstance(u, str) and u.strip().lower().startswith("http"):
        return u.strip()
    return None


def _ordered_publish_image_urls(
    product: Dict[str, Any],
    generated_images: Any,
    strategy_config: Any,
) -> List[str]:
    """IMG-3: imagens para publish — capa (`cover_image_sin` em strategy) + gerações + AliExpress."""
    cover: Optional[str] = None
    if isinstance(strategy_config, dict):
        c = strategy_config.get("cover_image_sin")
        if isinstance(c, str) and c.strip():
            cover = c.strip()

    by_sin: Dict[str, str] = {}
    if isinstance(generated_images, dict):
        for k, meta in generated_images.items():
            u = _image_url_from_generated_meta(meta)
            if u:
                by_sin[str(k)] = u

    ordered: List[str] = []
    if cover and cover in by_sin:
        ordered.append(by_sin[cover])
    for sin_key, u in by_sin.items():
        if cover and sin_key == cover:
            continue
        if u not in ordered:
            ordered.append(u)

    fallback: List[str] = []
    ali = product.get("aliexpress_url")
    if isinstance(ali, str) and ali.strip().lower().startswith("http"):
        fallback.append(ali.strip())

    if ordered:
        out = list(ordered)
        for b in fallback:
            if b not in out:
                out.append(b)
        return out[:9]
    if fallback:
        return fallback
    return [_PLACEHOLDER_IMAGE]


def bulk_parallel_max_workers(num_items: int) -> int:
    """Paralelismo em lote (BP-2). `NEXUS_BULK_CONCURRENCY` (defeito 3), teto 8."""
    n = get_runtime_int("NEXUS_BULK_CONCURRENCY", 3)
    return max(1, min(n, BULK_CONCURRENCY_CAP, max(1, num_items)))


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
            "listing_price_brl": getattr(product, "listing_price_brl", None),
            "prices": product.prices or {},
            "aliexpress_url": product.aliexpress_url,
        },
        "copies": campaign.copies or {},
        "generated_images": campaign.generated_images,
        "strategy": campaign.strategy_config or {},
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
    raw_px = product.get("prices") or {}
    prices: Dict[str, float] = {}
    if isinstance(raw_px, dict):
        for k, v in raw_px.items():
            if v is None:
                continue
            try:
                fv = float(v)
            except (TypeError, ValueError):
                continue
            if fv >= 0:
                prices[str(k)] = fv
    if not prices:
        brl_lp = product.get("listing_price_brl")
        usd_c = product.get("cost_usd")
        if isinstance(brl_lp, (int, float)) and float(brl_lp) > 0:
            prices["BRL"] = float(brl_lp)
        if isinstance(usd_c, (int, float)) and float(usd_c) > 0:
            prices["USD"] = float(usd_c)
        if not prices:
            c = float(usd_c or 0)
            prices = {"USD": c, "BRL": c * 5.5, "EUR": c * 0.92}
    strat = campaign.get("strategy") or campaign.get("strategy_config") or {}
    images = _ordered_publish_image_urls(
        product,
        campaign.get("generated_images"),
        strat,
    )
    return CampaignData(
        product_name=str(product.get("name") or "Produto"),
        product_description="",
        prices={str(k): float(v) for k, v in prices.items() if v is not None},
        images=images,
        copies=normalized,
        target_markets=target_markets,
    )


def _persist_publications(
    user_id: str,
    campaign_id: int,
    publish_results: List[Any],
    *,
    listing_prices: Optional[Dict[str, Any]] = None,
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
                    "listing_prices": listing_prices,
                    "published_at": datetime.now(timezone.utc) if r.success else None,
                }
            )
    finally:
        db.close()


def _process_bulk_product_item(
    *,
    user_id: str,
    product_id: int,
    target_markets: List[str],
    publish: bool,
    orchestrator: NexusOrchestrator,
    publish_usecase: PublishCampaignUseCase,
) -> BulkItemResult:
    row = BulkItemResult(product_id=product_id)
    try:
        campaign = orchestrator.generate_campaign(
            {
                "existing_product_id": product_id,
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
            pub_results = publish_usecase.execute(pdata, user_id=user_id)
            row.published = sum(1 for r in pub_results if r.success)
            try:
                _persist_publications(
                    user_id,
                    cid,
                    pub_results,
                    listing_prices=normalize_listing_prices_for_db(pdata.prices),
                )
            except Exception:
                pass
            if any(not r.success for r in pub_results):
                row.error = "; ".join(
                    f"{r.marketplace}: {r.error or 'erro'}"
                    for r in pub_results
                    if not r.success
                )
    except Exception as e:
        row.success = False
        row.error = str(e)
    return row


def run_bulk_for_products(
    *,
    user_id: str,
    product_ids: List[int],
    target_markets: List[str],
    publish: bool,
    orchestrator: NexusOrchestrator,
    publish_usecase: PublishCampaignUseCase,
    progress_callback: Optional[Callable[[int, int], None]] = None,
) -> BulkRunSummary:
    ids: List[int] = list(dict.fromkeys(product_ids))
    if len(ids) > BULK_MAX_ITEMS:
        raise ValueError(f"No máximo {BULK_MAX_ITEMS} produtos por pedido.")
    if not ids:
        raise ValueError("product_ids não pode ser vazio.")

    summary = BulkRunSummary()
    workers = bulk_parallel_max_workers(len(ids))
    n = len(ids)
    if progress_callback:
        progress_callback(0, n)

    if workers <= 1:
        for i, pid in enumerate(ids):
            summary.results.append(
                _process_bulk_product_item(
                    user_id=user_id,
                    product_id=pid,
                    target_markets=target_markets,
                    publish=publish,
                    orchestrator=orchestrator,
                    publish_usecase=publish_usecase,
                )
            )
            if progress_callback:
                progress_callback(i + 1, n)
    else:

        def _task(pid: int) -> BulkItemResult:
            # Orquestrador dedicado por thread (evita estado partilhado nas chamadas à IA).
            thread_orch = NexusOrchestrator(
                gemini_api_key=os.getenv("GEMINI_API_KEY", "sua_key_aqui"),
                groq_api_key=os.getenv("GROQ_API_KEY"),
            )
            return _process_bulk_product_item(
                user_id=user_id,
                product_id=pid,
                target_markets=target_markets,
                publish=publish,
                orchestrator=thread_orch,
                publish_usecase=publish_usecase,
            )

        by_pid: Dict[int, BulkItemResult] = {}
        done = 0
        with ThreadPoolExecutor(max_workers=workers) as pool:
            future_to_pid = {pool.submit(_task, pid): pid for pid in ids}
            for fut in as_completed(future_to_pid):
                pid = future_to_pid[fut]
                try:
                    by_pid[pid] = fut.result()
                except Exception as e:
                    by_pid[pid] = BulkItemResult(
                        product_id=pid, success=False, error=str(e)
                    )
                done += 1
                if progress_callback:
                    progress_callback(done, n)
        summary.results = [by_pid[pid] for pid in ids]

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
