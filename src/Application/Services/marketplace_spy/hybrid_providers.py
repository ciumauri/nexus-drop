"""Providers híbridos: modo `stub` (testes/CI) ou `playwright` (mineração real no worker/API)."""

from __future__ import annotations

from typing import Callable, List

from src.Application.Schemas.reverse_mining import MarketplaceTrendCandidate
from src.Application.Services.marketplace_spy.mode import marketplace_spy_mode_is_stub
from src.Application.Services.marketplace_spy.stub_providers import (
    StubAmazonBrSpy,
    StubMagaluSpy,
    StubMeliSpy,
    StubShopeeSpy,
)


class _HybridSpy:
    __slots__ = ("_pid", "_display", "_stub_factory")

    def __init__(
        self,
        provider_id: str,
        display_name: str,
        stub_factory: Callable[[], object],
    ) -> None:
        self._pid = provider_id
        self._display = display_name
        self._stub_factory = stub_factory

    @property
    def provider_id(self) -> str:
        return self._pid

    @property
    def display_name(self) -> str:
        return self._display

    def collect_candidates(self) -> List[MarketplaceTrendCandidate]:
        if marketplace_spy_mode_is_stub():
            stub = self._stub_factory()
            return stub.collect_candidates()  # type: ignore[no-any-return]
        return []


def register_all_hybrid_providers() -> None:
    from src.Application.Services.marketplace_spy.registry import register_marketplace_spy_provider

    specs = [
        ("meli_br", StubMeliSpy),
        ("shopee_br", StubShopeeSpy),
        ("amazon_com_br", StubAmazonBrSpy),
        ("magalu_br", StubMagaluSpy),
    ]
    for pid, stub_cls in specs:
        stub_i = stub_cls()
        register_marketplace_spy_provider(
            _HybridSpy(
                provider_id=pid,
                display_name=stub_i.display_name,
                stub_factory=stub_cls,
            )
        )
