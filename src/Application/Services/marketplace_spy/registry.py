from __future__ import annotations

import logging
import re
from typing import Dict, Iterable, List, Optional, Set

from src.Application.Services.marketplace_spy.protocol import MarketplaceSpyProvider
from src.Infrastructure.Config.runtime_settings import get_runtime_str

logger = logging.getLogger(__name__)

_REGISTRY: Dict[str, MarketplaceSpyProvider] = {}


def register_marketplace_spy_provider(provider: MarketplaceSpyProvider) -> None:
    pid = provider.provider_id.strip().lower()
    if not pid or not re.match(r"^[a-z0-9][a-z0-9_\-]{0,62}$", pid):
        raise ValueError(f"provider_id invalid: {provider.provider_id!r}")
    if pid in _REGISTRY:
        logger.warning("marketplace_spy: replacing provider %s", pid)
    _REGISTRY[pid] = provider


def get_marketplace_spy_provider(provider_id: str) -> Optional[MarketplaceSpyProvider]:
    return _REGISTRY.get(provider_id.strip().lower())


def list_registered_marketplace_spy_ids() -> List[str]:
    return sorted(_REGISTRY.keys())


def _parse_channel_filter(raw: str) -> Set[str]:
    return {p.strip().lower() for p in raw.replace(";", ",").split(",") if p.strip()}


def iter_enabled_marketplace_spies() -> Iterable[MarketplaceSpyProvider]:
    raw = get_runtime_str("NEXUS_MARKETPLACE_SPY_CHANNELS", "all").strip().lower()
    if not raw or raw == "all":
        wanted: Optional[Set[str]] = None
    else:
        wanted = _parse_channel_filter(raw)
    for pid in sorted(_REGISTRY.keys()):
        if wanted is not None and pid not in wanted:
            continue
        yield _REGISTRY[pid]
