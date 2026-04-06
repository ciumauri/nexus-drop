"""Valores numéricos em runtime: texto e JSON acidental `{parsedValue}` na env/DB."""

from __future__ import annotations

import pytest

from src.Infrastructure.Config.runtime_settings import (
    get_runtime_float,
    get_runtime_int,
    invalidate_runtime_settings_cache,
)


@pytest.fixture(autouse=True)
def _clear_runtime_cache():
    invalidate_runtime_settings_cache()
    yield
    invalidate_runtime_settings_cache()


def test_get_runtime_float_plain_and_json_parsed_value(monkeypatch: pytest.MonkeyPatch):
    monkeypatch.setenv("NEXUS_MINING_STUB_DEDUP_HOURS", "12.5")
    invalidate_runtime_settings_cache()
    assert get_runtime_float("NEXUS_MINING_STUB_DEDUP_HOURS", 20.0) == 12.5

    monkeypatch.setenv("NEXUS_MINING_STUB_DEDUP_HOURS", '{"parsedValue": 8}')
    invalidate_runtime_settings_cache()
    assert get_runtime_float("NEXUS_MINING_STUB_DEDUP_HOURS", 20.0) == 8.0


def test_get_runtime_int_json_parsed_value(monkeypatch: pytest.MonkeyPatch):
    monkeypatch.setenv(
        "NEXUS_MARKETPLACE_SPY_MAX_STUB_PERSISTS_PER_TICK",
        '{"parsedValue": 42}',
    )
    invalidate_runtime_settings_cache()
    assert get_runtime_int("NEXUS_MARKETPLACE_SPY_MAX_STUB_PERSISTS_PER_TICK", 200) == 42
