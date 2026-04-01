from unittest.mock import patch

from src.Infrastructure.Marketplaces.meli_adapter import MercadoLivreAdapter
from src.nexus_runtime import build_meli_adapter_for_user, get_meli_adapter


def test_build_meli_falls_back_to_env_when_no_user(monkeypatch):
    monkeypatch.setenv("MELI_ACCESS_TOKEN", "tok")
    monkeypatch.setenv("MELI_CLIENT_ID", "cid")
    monkeypatch.setenv("MELI_CLIENT_SECRET", "sec")
    get_meli_adapter.cache_clear()
    a = build_meli_adapter_for_user(None)
    assert isinstance(a, MercadoLivreAdapter)
    assert a.access_token == "tok"


def test_build_meli_uses_supabase_when_token_present(monkeypatch):
    monkeypatch.delenv("MELI_ACCESS_TOKEN", raising=False)
    get_meli_adapter.cache_clear()
    assert get_meli_adapter() is None

    with patch(
        "src.Infrastructure.External.supabase_integrations.fetch_integration_row",
        return_value={
            "settings": {
                "client_id": "u1",
                "client_secret": "u2",
                "access_token": "tenant-tok",
            },
            "is_active": True,
        },
    ):
        a = build_meli_adapter_for_user("00000000-0000-0000-0000-000000000099")
    assert isinstance(a, MercadoLivreAdapter)
    assert a.access_token == "tenant-tok"
    assert a.client_id == "u1"
