"""Registry plugável: novos canais via register_marketplace_spy_provider."""

from __future__ import annotations

from typing import List

import src.Application.Services.marketplace_spy  # noqa: F401 — regista stubs por defeito

from src.Application.Schemas.reverse_mining import MarketplaceTrendCandidate
from src.Application.Services.marketplace_spy.registry import (
    get_marketplace_spy_provider,
    list_registered_marketplace_spy_ids,
    register_marketplace_spy_provider,
)


def test_default_stubs_registered():
    ids = list_registered_marketplace_spy_ids()
    assert "meli_br" in ids
    assert "shopee_br" in ids
    assert "amazon_com_br" in ids
    assert "magalu_br" in ids


def test_get_meli_provider():
    p = get_marketplace_spy_provider("meli_br")
    assert p is not None
    c = p.collect_candidates()
    assert len(c) >= 1
    assert c[0].channel_id == "meli_br"


def test_register_extra_provider():
    class _Extra:
        provider_id = "extra_marketplace_xx"
        display_name = "Extra"

        def collect_candidates(self) -> List[MarketplaceTrendCandidate]:
            return [
                MarketplaceTrendCandidate(
                    channel_id=self.provider_id,
                    listing_title="x",
                    price_listing=1.0,
                )
            ]

    register_marketplace_spy_provider(_Extra())
    try:
        g = get_marketplace_spy_provider("extra_marketplace_xx")
        assert g is not None
        assert g.collect_candidates()[0].listing_title == "x"
    finally:
        import src.Application.Services.marketplace_spy.registry as reg

        reg._REGISTRY.pop("extra_marketplace_xx", None)
