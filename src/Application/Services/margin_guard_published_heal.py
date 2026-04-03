"""SH-1 — ramo opt-in: campanhas `published`, cotação fornecedor (cache), reprecificação + republish."""

from __future__ import annotations

import logging
import os
from collections import defaultdict
from typing import Any, Dict, List, Optional, Tuple

from sqlalchemy.orm import Session

from src.Application.Services.margin_guard_snapshot import implied_margin_pct
from src.Application.Services.margin_policy_stub import margin_alert_threshold_pct
from src.Infrastructure.External.aliexpress_supply_client import (
    get_listing_price_usd_from_quote_cache,
)
from src.Infrastructure.External.supabase_activity_log import log_nexus_activity
from src.Infrastructure.Persistence.database import SessionLocal
from src.Infrastructure.Persistence.models import Campaign, Product, Publication

logger = logging.getLogger(__name__)


def _truthy(name: str) -> bool:
    return (os.getenv(name) or "").strip().lower() in ("1", "true", "yes")


def published_heal_enabled() -> bool:
    return _truthy("NEXUS_MARGIN_GUARD_PUBLISHED_HEAL")


def auto_repricing_enabled() -> bool:
    return _truthy("NEXUS_MARGIN_GUARD_AUTO_REPRICE")


def heal_max_campaigns() -> int:
    raw = (os.getenv("NEXUS_MARGIN_GUARD_HEAL_MAX_CAMPAIGNS") or "20").strip()
    try:
        return max(1, min(100, int(raw)))
    except ValueError:
        return 20


def heal_max_actions() -> int:
    raw = (os.getenv("NEXUS_MARGIN_GUARD_HEAL_MAX_ACTIONS") or "10").strip()
    try:
        return max(1, min(50, int(raw)))
    except ValueError:
        return 10


def heal_buffer_pct() -> float:
    raw = (os.getenv("NEXUS_MARGIN_HEAL_BUFFER_PCT") or "2").strip()
    try:
        return max(0.0, min(20.0, float(raw)))
    except ValueError:
        return 2.0


def _supplier_url(product: Product) -> str:
    return (product.external_url or "").strip() or (product.aliexpress_url or "").strip()


def campaign_margin_threshold_pct(campaign: Campaign) -> float:
    base = margin_alert_threshold_pct()
    sc = campaign.strategy_config if isinstance(campaign.strategy_config, dict) else {}
    raw = sc.get("margin_alert_pct")
    try:
        if raw is not None:
            v = float(raw)
            return max(0.0, min(99.0, v))
    except (TypeError, ValueError):
        pass
    return base


def _float_usd_list(prices: Any) -> Optional[float]:
    if not isinstance(prices, dict):
        return None
    raw = prices.get("USD")
    try:
        if raw is None:
            return None
        v = float(raw)
        return v if v > 0 else None
    except (TypeError, ValueError):
        return None


def _scale_prices_dict(prices: Any, factor: float) -> Dict[str, float]:
    if not isinstance(prices, dict) or factor <= 0:
        c = 1.0
        return {"USD": c, "BRL": c * 5.5, "EUR": c * 0.92}
    out: Dict[str, float] = {}
    for k, v in prices.items():
        try:
            fv = float(v)
            if fv > 0:
                out[str(k)] = round(fv * factor, 4)
        except (TypeError, ValueError):
            continue
    if "USD" not in out:
        out["USD"] = round(factor, 4)
    return out


def resolve_target_markets(db: Session, campaign: Campaign) -> List[str]:
    tm = campaign.target_markets
    if isinstance(tm, list) and tm:
        return [str(x) for x in tm if str(x).strip()]
    pubs = (
        db.query(Publication)
        .filter(
            Publication.campaign_id == campaign.id,
            Publication.success.is_(True),
        )
        .all()
    )
    seen: List[str] = []
    for p in pubs:
        m = (p.marketplace or "").strip()
        if m and m not in seen:
            seen.append(m)
    return seen


def _plan_row(
    *,
    old_cost: float,
    new_cost: float,
    list_usd: float,
    threshold: float,
) -> Optional[Dict[str, Any]]:
    """None = nada a fazer (cotação inválida ou igual ao custo já gravado)."""
    if new_cost <= 0:
        return None
    if old_cost > 0 and abs(new_cost - old_cost) < 1e-6:
        return None
    m = implied_margin_pct(new_cost, list_usd)
    if m is None:
        return {"kind": "skip", "reason": "no_implied_margin"}
    buf = heal_buffer_pct()
    target_margin = min(98.0, threshold + buf)
    need_repricing = m < threshold
    required_list = new_cost / (1.0 - target_margin / 100.0) if target_margin < 99 else list_usd * 2
    factor = required_list / list_usd if list_usd > 0 else 1.0
    return {
        "kind": "repricing" if need_repricing else "cost_sync",
        "implied_margin_pct": m,
        "required_list_usd": required_list,
        "scale_factor": factor,
        "need_repricing": need_repricing,
    }


