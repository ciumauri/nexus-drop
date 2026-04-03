"""AL-4 — activity log quando o MarginGuard deteta margem implícita baixa (opt-in)."""

from __future__ import annotations

import logging
import os
from collections import defaultdict
from typing import Any, Dict, List

from src.Infrastructure.External.supabase_activity_log import log_nexus_activity

logger = logging.getLogger(__name__)


def maybe_log_thin_margin_events(preview: Dict[str, Any]) -> Dict[str, Any]:
    """
    Só corre com `NEXUS_THIN_MARGIN_ACTIVITY_LOG=1` e Supabase configurado.
    Um evento `warning` por utilizador (campanhas com below_threshold no preview).
    """
    enabled = os.getenv("NEXUS_THIN_MARGIN_ACTIVITY_LOG", "").strip().lower() in (
        "1",
        "true",
        "yes",
    )
    if not enabled:
        return {"activity_log": "off"}

    thin = int(preview.get("thin_margin_count") or 0)
    if thin <= 0:
        return {"activity_log": "skipped", "reason": "no_thin_margin"}

    by_user: Dict[str, List[Dict[str, Any]]] = defaultdict(list)
    for r in preview.get("rows") or []:
        if not r.get("below_threshold"):
            continue
        uid = r.get("campaign_user_id")
        if not uid or not isinstance(uid, str):
            continue
        by_user[uid].append(
            {
                "campaign_id": r["campaign_id"],
                "implied_margin_pct": r.get("implied_margin_pct"),
                "product_id": r.get("product_id"),
            }
        )

    if not by_user:
        return {
            "activity_log": "skipped",
            "reason": "no_user_id_on_thin_rows",
        }

    th = preview.get("threshold_pct")
    ok = 0
    for uid, items in by_user.items():
        cids = [x["campaign_id"] for x in items]
        if log_nexus_activity(
            uid,
            f"MarginGuard: {len(items)} campanha(s) com margem implícita abaixo de {th}%.",
            "warning",
            {
                "source": "margin_guard",
                "campaign_ids": cids[:25],
                "thin_details": items[:25],
                "threshold_pct": th,
            },
        ):
            ok += 1
        else:
            tail = uid[-4:] if len(uid) >= 4 else uid
            logger.info(
                "margin_guard_activity: insert falhou ou Supabase ausente (user …%s)",
                tail,
            )

    return {"activity_log": "sent", "users_notified": ok, "users_with_thin": len(by_user)}
