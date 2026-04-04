"""Persistência opcional de linhas `products` para stubs AM-2/AM-3 (demo / E2E)."""

from __future__ import annotations

import logging
import os
from datetime import datetime, timedelta, timezone
from typing import Any, Dict, Optional

logger = logging.getLogger(__name__)


def _persist_enabled() -> bool:
    return os.getenv("NEXUS_MINING_STUB_PERSIST", "").strip().lower() in (
        "1",
        "true",
        "yes",
    )


def _stub_user_id() -> Optional[str]:
    uid = (os.getenv("NEXUS_MINING_STUB_USER_ID") or "").strip()
    return uid or None


def _dedup_hours() -> float:
    raw = (os.getenv("NEXUS_MINING_STUB_DEDUP_HOURS") or "20").strip()
    try:
        h = float(raw)
        return max(0.5, min(168.0, h))
    except ValueError:
        return 20.0


def try_persist_stub_mined_product(
    *,
    source: str,
    name: str,
    external_url: str,
    cost_usd: float = 9.99,
) -> Dict[str, Any]:
    """
    Se `NEXUS_MINING_STUB_PERSIST=1` e `NEXUS_MINING_STUB_USER_ID` definido, insere um produto
    com `source` + `mined_at`, salvo já exista linha igual (mesmo user+source) nas últimas X horas.
    """
    if not _persist_enabled():
        return {"stub_persist": "off"}
    user_id = _stub_user_id()
    if not user_id:
        logger.warning(
            "mining_stub_persist: NEXUS_MINING_STUB_PERSIST ativo mas falta NEXUS_MINING_STUB_USER_ID"
        )
        return {"stub_persist": "skipped", "stub_persist_reason": "missing_user_id"}

    from src.Infrastructure.Persistence.database import SessionLocal
    from src.Infrastructure.Persistence.models import Opportunity, Product
    from sqlalchemy import and_

    db = None
    hours = _dedup_hours()
    since = datetime.now(timezone.utc) - timedelta(hours=hours)
    try:
        db = SessionLocal()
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
            "mining_stub_persist: criado product_id=%s opportunity_id=%s source=%s user=%s…",
            row.id,
            opp.id,
            source,
            user_id[:8],
        )
        return {
            "stub_persist": "inserted",
            "stub_product_id": row.id,
            "stub_opportunity_id": opp.id,
        }
    except Exception as e:
        logger.warning("mining_stub_persist: falha ao gravar: %s", e)
        if db is not None:
            db.rollback()
        return {
            "stub_persist": "error",
            "stub_persist_reason": str(e)[:200],
        }
    finally:
        if db is not None:
            db.close()
