"""Contrato para produtos ingeridos por workers de auto-mining (AM-1 complemento)."""

from __future__ import annotations

from datetime import datetime
from typing import Optional

from pydantic import BaseModel, Field


class MinedProductDraft(BaseModel):
    """Payload antes de persistir em `products` com source/external_url/mined_at."""

    name: str = Field(..., min_length=1, max_length=255)
    cost_usd: float = Field(..., gt=0)
    aliexpress_url: Optional[str] = None
    external_url: Optional[str] = None
    source: str = Field(..., min_length=1, max_length=64, description="ex.: aliexpress_hot, shopee_feed")
    mined_at: Optional[datetime] = None
    user_id: Optional[str] = Field(default=None, max_length=64)
