from __future__ import annotations

from typing import List, Protocol, runtime_checkable

from src.Application.Schemas.reverse_mining import MarketplaceTrendCandidate


@runtime_checkable
class MarketplaceSpyProvider(Protocol):
    @property
    def provider_id(self) -> str:
        ...

    @property
    def display_name(self) -> str:
        ...

    def collect_candidates(self) -> List[MarketplaceTrendCandidate]:
        ...
