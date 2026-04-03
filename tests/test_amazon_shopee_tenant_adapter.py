from unittest.mock import MagicMock, patch

from src.Infrastructure.Marketplaces.shopee_adapter import ShopeeAdapter
from src.nexus_runtime import (
    build_amazon_adapter_for_user,
    get_amazon_adapter,
    get_shopee_adapter,
    resolve_shopee_for_publish,
)


def test_amazon_tenant_overlay_calls_adapter_with_merged_creds(monkeypatch):
    monkeypatch.delenv("AMAZON_REFRESH_TOKEN", raising=False)
    get_amazon_adapter.cache_clear()
    assert get_amazon_adapter() is None

    with patch("src.nexus_runtime.AmazonAdapter") as MockA:
        MockA.return_value = MagicMock()
        with patch(
            "src.Infrastructure.External.supabase_integrations.fetch_integration_row",
            return_value={
                "settings": {
                    "client_id": "appid",
                    "client_secret": "sec",
                    "access_token": "reftok",
                    "aws_access_key": "AKIA",
                    "aws_secret_key": "SECRET",
                    "role_arn": "arn:aws:iam::1:role/x",
                },
                "is_active": True,
            },
        ):
            build_amazon_adapter_for_user("00000000-0000-0000-0000-000000000088")
    MockA.assert_called_once()
    kw = MockA.call_args.kwargs
    assert kw["refresh_token"] == "reftok"
    assert kw["lwa_app_id"] == "appid"
    assert kw["lwa_client_secret"] == "sec"
    assert kw["aws_access_key"] == "AKIA"


def test_shopee_tenant_partner_and_token(monkeypatch):
    monkeypatch.delenv("SHOPEE_PARTNER_ID", raising=False)
    get_shopee_adapter.cache_clear()
    assert get_shopee_adapter() is None

    with patch(
        "src.Infrastructure.External.supabase_integrations.fetch_integration_row",
        return_value={
            "settings": {
                "client_id": "99",
                "client_secret": "keysecret",
                "access_token": "shop-tok",
                "shop_id": 12,
            },
            "is_active": True,
        },
    ):
        ad, tok = resolve_shopee_for_publish("00000000-0000-0000-0000-000000000077")
    assert isinstance(ad, ShopeeAdapter)
    assert ad.partner_id == "99"
    assert ad.shop_id == 12
    assert tok == "shop-tok"


def test_shopee_missing_token_returns_empty_string(monkeypatch):
    monkeypatch.setenv("SHOPEE_PARTNER_ID", "1")
    monkeypatch.setenv("SHOPEE_PARTNER_KEY", "k")
    get_shopee_adapter.cache_clear()

    with patch(
        "src.Infrastructure.External.supabase_integrations.fetch_integration_row",
        return_value=None,
    ):
        ad, tok = resolve_shopee_for_publish("00000000-0000-0000-0000-000000000066")
    assert ad is not None
    assert tok == ""
