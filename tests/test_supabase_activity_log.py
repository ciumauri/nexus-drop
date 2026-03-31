from unittest.mock import MagicMock, patch

from src.Infrastructure.External.supabase_activity_log import log_nexus_activity


def test_log_no_op_without_env(monkeypatch):
    monkeypatch.delenv("SUPABASE_URL", raising=False)
    monkeypatch.delenv("NEXT_PUBLIC_SUPABASE_URL", raising=False)
    monkeypatch.delenv("SUPABASE_SERVICE_ROLE_KEY", raising=False)
    assert log_nexus_activity("u1", "hello") is False


def test_log_no_op_empty_user():
    assert log_nexus_activity("", "hello") is False


def _mock_client_ok():
    inst = MagicMock()
    inst.__enter__ = MagicMock(return_value=inst)
    inst.__exit__ = MagicMock(return_value=False)
    resp = MagicMock()
    resp.is_success = True
    resp.status_code = 201
    inst.post.return_value = resp
    return inst


def test_log_success_calls_post(monkeypatch):
    monkeypatch.setenv("SUPABASE_URL", "https://xyz.supabase.co")
    monkeypatch.setenv("SUPABASE_SERVICE_ROLE_KEY", "key")
    mock_inst = _mock_client_ok()
    with patch("src.Infrastructure.External.supabase_activity_log.httpx.Client") as Client:
        Client.return_value = mock_inst
        ok = log_nexus_activity(
            "00000000-0000-0000-0000-000000000002",
            "Campanha gerada",
            "success",
            {"sin": "AVAREZA", "campaign_id": 3},
        )
    assert ok is True
    mock_inst.post.assert_called_once()
    args, kwargs = mock_inst.post.call_args
    assert args[0] == "https://xyz.supabase.co/rest/v1/activity_logs"
    body = kwargs["json"]
    assert body["level"] == "success"
    assert body["metadata"]["sin"] == "AVAREZA"


def test_log_invalid_level_normalized(monkeypatch):
    monkeypatch.setenv("SUPABASE_URL", "https://abc.supabase.co")
    monkeypatch.setenv("SUPABASE_SERVICE_ROLE_KEY", "srv")
    mock_inst = _mock_client_ok()
    with patch("src.Infrastructure.External.supabase_activity_log.httpx.Client") as Client:
        Client.return_value = mock_inst
        assert log_nexus_activity("00000000-0000-0000-0000-000000000001", "x", "bogus") is True
    body = mock_inst.post.call_args.kwargs["json"]
    assert body["level"] == "info"
