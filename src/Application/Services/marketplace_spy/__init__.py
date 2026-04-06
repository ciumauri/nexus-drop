"""Mineração reversa multi-canal: registry + orquestrador `run_marketplace_spy_tick`."""

from __future__ import annotations

from src.Application.Services.marketplace_spy.registry import (
    get_marketplace_spy_provider,
    list_registered_marketplace_spy_ids,
    register_marketplace_spy_provider,
)
from src.Application.Services.marketplace_spy.service import run_marketplace_spy_tick
from src.Application.Services.marketplace_spy.hybrid_providers import register_all_hybrid_providers

# Playwright nos 4 canais BR por defeito; em testes define NEXUS_MARKETPLACE_SPY_MODE=stub.
register_all_hybrid_providers()

__all__ = [
    "register_marketplace_spy_provider",
    "get_marketplace_spy_provider",
    "list_registered_marketplace_spy_ids",
    "run_marketplace_spy_tick",
]
