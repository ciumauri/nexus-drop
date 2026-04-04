"""Mineração reversa multi-canal: registry + orquestrador `run_marketplace_spy_tick`."""

from __future__ import annotations

from src.Application.Services.marketplace_spy.registry import (
    get_marketplace_spy_provider,
    list_registered_marketplace_spy_ids,
    register_marketplace_spy_provider,
)
from src.Application.Services.marketplace_spy.service import run_marketplace_spy_tick
from src.Application.Services.marketplace_spy.stub_providers import register_all_stub_providers

# Stubs por defeito (dev); em produção podes registar implementações reais e ignorar estes.
register_all_stub_providers()

__all__ = [
    "register_marketplace_spy_provider",
    "get_marketplace_spy_provider",
    "list_registered_marketplace_spy_ids",
    "run_marketplace_spy_tick",
]
