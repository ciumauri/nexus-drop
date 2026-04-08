"""AM-2 stub: sem pipeline real, persistência demo é opt-in."""

from __future__ import annotations

from unittest.mock import patch

import pytest

from src.Application.Services.aliexpress_mining_stub import run_aliexpress_mining_scan_stub


def test_am2_stub_skips_when_persist_on_but_cost_zero(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(
        "src.Application.Services.aliexpress_mining_stub.get_runtime_bool",
        lambda key, *, default=False: True if key == "NEXUS_AM2_STUB_PERSIST" else default,
    )
    monkeypatch.setattr(
        "src.Application.Services.aliexpress_mining_stub.get_runtime_float",
        lambda key, default=0.0: 0.0 if key == "NEXUS_AM2_STUB_COST_USD" else default,
    )
    out = run_aliexpress_mining_scan_stub()
    assert out["stub_persist"] == "skipped"
    assert out["stub_persist_reason"] == "am2_stub_cost_missing"


def test_am2_stub_skips_persist_by_default(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(
        "src.Application.Services.aliexpress_mining_stub.get_runtime_bool",
        lambda key, *, default=False: False if key == "NEXUS_AM2_STUB_PERSIST" else default,
    )
    out = run_aliexpress_mining_scan_stub()
    assert out["status"] == "stub"
    assert out["stub_persist"] == "skipped"
    assert out["stub_persist_reason"] == "am2_stub_persist_off"
    assert "stub_product_id" not in out


def test_am2_stub_persist_when_flag_true(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(
        "src.Application.Services.aliexpress_mining_stub.get_runtime_bool",
        lambda key, *, default=False: True if key == "NEXUS_AM2_STUB_PERSIST" else default,
    )
    monkeypatch.setattr(
        "src.Application.Services.aliexpress_mining_stub.get_runtime_float",
        lambda key, default=0.0: 12.34 if key == "NEXUS_AM2_STUB_COST_USD" else default,
    )

    with patch(
        "src.Application.Services.aliexpress_mining_stub.try_persist_stub_mined_product",
        return_value={"mining_persist": "inserted", "stub_persist": "inserted", "stub_product_id": 42},
    ) as m:
        out = run_aliexpress_mining_scan_stub(requester_user_id="u1")

    m.assert_called_once()
    assert out["stub_product_id"] == 42
    assert out["stub_persist"] == "inserted"
