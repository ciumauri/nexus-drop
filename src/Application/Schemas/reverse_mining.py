"""Itens descobertos no **destino** (marketplaces) para mineração reversa → depois fonte (Ali, BR, …)."""

from __future__ import annotations

from typing import Optional

from pydantic import BaseModel, Field


class MarketplaceTrendCandidate(BaseModel):
    """
    `channel_id` identifica o adapter (ex.: meli_br, shopee_br, amazon_com_br, magalu_br).
    Novos marketplaces = novo provider registado no registry, sem alterar o orquestrador.
    """

    channel_id: str = Field(..., min_length=2, description="Chave estável do provider (registry).")
    listing_title: str = Field(..., min_length=1)
    listing_url: Optional[str] = None
    indicative_sold_30d: Optional[int] = Field(
        default=None,
        description="Volume indicativo quando a API o expuser.",
    )
    currency_listing: str = Field(default="BRL", max_length=8)
    price_listing: Optional[float] = Field(default=None, gt=0)
    image_url: Optional[str] = None
    is_trending: bool = True
    raw_metadata: Optional[dict] = Field(
        default=None,
        description="Payload bruto do canal (SKU interno, category_id, …) — não logar em massa em prod.",
    )
