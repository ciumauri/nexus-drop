from unittest.mock import MagicMock, patch

from src.Infrastructure import sh_quote_cache as sqc


def test_key_stable_for_same_url():
    a = sqc.quote_cache_key_for_url(" https://x.com/p ")
    b = sqc.quote_cache_key_for_url("https://x.com/p")
    assert a == b
    assert a.startswith("nexus:sh:quote:url:")


def test_get_set_json_roundtrip_mock():
    fake = MagicMock()
    fake.get.return_value = None
    fake.setex.return_value = True

    with patch.object(sqc, "_client", return_value=fake):
        assert sqc.quote_cache_set_json("k", {"price_usd": 12.5}, ttl_sec=60) is True
        fake.setex.assert_called_once()
        args = fake.setex.call_args[0]
        assert args[0] == "k"
        assert "12.5" in args[2]

    fake2 = MagicMock()
    fake2.get.return_value = '{"price_usd":9.99,"currency":"USD"}'
    with patch.object(sqc, "_client", return_value=fake2):
        assert sqc.quote_cache_get_json("k") == {"price_usd": 9.99, "currency": "USD"}


def test_get_returns_none_on_bad_json():
    fake = MagicMock()
    fake.get.return_value = "not-json"
    with patch.object(sqc, "_client", return_value=fake):
        assert sqc.quote_cache_get_json("k") is None
