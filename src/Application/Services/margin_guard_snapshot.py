"""SH-1 — leitura de inventário para o pulso MarginGuard (sem mutações)."""

from __future__ import annotations

import logging
from typing import Any, Dict, List, Optional

from sqlalchemy import func

from src.Application.Services.margin_policy_stub import margin_alert_threshold_pct
from src.Infrastructure.Persistence.database import SessionLocal
from src.Infrastructure.Persistence.models import Campaign, Product, Publication

logger = logging.getLogger(__name__)

_ELIGIBLE_CAMPAIGN_STATUSES = ("ready", "published")


def implied_margin_pct(cost_usd: float, list_price_usd: Optional[float]) -> Optional[float]:
    """Margem implícita sobre preço de lista USD (não é margem de marketplace real)."""
    if list_price_usd is None or list_price_usd <= 0 or cost_usd < 0:
        return None
    return round(100.0 * (list_price_usd - cost_usd) / list_price_usd, 2)


def load_margin_watchlist_preview(*, limit: int = 15) -> Dict[str, Any]:
    """
    Últimas campanhas ready/published com produto: custo vs `prices.USD` para cruzar com SH-3.
    """
    threshold = margin_alert_threshold_pct()
    lim = max(1, min(50, int(limit)))
    db = None
    try:
        db = SessionLocal()
        joined: List[Any] = (
            db.query(Campaign, Product)
            .join(Product, Product.id == Campaign.product_id)
            .filter(Campaign.status.in_(_ELIGIBLE_CAMPAIGN_STATUSES))
            .order_by(Campaign.id.desc())
            .limit(lim)
            .all()
        )
        out_rows: List[Dict[str, Any]] = []
        thin = 0
        evaluated = 0
        for camp, prod in joined:
            prices = prod.prices if isinstance(prod.prices, dict) else {}
            raw_usd = prices.get("USD")
            try:
                list_f = float(raw_usd) if raw_usd is not None else None
            except (TypeError, ValueError):
                list_f = None
            cost = float(prod.cost_usd or 0)
            imp = implied_margin_pct(cost, list_f)
            below: Optional[bool] = None
            if imp is not None:
                evaluated += 1
                below = imp < threshold
                if below:
                    thin += 1
            out_rows.append(
                {
                    "campaign_id": camp.id,
                    "product_id": prod.id,
                    "campaign_user_id": camp.user_id,
                    "campaign_status": camp.status,
                    "cost_usd": cost,
                    "list_price_usd": list_f,
                    "implied_margin_pct": imp,
                    "below_threshold": below,
                }
            )
        return {
            "threshold_pct": threshold,
            "limit": lim,
            "rows": out_rows,
            "thin_margin_count": thin,
            "evaluated_with_price": evaluated,
        }
    except Exception as e:
        logger.warning("margin_watchlist_preview: %s", e)
        return {
            "threshold_pct": threshold,
            "limit": lim,
            "rows": [],
            "thin_margin_count": 0,
            "evaluated_with_price": 0,
            "error": str(e)[:240],
        }
    finally:
        if db is not None:
            db.close()


def load_margin_guard_db_snapshot() -> Dict[str, Any]:
    """
    Contagens globais (todos os tenants) — úteis para observabilidade até existir filtro por loja.
    Falha de DB: devolve zeros + `error` curto (worker continua).
    """
    db = None
    try:
        db = SessionLocal()
        n_campaigns = (
            db.query(func.count(Campaign.id))
            .filter(Campaign.status.in_(_ELIGIBLE_CAMPAIGN_STATUSES))
            .scalar()
        )
        n_pubs = (
            db.query(func.count(Publication.id))
            .filter(Publication.success.is_(True))
            .scalar()
        )
        return {
            "campaigns_eligible": int(n_campaigns or 0),
            "publications_success_count": int(n_pubs or 0),
        }
    except Exception as e:
        logger.warning("margin_guard_snapshot: leitura DB falhou: %s", e)
        return {
            "campaigns_eligible": 0,
            "publications_success_count": 0,
            "error": str(e)[:240],
        }
    finally:
        if db is not None:
            db.close()
