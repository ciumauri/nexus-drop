"""SH-3 — regra de margem / recálculo (placeholder até haver preços reais e adaptadores)."""

from __future__ import annotations

import logging
import os
from typing import Any, Dict

logger = logging.getLogger(__name__)

_DEFAULT_ALERT_PCT = 15.0


def _threshold_pct() -> float:
    raw = (os.getenv("NEXUS_MARGIN_ALERT_PCT") or "").strip()
    if not raw:
        return _DEFAULT_ALERT_PCT
    try:
        v = float(raw)
        return max(0.0, min(99.0, v))
    except ValueError:
        logger.warning("NEXUS_MARGIN_ALERT_PCT inválido — a usar %.1f", _DEFAULT_ALERT_PCT)
        return _DEFAULT_ALERT_PCT


def run_margin_policy_check_stub() -> Dict[str, Any]:
    """
    Limiar configurável (variação de custo ou margem mínima — a fechar com SH-1/SH-2).
    Por agora só expõe o limiar; sem campanhas analisadas, `violations` fica 0.
    """
    threshold = _threshold_pct()
    logger.info(
        "margin_policy_stub: SH-3 — limiar %.1f%% (sem recálculo nem push a marketplaces)",
        threshold,
    )
    return {
        "status": "stub",
        "pipeline": "SH-3",
        "threshold_pct": threshold,
        "violations_found": 0,
        "recalculations": 0,
        "marketplace_updates": 0,
        "message": "Placeholder: nenhuma campanha avaliada contra custo/preço.",
    }
