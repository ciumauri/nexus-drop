"""SH-3 — regra de margem / recálculo (placeholder até haver preços reais e adaptadores)."""

from __future__ import annotations

import logging
from typing import Any, Dict

from src.Infrastructure.Config.runtime_settings import get_runtime_float

logger = logging.getLogger(__name__)

_DEFAULT_ALERT_PCT = 15.0


def margin_alert_threshold_pct() -> float:
    """Margem mínima desejada (%). Campanhas com margem implícita abaixo contam como candidatas a alerta."""
    v = get_runtime_float("NEXUS_MARGIN_ALERT_PCT", _DEFAULT_ALERT_PCT)
    return max(0.0, min(99.0, v))


def run_margin_policy_check_stub(
    *,
    thin_margin_candidates: int = 0,
    pricing_rows_evaluated: int = 0,
) -> Dict[str, Any]:
    """
    `thin_margin_candidates`: linhas no preview SH-1 com margem implícita < limiar (sem ação corretiva ainda).
    """
    threshold = margin_alert_threshold_pct()
    logger.info(
        "margin_policy_stub: SH-3 — limiar %.1f%%, candidatos margem fina=%s (sem push a marketplaces)",
        threshold,
        thin_margin_candidates,
    )
    msg = "Placeholder: sem recálculo nem atualização de anúncios."
    if pricing_rows_evaluated > 0:
        msg = (
            f"Amostra: {pricing_rows_evaluated} linha(s) com preço USD; "
            f"{thin_margin_candidates} abaixo de {threshold:.1f}% margem implícita."
        )
    return {
        "status": "stub",
        "pipeline": "SH-3",
        "threshold_pct": threshold,
        "violations_found": int(thin_margin_candidates),
        "pricing_rows_evaluated": int(pricing_rows_evaluated),
        "recalculations": 0,
        "marketplace_updates": 0,
        "message": msg,
    }
