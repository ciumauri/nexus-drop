"""Orquestrador e adaptadores de marketplace (singleton lazy) — partilhado entre FastAPI e workers Celery."""

from __future__ import annotations

import os
from functools import lru_cache
from typing import Optional

from src.Application.Services.nexus_orchestrator import NexusOrchestrator
from src.Application.UseCases.publish_campaign_usecase import PublishCampaignUseCase
from src.Infrastructure.Marketplaces.amazon_adapter import AmazonAdapter
from src.Infrastructure.Marketplaces.meli_adapter import MercadoLivreAdapter
from src.Infrastructure.Marketplaces.shopee_adapter import ShopeeAdapter


@lru_cache(maxsize=1)
def get_meli_adapter() -> Optional[MercadoLivreAdapter]:
    if os.getenv("MELI_ACCESS_TOKEN"):
        return MercadoLivreAdapter(
            client_id=os.getenv("MELI_CLIENT_ID", ""),
            client_secret=os.getenv("MELI_CLIENT_SECRET", ""),
            access_token=os.getenv("MELI_ACCESS_TOKEN", ""),
        )
    return None


@lru_cache(maxsize=1)
def get_amazon_adapter() -> Optional[AmazonAdapter]:
    if all(
        [
            os.getenv("AMAZON_REFRESH_TOKEN"),
            os.getenv("AMAZON_LWA_APP_ID"),
            os.getenv("AMAZON_LWA_CLIENT_SECRET"),
        ]
    ):
        return AmazonAdapter(
            refresh_token=os.getenv("AMAZON_REFRESH_TOKEN", ""),
            lwa_app_id=os.getenv("AMAZON_LWA_APP_ID", ""),
            lwa_client_secret=os.getenv("AMAZON_LWA_CLIENT_SECRET", ""),
            aws_access_key=os.getenv("AMAZON_AWS_ACCESS_KEY"),
            aws_secret_key=os.getenv("AMAZON_AWS_SECRET_KEY"),
            role_arn=os.getenv("AMAZON_ROLE_ARN"),
            marketplace_ids=["ATVPDKIKX0DER"],
        )
    return None


@lru_cache(maxsize=1)
def get_shopee_adapter() -> Optional[ShopeeAdapter]:
    if os.getenv("SHOPEE_PARTNER_ID"):
        return ShopeeAdapter(
            partner_id=os.getenv("SHOPEE_PARTNER_ID", ""),
            partner_key=os.getenv("SHOPEE_PARTNER_KEY", ""),
        )
    return None


@lru_cache(maxsize=1)
def get_orchestrator() -> NexusOrchestrator:
    return NexusOrchestrator(
        gemini_api_key=os.getenv("GEMINI_API_KEY", "sua_key_aqui"),
        groq_api_key=os.getenv("GROQ_API_KEY"),
    )


@lru_cache(maxsize=1)
def get_publish_usecase() -> PublishCampaignUseCase:
    return PublishCampaignUseCase(
        meli_adapter=get_meli_adapter(),
        amazon_adapter=get_amazon_adapter(),
        shopee_adapter=get_shopee_adapter(),
    )
