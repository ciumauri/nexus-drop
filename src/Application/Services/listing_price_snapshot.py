"""Normaliza preços da campanha para gravar em `publications.listing_prices` (SH-3)."""

from __future__ import annotations

from typing import Any, Dict, Optional


def normalize_listing_prices_for_db(prices: Any) -> Optional[Dict[str, float]]:
    if not isinstance(prices, dict) or not prices:
        return None
    out: Dict[str, float] = {}
    for k, v in prices.items():
        key = str(k).strip().upper()
        if not key:
            continue
        try:
            fv = float(v)
            if fv >= 0:
                out[key] = round(fv, 6)
        except (TypeError, ValueError):
            continue
    return out or None
