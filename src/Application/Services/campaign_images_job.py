"""Geração de imagens DALL·E para campanha persistida (sync ou Celery)."""

from __future__ import annotations

from datetime import datetime, timezone
from typing import Any, Callable, Dict, List, Optional

from src.Infrastructure.Config.runtime_settings import get_runtime_bool
from src.Infrastructure.AI.openai_image_service import (
    generate_images_for_prompts,
    is_openai_image_configured,
)
from src.Infrastructure.External.supabase_activity_log import log_nexus_activity
from src.Infrastructure.External.supabase_campaign_image_storage import (
    enrich_stamped_images_with_storage,
)
from src.Infrastructure.Persistence.database import SessionLocal
from src.Infrastructure.Persistence.repositories import CampaignRepository


def run_campaign_images_job(
    *,
    user_id: str,
    campaign_id: int,
    sins: Optional[List[str]] = None,
    require_openai: bool = True,
    progress_callback: Optional[Callable[[int, int], None]] = None,
) -> Dict[str, Any]:
    """
    Devolve:
      { success: True, campaign_id, generated, errors }
    ou
      { success: False, code, detail }  com code in
      no_openai | not_found | no_prompts | gen_failed
    """
    if require_openai and not is_openai_image_configured():
        return {"success": False, "code": "no_openai", "detail": None}

    db = SessionLocal()
    try:
        cr = CampaignRepository(db)
        row = cr.get_by_id_with_product(campaign_id=campaign_id, user_id=user_id)
        if row is None:
            return {"success": False, "code": "not_found", "detail": None}
        campaign, _product = row
        prompts_raw = campaign.image_prompts or {}
        prompts: Dict[str, str] = {}
        if isinstance(prompts_raw, dict):
            for k, v in prompts_raw.items():
                if isinstance(v, str) and v.strip():
                    prompts[str(k)] = v
        if not prompts:
            return {"success": False, "code": "no_prompts", "detail": None}

        only = list(sins) if sins else None
        ok, errors = generate_images_for_prompts(
            prompts,
            only_keys=only,
            progress_callback=progress_callback,
        )
        if not ok:
            return {
                "success": False,
                "code": "gen_failed",
                "detail": {"errors": errors, "message": "Nenhuma imagem gerada."},
            }

        now = datetime.now(timezone.utc).isoformat()
        stamped = {k: {**v, "generated_at": now} for k, v in ok.items()}
        stamped = enrich_stamped_images_with_storage(
            user_id=user_id,
            campaign_id=campaign_id,
            stamped=stamped,
        )
        updated = cr.merge_generated_images(
            campaign_id=campaign_id,
            user_id=user_id,
            new_images=stamped,
        )
        if updated is None:
            return {"success": False, "code": "not_found", "detail": None}

        if get_runtime_bool("NEXUS_IMAGE_GEN_ACTIVITY_LOG", default=False):
            log_nexus_activity(
                user_id,
                f"Imagens DALL·E geradas (campanha {campaign_id})",
                "success" if not errors else "warning",
                {"campaign_id": campaign_id, "ok": list(ok.keys()), "errors": errors},
            )

        return {
            "success": True,
            "campaign_id": campaign_id,
            "generated": stamped,
            "errors": errors,
        }
    finally:
        db.close()
