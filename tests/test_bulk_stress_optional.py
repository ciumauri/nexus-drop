"""
Stress opcional BP-5: N=50 itens com mocks (sem IA/DB).

Correr: RUN_BULK_STRESS=1 pytest tests/test_bulk_stress_optional.py -q
Ou: make test-stress
"""

from __future__ import annotations

import os
from unittest.mock import MagicMock

import pytest

import src.Application.Services.bulk_campaign_service as bulk_campaign_service
from src.Application.Services.bulk_campaign_service import run_bulk_for_products


pytestmark = [
    pytest.mark.stress,
    pytest.mark.skipif(
        os.getenv("RUN_BULK_STRESS") != "1",
        reason="Stress opcional: definir RUN_BULK_STRESS=1",
    ),
]


@pytest.fixture
def no_activity_log(monkeypatch):
    monkeypatch.setattr(
        bulk_campaign_service,
        "log_nexus_activity",
        lambda *args, **kwargs: None,
    )


def _mock_orchestrator():
    orch = MagicMock()

    def _gen(payload):
        pid = payload["existing_product_id"]
        return {
            "strategy": {"cognitive_arbitrage": {"campaign_id": int(pid)}},
            "product": {
                "name": "Stress",
                "cost_usd": 1.0,
                "prices": {"USD": 2.0},
                "aliexpress_url": "https://example.com/p",
            },
            "copies": {
                "LUXURIA_1": {
                    "headline_mobile": "h",
                    "body_text": "b",
                    "cta_text": "c",
                }
            },
        }

    orch.generate_campaign.side_effect = _gen
    return orch


def test_bulk_stress_n50_sequential(monkeypatch, no_activity_log):
    monkeypatch.setattr(bulk_campaign_service, "BULK_MAX_ITEMS", 50)
    monkeypatch.setenv("NEXUS_BULK_CONCURRENCY", "1")

    orch = _mock_orchestrator()
    pub = MagicMock()

    ids = list(range(1, 51))
    summary = run_bulk_for_products(
        user_id="stress-user",
        product_ids=ids,
        target_markets=["MELI"],
        publish=False,
        orchestrator=orch,
        publish_usecase=pub,
    )

    assert len(summary.results) == 50
    assert summary.ok_count == 50
    assert orch.generate_campaign.call_count == 50
