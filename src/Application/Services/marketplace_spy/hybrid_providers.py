"""Providers híbridos: modo `stub` (testes/CI) ou `http` (mineração real nos 4 canais BR)."""

from __future__ import annotations

import logging
from typing import Callable, List

from src.Application.Schemas.reverse_mining import MarketplaceTrendCandidate
from src.Application.Services.marketplace_spy.http_spies import HTTP_COLLECTORS
from src.Application.Services.marketplace_spy.stub_providers import (
    StubAmazonBrSpy,
    StubMagaluSpy,
    StubMeliSpy,
    StubShopeeSpy,
)
from src.Infrastructure.Config.runtime_settings import get_runtime_str

logger = logging.getLogger(__name__)


def _mode_is_stub() -> bool:
    return get_runtime_str("NEXUS_MARKETPLACE_SPY_MODE", "http").strip().lower() == "stub"


class _HybridSpy:
    __slots__ = ("_pid", "_display", "_stub_factory", "_http_fn")

    def __init__(
        self,
        provider_id: str,
        display_name: str,
        stub_factory: Callable[[], object],
        http_fn: Callable[[], List[MarketplaceTrendCandidate]],
    ) -> None:
        self._pid = provider_id
        self._display = display_name
        self._stub_factory = stub_factory
        self._http_fn = http_fn

    @property
    def provider_id(self) -> str:
        return self._pid

    @property
    def display_name(self) -> str:
        return self._display

    def collect_candidates(self) -> List[MarketplaceTrendCandidate]:
        if _mode_is_stub():
            stub = self._stub_factory()
            return stub.collect_candidates()  # type: ignore[no-any-return]
        try:
            got = self._http_fn()
            if got:
                return got
        except Exception:
            logger.exception("hybrid_spy http falhou channel=%s", self._pid)
        return []


def register_all_hybrid_providers() -> None:
    from src.Application.Services.marketplace_spy.registry import register_marketplace_spy_provider

    specs = [
        ("meli_br", StubMeliSpy, HTTP_COLLECTORS["meli_br"]),
        ("shopee_br", StubShopeeSpy, HTTP_COLLECTORS["shopee_br"]),
        ("amazon_com_br", StubAmazonBrSpy, HTTP_COLLECTORS["amazon_com_br"]),
        ("magalu_br", StubMagaluSpy, HTTP_COLLECTORS["magalu_br"]),
    ]
    for pid, stub_cls, http_fn in specs:
        stub_i = stub_cls()
        register_marketplace_spy_provider(
            _HybridSpy(
                provider_id=pid,
                display_name=stub_i.display_name,
                stub_factory=stub_cls,
                http_fn=http_fn,
            )
        )