def run_published_margin_heal() -> Dict[str, Any]:
    """
    Percorre campanhas publicadas com URL de fornecedor; compara custo em cache vs lista USD.

    - Atualiza `products.cost_usd` quando a cotação difere.
    - Se margem implícita (novo custo vs preço atual) < limiar: escala `prices` e,
      com `NEXUS_MARGIN_GUARD_AUTO_REPRICE=1`, chama `run_publish_bulk_for_user`.

    Cotação: `get_listing_price_usd_from_quote_cache` (Redis SH-4). Sem entrada em cache,
    a linha é ignorada (operador ou pipeline futuro alimenta o cache).
    """
    if not published_heal_enabled():
        return {"enabled": False}

    auto_pub = auto_repricing_enabled()
    max_rows = heal_max_campaigns()
    max_actions = heal_max_actions()
    scanned = 0
    skipped_no_url = 0
    skipped_no_quote = 0
    skipped_no_user = 0
    cost_synced = 0
    repricing_prepared = 0
    publishes_attempted = 0
    publish_ok = 0
    details: List[Dict[str, Any]] = []
    to_publish: List[Tuple[str, int, List[str]]] = []

    db: Optional[Session] = None
    try:
        db = SessionLocal()
        rows = (
            db.query(Campaign, Product)
            .join(Product, Product.id == Campaign.product_id)
            .filter(Campaign.status == "published")
            .order_by(Campaign.id.desc())
            .limit(max_rows)
            .all()
        )
        for campaign, product in rows:
            scanned += 1
            url = _supplier_url(product)
            if not url:
                skipped_no_url += 1
                continue
            uid = (campaign.user_id or product.user_id or "").strip()
            if not uid:
                skipped_no_user += 1
                continue
            new_cost = get_listing_price_usd_from_quote_cache(url)
            if new_cost is None:
                skipped_no_quote += 1
                continue
            list_usd = _float_usd_list(product.prices)
            if list_usd is None:
                details.append(
                    {"campaign_id": campaign.id, "step": "skip", "reason": "no_list_usd"}
                )
                continue

            old_cost = float(product.cost_usd or 0)
            th = campaign_margin_threshold_pct(campaign)
            plan = _plan_row(
                old_cost=old_cost,
                new_cost=new_cost,
                list_usd=list_usd,
                threshold=th,
            )
            if plan is None:
                continue
            if plan["kind"] == "skip":
                details.append({"campaign_id": campaign.id, **plan})
                continue

            product.cost_usd = new_cost
            if plan["need_repricing"]:
                factor = float(plan["scale_factor"])
                product.prices = _scale_prices_dict(product.prices, factor)
                repricing_prepared += 1
                markets = resolve_target_markets(db, campaign)
                if not markets:
                    details.append(
                        {
                            "campaign_id": campaign.id,
                            "step": "repricing_db_only",
                            "reason": "no_target_markets",
                        }
                    )
                elif auto_pub and len(to_publish) < max_actions:
                    to_publish.append((uid, campaign.id, markets))
                elif not auto_pub:
                    details.append(
                        {
                            "campaign_id": campaign.id,
                            "step": "would_republish",
                            "markets": markets,
                        }
                    )
            else:
                cost_synced += 1

            try:
                db.commit()
            except Exception as e:
                db.rollback()
                logger.warning("margin_guard_heal: commit falhou c=%s: %s", campaign.id, e)
                details.append(
                    {"campaign_id": campaign.id, "step": "error", "reason": str(e)[:200]}
                )
                continue

            details.append(
                {
                    "campaign_id": campaign.id,
                    "product_id": product.id,
                    "step": "updated",
                    "repriced": bool(plan["need_repricing"]),
                    "implied_margin_pct_before": plan.get("implied_margin_pct"),
                }
            )

        if auto_pub and to_publish:
            from src.Application.Services.bulk_publish_service import (
                run_publish_bulk_for_user,
            )
            from src.nexus_runtime import get_publish_usecase

            pub = get_publish_usecase()
            for uid, cid, markets in to_publish:
                publishes_attempted += 1
                try:
                    summary = run_publish_bulk_for_user(
                        user_id=uid,
                        campaign_ids=[cid],
                        target_markets=markets,
                        publish_usecase=pub,
                        progress_callback=None,
                    )
                    ok_n = int(summary.get("ok") or 0)
                    publish_ok += ok_n
                    if ok_n < 1:
                        log_nexus_activity(
                            uid,
                            "MarginGuard: reprecificação gravada; publicação no marketplace falhou ou incompleta.",
                            "warning",
                            {
                                "source": "margin_guard_repricing",
                                "campaign_id": cid,
                                "markets": markets,
                            },
                        )
                    else:
                        log_nexus_activity(
                            uid,
                            "MarginGuard: margem abaixo do limiar — preços atualizados e republicação enviada.",
                            "warning",
                            {
                                "source": "margin_guard_repricing",
                                "campaign_id": cid,
                                "markets": markets,
                            },
                        )
                except Exception as e:
                    logger.warning("margin_guard_heal: republish falhou c=%s: %s", cid, e)
                    log_nexus_activity(
                        uid,
                        f"MarginGuard: erro ao republicar após reprecificação: {str(e)[:180]}",
                        "error",
                        {
                            "source": "margin_guard_repricing",
                            "campaign_id": cid,
                        },
                    )

        return {
            "enabled": True,
            "auto_repricing": auto_pub,
            "scanned": scanned,
            "skipped_no_supplier_url": skipped_no_url,
            "skipped_no_quote_cache": skipped_no_quote,
            "skipped_no_user_id": skipped_no_user,
            "cost_sync_only": cost_synced,
            "repricing_db_updates": repricing_prepared,
            "republish_attempts": publishes_attempted,
            "republish_campaigns_ok": publish_ok,
            "details": details[:40],
        }
    except Exception as e:
        logger.warning("margin_guard_published_heal: %s", e)
        return {
            "enabled": True,
            "error": str(e)[:240],
        }
    finally:
        if db is not None:
            db.close()
