"""AM-4: classificar produto com CognitiveArbitrageSelector e persistir em `products`."""

from __future__ import annotations

from typing import Any, Dict, Optional

from src.Application.Services.selector import (
    CognitiveArbitrageSelector,
    cognitive_selection_record,
)
from src.Infrastructure.External.supabase_activity_log import log_nexus_activity


def score_product_cognitive(
    *,
    product_id: int,
    user_id: Optional[str],
    selector: CognitiveArbitrageSelector,
    force: bool = False,
) -> Dict[str, Any]:
    """Grava `cognitive_selection` na linha do produto. Sem `force`, devolve cache se já existir."""
    from src.Infrastructure.Persistence.database import SessionLocal
    from src.Infrastructure.Persistence.repositories import ProductRepository

    db = SessionLocal()
    try:
        pr = ProductRepository(db)
        prod = pr.get_by_id(product_id)
        if prod is None:
            raise ValueError("Produto não encontrado.")
        if user_id and prod.user_id and prod.user_id != user_id:
            raise ValueError("Produto não pertence ao utilizador.")
        if prod.cognitive_selection and not force:
            return {"cognitive_selection": prod.cognitive_selection, "cached": True}

        url = (prod.aliexpress_url or "") or (prod.external_url or "") or ""
        selection, used_llm = selector.select(
            product_title=prod.name,
            description="",
            aliexpress_url=url,
        )
        payload = cognitive_selection_record(selection, used_llm, selector.model_name)
        pr.update(product_id, {"cognitive_selection": payload})
        owner = user_id or prod.user_id
        if owner:
            from src.Infrastructure.Persistence.models import Opportunity

            db.query(Opportunity).filter(
                Opportunity.product_id == product_id,
                Opportunity.user_id == owner,
            ).update({"cognitive_selection": payload}, synchronize_session=False)
            db.commit()
        log_uid = user_id or prod.user_id
        if log_uid:
            pecado = (payload or {}).get("pecado_primario") or "—"
            label = (prod.name or "Produto").strip()[:120] or "Produto"
            log_nexus_activity(
                log_uid,
                f"Classificação cognitiva: {label} → {pecado}",
                "success",
                {
                    "source": "product/cognitive-score",
                    "product_id": product_id,
                    "selector_llm": (payload or {}).get("selector_llm"),
                },
            )
        return {"cognitive_selection": payload, "cached": False}
    finally:
        db.close()
