"""Stubs por canal — substituir por integrações reais (API, parceiro, feed).

Cada classe é um adapter: novos marketplaces = nova classe + registo.
"""

from __future__ import annotations

from typing import List

from src.Application.Schemas.reverse_mining import MarketplaceTrendCandidate


class StubMeliSpy:
    provider_id = "meli_br"
    display_name = "Mercado Livre (Brasil)"

    def collect_candidates(self) -> List[MarketplaceTrendCandidate]:
        return [
            MarketplaceTrendCandidate(
                channel_id=self.provider_id,
                listing_title="Fone Bluetooth TWS ANC — ranking categoria Áudio (stub)",
                listing_url="https://stub.nexus-drop.invalid/meli/item/mlb-demo-1",
                indicative_sold_30d=1200,
                price_listing=149.90,
                is_trending=True,
            )
        ]


class StubShopeeSpy:
    provider_id = "shopee_br"
    display_name = "Shopee (Brasil)"

    def collect_candidates(self) -> List[MarketplaceTrendCandidate]:
        return [
            MarketplaceTrendCandidate(
                channel_id=self.provider_id,
                listing_title="Smartwatch Pressão Bluetooth — tendência Shopee BR (stub)",
                listing_url="https://stub.nexus-drop.invalid/shopee/br/trend-1",
                indicative_sold_30d=520,
                price_listing=89.90,
                is_trending=True,
            )
        ]


class StubAmazonBrSpy:
    provider_id = "amazon_com_br"
    display_name = "Amazon.com.br"

    def collect_candidates(self) -> List[MarketplaceTrendCandidate]:
        return [
            MarketplaceTrendCandidate(
                channel_id=self.provider_id,
                listing_title="Kit fitness elásticos bestseller esportes (stub)",
                listing_url="https://stub.nexus-drop.invalid/amazon-br/dp/B00STUB",
                indicative_sold_30d=340,
                price_listing=79.00,
                is_trending=True,
            )
        ]


class StubMagaluSpy:
    provider_id = "magalu_br"
    display_name = "Magazine Luiza (Brasil)"

    def collect_candidates(self) -> List[MarketplaceTrendCandidate]:
        return [
            MarketplaceTrendCandidate(
                channel_id=self.provider_id,
                listing_title="Air fryer digital 4L — destaque vitrine (stub)",
                listing_url="https://stub.nexus-drop.invalid/magalu/prod-stub-1",
                indicative_sold_30d=210,
                price_listing=399.00,
                is_trending=True,
            )
        ]


def register_all_stub_providers() -> None:
    from src.Application.Services.marketplace_spy.registry import register_marketplace_spy_provider

    for cls in (StubMeliSpy, StubShopeeSpy, StubAmazonBrSpy, StubMagaluSpy):
        register_marketplace_spy_provider(cls())
