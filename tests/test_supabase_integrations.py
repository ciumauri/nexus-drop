from unittest.mock import MagicMock, patch

from src.Infrastructure.External.supabase_integrations import (
    PLATFORMS,
    fetch_integration_row,
    list_integrations_masked,
    upsert_integration,
)


def test_list_none_without_env(monkeypatch):
    monkeypatch.delenv("SUPABASE_URL", raising=False)
    monkeypatch.delenv("NEXT_PUBLIC_SUPABASE_URL", raising=False)
    monkeypatch.delenv("SUPABASE_SERVICE_ROLE_KEY", raising=False)
    assert list_integrations_masked("00000000-0000-0000-0000-000000000001") is None


def test_list_empty_user(monkeypatch):
    monkeypatch.setenv("SUPABASE_URL", "https://x.supabase.co")
    monkeypatch.setenv("SUPABASE_SERVICE_ROLE_KEY", "k")
    assert list_integrations_masked("") == []


def test_platforms_cover_saas_ddl():
    assert PLATFORMS == {"meli", "amazon", "shopee"}


def _mock_get(json_body, ok=True):
    inst = MagicMock()
    inst.__enter__ = MagicMock(return_value=inst)
    inst.__exit__ = MagicMock(return_value=False)
    resp = MagicMock()
    resp.is_success = ok
    resp.json.return_value = json_body
    inst.get.return_value = resp
    return inst


def test_list_masked_merges_three_platforms(monkeypatch):
    monkeypatch.setenv("SUPABASE_URL", "https://z.supabase.co")
    monkeypatch.setenv("SUPABASE_SERVICE_ROLE_KEY", "srv")
    body = [
        {
            "platform": "meli",
            "is_active": True,
            "updated_at": "2026-01-01T00:00:00Z",
            "settings": {"client_id": "a", "client_secret": "b", "access_token": "c"},
        }
    ]
    mock_inst = _mock_get(body)
    with patch("src.Infrastructure.External.supabase_integrations.httpx.Client") as Client:
        Client.return_value = mock_inst
        out = list_integrations_masked("00000000-0000-0000-0000-000000000099")
    assert out is not None
    assert len(out) == 3
    meli = next(x for x in out if x["platform"] == "meli")
    assert meli["configured"]["has_client_id"] is True
    amz = next(x for x in out if x["platform"] == "amazon")
    assert amz["configured"]["has_client_id"] is False


def test_fetch_row(monkeypatch):
    monkeypatch.setenv("SUPABASE_URL", "https://z.supabase.co")
    monkeypatch.setenv("SUPABASE_SERVICE_ROLE_KEY", "srv")
    mock_inst = _mock_get([{"settings": {"x": 1}, "is_active": False}])
    with patch("src.Infrastructure.External.supabase_integrations.httpx.Client") as Client:
        Client.return_value = mock_inst
        row = fetch_integration_row("00000000-0000-0000-0000-000000000099", "meli")
    assert row["is_active"] is False
    assert row["settings"] == {"x": 1}


def test_upsert_post(monkeypatch):
    monkeypatch.setenv("SUPABASE_URL", "https://z.supabase.co")
    monkeypatch.setenv("SUPABASE_SERVICE_ROLE_KEY", "srv")
    inst = MagicMock()
    inst.__enter__ = MagicMock(return_value=inst)
    inst.__exit__ = MagicMock(return_value=False)
    resp = MagicMock()
    resp.is_success = True
    inst.post.return_value = resp
    with patch("src.Infrastructure.External.supabase_integrations.httpx.Client") as Client:
        Client.return_value = inst
        ok = upsert_integration(
            "00000000-0000-0000-0000-000000000001",
            "meli",
            {"client_id": "x"},
            True,
        )
    assert ok is True
    args, kwargs = inst.post.call_args
    assert "on_conflict=user_id,platform" in args[0]
    assert kwargs["json"]["platform"] == "meli"
