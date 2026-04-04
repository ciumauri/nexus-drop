from unittest.mock import patch

import pytest

from src.Application.Services import sh_quote_refresh as qr


def test_refresh_disabled(monkeypatch: pytest.MonkeyPatch):
    monkeypatch.delenv("NEXUS_SH_QUOTE_REFRESH_ENABLED", raising=False)
    assert qr.run_sh_quote_refresh_tick() == {"enabled": False}


def test_refresh_writes_cache(monkeypatch: pytest.MonkeyPatch):
    monkeypatch.setenv("NEXUS_SH_QUOTE_REFRESH_ENABLED", "1")
    monkeypatch.setenv("NEXUS_SH_QUOTE_HTTP_ENABLED", "1")
    url = "https://www.aliexpress.com/item/100500.html"
    with patch.object(qr, "collect_urls_for_published_products", return_value=[url]), patch.object(
        qr, "quote_cache_get_for_product_url", return_value=None
    ), patch.object(
        qr, "fetch_price_usd_for_url", return_value={"ok": True, "price_usd": 7.5, "html_len": 500}
    ), patch.object(
        qr, "quote_cache_set_for_product_url", return_value=True
    ) as mset:
        out = qr.run_sh_quote_refresh_tick()
    assert out["enabled"] is True
    assert out["cache_writes"] == 1
    mset.assert_called_once()
    call_kw = mset.call_args[0][1]
    assert call_kw["price_usd"] == 7.5


def test_refresh_activity_log_optional(monkeypatch: pytest.MonkeyPatch):
    monkeypatch.setenv("NEXUS_SH_QUOTE_REFRESH_ENABLED", "1")
    monkeypatch.setenv("NEXUS_SH_QUOTE_ACTIVITY_LOG", "1")
    monkeypatch.setenv("NEXUS_SH_QUOTE_HTTP_ENABLED", "1")
    recorded: list[tuple] = []
    monkeypatch.setattr(
        "src.Application.Services.sh_quote_refresh.log_nexus_activity",
        lambda *a, **kw: recorded.append((a, kw)) or True,
    )
    url = "https://www.aliexpress.com/item/100500.html"
    with patch.object(qr, "collect_urls_for_published_products", return_value=[url]), patch.object(
        qr, "quote_cache_get_for_product_url", return_value=None
    ), patch.object(
        qr, "fetch_price_usd_for_url", return_value={"ok": True, "price_usd": 2.0}
    ), patch.object(qr, "quote_cache_set_for_product_url", return_value=True), patch.object(
        qr, "published_owner_ids_for_supplier_url", return_value={"tenant-z"}
    ):
        out = qr.run_sh_quote_refresh_tick()
    assert out["cache_writes"] == 1
    assert out.get("activity_log_events") == 1
    assert len(recorded) == 1
    assert recorded[0][0][0] == "tenant-z"
    assert "SH-2" in recorded[0][0][1]
