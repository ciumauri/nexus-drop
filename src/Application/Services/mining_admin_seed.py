"""Produtos minerados de demonstração gravados diretamente na conta (admin), sem flags de stub."""

from __future__ import annotations

import logging
from datetime import datetime, timezone
from typing import Any, Dict, List
from uuid import uuid4

logger = logging.getLogger(__name__)

_DEMO_LINES: List[tuple[str, str, float]] = [
    ("[demo] Fone TWS ANC — vitrine mineração", "https://stub.nexus-drop.invalid/demo/tws", 12.5),
    ("[demo] Smartwatch pressão — vitrine mineração", "https://stub.nexus-drop.invalid/demo/watch", 18.0),
    ("[demo] Garrafa térmica 750 ml — vitrine mineração", "https://stub.nexus-drop.invalid/demo/bottle", 8.5),
    ("[demo] Suporte laptop alumínio — vitrine mineração", "https://stub.nexus-drop.invalid/demo/laptop", 15.99),
    ("[demo] Kit elásticos fitness — vitrine mineração", "https://stub.nexus-drop.invalid/demo/fitness", 9.99),
]


def run_admin_seed_demo_mined(user_id: str, count: int) -> Dict[str, Any]:
    """
    Insere `count` linhas em `products` (com `source` + `mined_at`) e `opportunities`.
    Não usa NEXUS_MINING_STUB_* — só para utilizador já autenticado como admin (camada API).
    """
    uid = (user_id or "").strip()
    if not uid:
        return {"ok": False, "error": "user_id vazio", "product_ids": [], "opportunity_ids": []}

    n = max(1, min(5, int(count)))

    from src.Infrastructure.Persistence.database import SessionLocal
    from src.Infrastructure.Persistence.models import Opportunity, Product

    db = SessionLocal()
    product_ids: List[int] = []
    opportunity_ids: List[int] = []
    try:
        now = datetime.now(timezone.utc)
        for i in range(n):
            title, url, cost = _DEMO_LINES[i % len(_DEMO_LINES)]
            suffix = uuid4().hex[:8]
            source = f"admin_seed_{suffix}"
            row = Product(
                user_id=uid,
                name=title[:255],
                cost_usd=float(cost),
                aliexpress_url=None,
                prices={"USD": float(cost)},
                status="active",
                source=source[:64],
                external_url=url,
                mined_at=now,
            )
            db.add(row)
            db.flush()
            product_ids.append(row.id)
            opp = Opportunity(
                user_id=uid,
                product_id=row.id,
                source=source[:64],
                external_url=url,
                name=title[:255],
                cost_usd=float(cost),
                status="open",
                mined_at=now,
            )
            db.add(opp)
            db.flush()
            opportunity_ids.append(opp.id)
        db.commit()
        logger.info("mining_admin_seed: user=%s… inserted %s products", uid[:8], len(product_ids))
        return {
            "ok": True,
            "product_ids": product_ids,
            "opportunity_ids": opportunity_ids,
            "error": None,
        }
    except Exception as e:
        logger.warning("mining_admin_seed: falha: %s", e)
        db.rollback()
        return {
            "ok": False,
            "product_ids": product_ids,
            "opportunity_ids": opportunity_ids,
            "error": str(e)[:500],
        }
    finally:
        db.close()
