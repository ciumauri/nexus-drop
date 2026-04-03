"""Orquestrador e adaptadores de marketplace (singleton lazy) — partilhado entre FastAPI e workers Celery."""

from __future__ import annotations

import os
from functools import lru_cache
from typing import Any, Dict, Optional, Tuple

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


def build_meli_adapter_for_user(user_id: Optional[str]) -> Optional[MercadoLivreAdapter]:
    """Credenciais Meli: tabela Supabase `integrations` (platform=meli) se houver token; senão env (singleton)."""
    if user_id:
        from src.Infrastructure.External.supabase_integrations import fetch_integration_row

        row = fetch_integration_row(user_id, "meli")
        if row:
            s = row.get("settings") or {}
            if isinstance(s, dict):
                tok = str(s.get("access_token", "")).strip()
                if tok:
                    return MercadoLivreAdapter(
                        client_id=str(s.get("client_id", "") or "").strip(),
                        client_secret=str(s.get("client_secret", "") or "").strip(),
                        access_token=tok,
                    )
    return get_meli_adapter()


def _integration_settings(user_id: Optional[str], platform: str) -> Dict[str, Any]:
    if not user_id:
        return {}
    from src.Infrastructure.External.supabase_integrations import fetch_integration_row

    row = fetch_integration_row(user_id, platform)
    if not row:
        return {}
    s = row.get("settings")
    return s if isinstance(s, dict) else {}


def _str_setting(s: Dict[str, Any], *keys: str) -> str:
    for k in keys:
        v = s.get(k)
        if v is not None and str(v).strip():
            return str(v).strip()
    return ""


def build_amazon_adapter_for_user(user_id: Optional[str]) -> Optional[AmazonAdapter]:
    """SP-API: overlay de `integrations.amazon` sobre env (LWA + refresh + AWS)."""
    s = _integration_settings(user_id, "amazon")
    refresh = _str_setting(s, "refresh_token", "access_token") or (
        os.getenv("AMAZON_REFRESH_TOKEN") or ""
    ).strip()
    lwa_app = _str_setting(s, "lwa_app_id", "client_id") or (os.getenv("AMAZON_LWA_APP_ID") or "").strip()
    lwa_secret = _str_setting(s, "lwa_client_secret", "client_secret") or (
        os.getenv("AMAZON_LWA_CLIENT_SECRET") or ""
    ).strip()
    aws_key = _str_setting(s, "aws_access_key") or (os.getenv("AMAZON_AWS_ACCESS_KEY") or "").strip()
    aws_sec = _str_setting(s, "aws_secret_key") or (os.getenv("AMAZON_AWS_SECRET_KEY") or "").strip()
    role = _str_setting(s, "role_arn") or (os.getenv("AMAZON_ROLE_ARN") or "").strip()
    if not all([refresh, lwa_app, lwa_secret, aws_key, aws_sec, role]):
        return get_amazon_adapter()
    return AmazonAdapter(
        refresh_token=refresh,
        lwa_app_id=lwa_app,
        lwa_client_secret=lwa_secret,
        aws_access_key=aws_key,
        aws_secret_key=aws_sec,
        role_arn=role,
        marketplace_ids=["ATVPDKIKX0DER"],
    )


def resolve_shopee_for_publish(user_id: Optional[str]) -> Tuple[Optional[ShopeeAdapter], str]:
    """Par (adaptador, access_token) para chamadas à API Shopee (token vem de integrations ou env)."""
    s = _integration_settings(user_id, "shopee")
    partner_id = _str_setting(s, "partner_id", "client_id") or (
        os.getenv("SHOPEE_PARTNER_ID") or ""
    ).strip()
    partner_key = _str_setting(s, "partner_key", "client_secret") or (
        os.getenv("SHOPEE_PARTNER_KEY") or ""
    ).strip()
    token = _str_setting(s, "access_token", "shopee_access_token") or (
        os.getenv("SHOPEE_ACCESS_TOKEN") or ""
    ).strip()
    shop_raw = s.get("shop_id")
    shop_id: Optional[int] = None
    if shop_raw is not None and str(shop_raw).strip().isdigit():
        shop_id = int(str(shop_raw).strip())

    if partner_id and partner_key:
        return ShopeeAdapter(partner_id, partner_key, shop_id), token
    env_ad = get_shopee_adapter()
    return env_ad, token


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
