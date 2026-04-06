"""Gravar linhas `products` + `opportunities` a partir da mineração (stub ou HTTP)."""

from __future__ import annotations

import logging
from datetime import datetime, timedelta, timezone
from typing import Any, Dict, Optional

from src.Infrastructure.Config.runtime_settings import (
    get_runtime_bool,
    get_runtime_float,
    get_runtime_str,
)

logger = logging.getLogger(__name__)


def _stub_persist_enabled() -> bool:
    return get_runtime_bool("NEXUS_MINING_STUB_PERSIST", default=False)


def _stub_user_id() -> Optional[str]:
    uid = get_runtime_str("NEXUS_MINING_STUB_USER_ID", "").strip()
    return uid or None


def _assign_user_id() -> Optional[str]:
    uid = get_runtime_str("NEXUS_MINING_ASSIGN_USER_ID", "").strip()
    return uid or None


def _resolve_persist_user_id() -> Optional[str]:
    """Prioridade: conta alvo explícita (produção) → depois stub demo."""
    a = _assign_user_id()
    if a:
        return a
    if _stub_persist_enabled():
        return _stub_user_id()
    return None


def _dedup_hours() -> float:
    h = get_runtime_float("NEXUS_MINING_STUB_DEDUP_HOURS", 20.0)
    return max(0.5, min(168.0, h))


def try_persist_mined_product(
    *,
    source: str,
    name: str,
    external_url: str,
    cost_usd: float = 9.99,
) -> Dict[str, Any]:
    """
    Insere produto + oportunidade se houver utilizador alvo (`NEXUS_MINING_ASSIGN_USER_ID`
    ou stub persist + UUID). Deduplica por `external_url` (http) quando possível.
    """
    user_id = _resolve_persist_user_id()
    if not user_id:
        if _stub_persist_enabled():
            logger.warning(
                "mining_persist: stub persist ativo mas falta NEXUS_MINING_STUB_USER_ID "
                "(e sem NEXUS_MINING_ASSIGN_USER_ID)"
            )
            return {
                "mining_persist": "skipped",
                "stub_persist": "skipped",
                "stub_persist_reason": "missing_user_id",
            }
        return {"mining_persist": "off", "stub_persist": "off"}

    from sqlalchemy import and_

    from src.Infrastructure.Persistence.database import SessionLocal
    from src.Infrastructure.Persistence.models import Opportunity, Product

    db = None
    hours = _dedup_hours()
    since = datetime.now(timezone.utc) - timedelta(hours=hours)
    try:
        db = SessionLocal()
        if external_url and external_url.startswith("http"):
            exists = (
                db.query(Product.id)
                .filter(
                    and_(
                        Product.user_id == user_id,
                        Product.external_url == external_url,
                        Product.created_at >= since,
                    )
                )
                .first()
            )
        else:
            exists = (
                db.query(Product.id)
                .filter(
                    and_(
                        Product.user_id == user_id,
                        Product.source == source,
                        Product.created_at >= since,
                    )
                )
                .first()
            )
        if exists:
            return {
                "mining_persist": "skipped",
                "stub_persist": "skipped",
                "stub_persist_reason": "dedup_window",
                "stub_persist_hours": hours,
            }

        mined = datetime.now(timezone.utc)
        row = Product(
            user_id=user_id,
            name=name[:255],
            cost_usd=float(cost_usd),
            aliexpress_url=external_url if "aliexpress" in source.lower() else None,
            prices={"USD": float(cost_usd)},
            status="active",
            source=source[:64],
            external_url=external_url,
            mined_at=mined,
        )
        db.add(row)
        db.flush()
        opp = Opportunity(
            user_id=user_id,
            product_id=row.id,
            source=source[:64],
            external_url=external_url,
            name=name[:255],
            cost_usd=float(cost_usd),
            status="open",
            mined_at=mined,
        )
        db.add(opp)
        db.flush()
        db.commit()
        db.refresh(row)
        db.refresh(opp)
        logger.info(
            "mining_persist: product_id=%s opportunity_id=%s source=%s user=%s…",
            row.id,
            opp.id,
            source,
            user_id[:8],
        )
        out = {
            "mining_persist": "inserted",
            "stub_persist": "inserted",
            "stub_product_id": row.id,
            "stub_opportunity_id": opp.id,
        }
        return out
    except Exception as e:
        logger.warning("mining_persist: falha ao gravar: %s", e)
        if db is not None:
            db.rollback()
        return {
            "mining_persist": "error",
            "stub_persist": "error",
            "stub_persist_reason": str(e)[:200],
        }
    finally:
        if db is not None:
            db.close()


def try_persist_stub_mined_product(
    *,
    source: str,
    name: str,
    external_url: str,
    cost_usd: float = 9.99,
) -> Dict[str, Any]:
    """Alias retrocompatível com o nome antigo."""
    return try_persist_mined_product(
        source=source, name=name, external_url=external_url, cost_usd=cost_usd
    )
