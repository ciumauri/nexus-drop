"""Gancho histórico AM-3: hoje delega no orquestrador multi-canal `marketplace_spy`.

O beat Celery mantém o nome `nexus.mining_shopee_tick` por compatibilidade; o trabalho inclui
Meli, Shopee, Amazon BR, Magalu (stubs) e qualquer provider adicional registrado.
"""

from __future__ import annotations

from typing import Any, Dict

from src.Application.Services.marketplace_spy import run_marketplace_spy_tick


def run_shopee_mining_scan_stub() -> Dict[str, Any]:
    """Invocado pelo worker Celery (`nexus.mining_shopee_tick`)."""
    return run_marketplace_spy_tick()
