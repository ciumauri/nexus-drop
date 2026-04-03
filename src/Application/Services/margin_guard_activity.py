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


def maybe_log_sh_user_snapshot_stored(
    summaries: List[Dict[str, Any]],
) -> Dict[str, Any]:
    """
    AL-4 — após gravar Redis `sh_user_margin_snapshot`, opcionalmente regista info no feed.
    `NEXUS_SH_USER_MARGIN_SNAPSHOT_ACTIVITY_LOG=1`
    """
    enabled = os.getenv(
        "NEXUS_SH_USER_MARGIN_SNAPSHOT_ACTIVITY_LOG", ""
    ).strip().lower() in ("1", "true", "yes")
    if not enabled:
        return {"snapshot_activity": "off"}
    if not summaries:
        return {"snapshot_activity": "skipped", "reason": "no_summaries"}

    ok = 0
    for s in summaries:
        uid = s.get("user_id")
        if not uid or not isinstance(uid, str):
            continue
        nrows = int(s.get("preview_row_count") or 0)
        thin = int(s.get("thin_margin_count") or 0)
        th = s.get("threshold_pct")
        msg = (
            f"MarginGuard: resumo do dashboard atualizado "
            f"({nrows} campanha(s) no preview"
            + (f", {thin} com margem abaixo de {th}%" if thin else "")
            + ")."
        )
        meta = {
            "source": "margin_guard_snapshot",
            "preview_row_count": nrows,
            "thin_margin_count": thin,
            "threshold_pct": th,
        }
        if log_nexus_activity(uid, msg, "info", meta):
            ok += 1
        else:
            tail = uid[-4:] if len(uid) >= 4 else uid
            logger.info(
                "margin_guard_activity: snapshot log falhou (user …%s)",
                tail,
            )

    return {
        "snapshot_activity": "sent",
        "users_logged": ok,
        "users_total": len(summaries),
    }
