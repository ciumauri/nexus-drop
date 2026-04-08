"""Proxy opcional da mineração (env)."""

from __future__ import annotations

import pytest

from src.Application.Services.marketplace_spy.mining_proxy import (
    mining_proxy_enabled,
    pick_http_proxy_url_for_urllib,
    pick_playwright_proxy,
)


def test_proxy_disabled_by_default(monkeypatch):
    monkeypatch.delenv("ENABLE_PROXY", raising=False)
    monkeypatch.delenv("NEXUS_MINING_PROXY_ENABLED", raising=False)
    monkeypatch.delenv("CUSTOM_PROXIES", raising=False)
    assert mining_proxy_enabled() is False
    assert pick_playwright_proxy() is None
    assert pick_http_proxy_url_for_urllib() is None


def test_pick_http_proxy_url_for_urllib(monkeypatch):
    monkeypatch.setenv("ENABLE_PROXY", "true")
    monkeypatch.setenv("CUSTOM_PROXIES", "http://u:p@10.0.0.1:8888")
    assert pick_http_proxy_url_for_urllib() == "http://u:p@10.0.0.1:8888"


def test_pick_playwright_proxy_parses_url(monkeypatch):
    monkeypatch.setenv("ENABLE_PROXY", "true")
    monkeypatch.setenv("CUSTOM_PROXIES", "http://u:p@10.0.0.1:8888")
    cfg = pick_playwright_proxy()
    assert cfg is not None
    assert cfg["server"] == "http://10.0.0.1:8888"
    assert cfg["username"] == "u"
    assert cfg["password"] == "p"
