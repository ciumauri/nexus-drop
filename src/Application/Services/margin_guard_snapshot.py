"""SH-1 — leitura de inventário para o pulso MarginGuard (sem mutações)."""

from __future__ import annotations

import logging
from typing import Any, Dict

from sqlalchemy import func

from src.Infrastructure.Persistence.database import SessionLocal
from src.Infrastructure.Persistence.models import Campaign, Publication

logger = logging.getLogger(__name__)

_ELIGIBLE_CAMPAIGN_STATUSES = ("ready", "published")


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
