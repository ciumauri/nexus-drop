"""Modo global do radar multi-marketplace (stub vs browser)."""

from __future__ import annotations

from src.Infrastructure.Config.runtime_settings import get_runtime_str


def marketplace_spy_mode_is_stub() -> bool:
    return get_runtime_str("NEXUS_MARKETPLACE_SPY_MODE", "playwright").strip().lower() == "stub"
