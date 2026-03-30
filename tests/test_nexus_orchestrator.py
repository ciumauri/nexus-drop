"""Testes do orquestrador com persistência desligada e câmbio mockado."""

from unittest.mock import patch

import pytest

from src.Application.Services.nexus_orchestrator import NexusOrchestrator


@pytest.fixture
def fixed_exchange_rates():
    """Evita Redis/API no ExchangeRateService."""

    def _rate(self, base: str = "USD", target: str = "BRL") -> float:
        if target == "BRL":
            return 5.5
        if target == "EUR":
            return 0.92
        return 1.0

    with patch(
        "src.Application.Services.nexus_orchestrator.ExchangeRateService.get_rate",
        new=_rate,
    ):
        yield


def test_generate_campaign_persist_off_returns_structure(fixed_exchange_rates):
    orch = NexusOrchestrator(gemini_api_key=None, groq_api_key=None)
    out = orch.generate_campaign(
        {
            "name": "Câmera segurança veicular",
            "cost_usd": 20.0,
            "aliexpress_url": "https://example.com/cam",
            "aliexpress_description": "Gravação loop HD proteção antifurto",
            "persist": False,
        }
    )
    assert "product" in out
    assert "copies" in out
    assert "image_prompts" in out
    assert "strategy" in out
    assert out["product"]["name"] == "Câmera segurança veicular"
    assert "USD" in out["product"]["prices"]
    ca = out["strategy"]["cognitive_arbitrage"]
    assert ca["pecado_primario"] in (
        "LUXURIA",
        "INVEJA",
        "SOBERBA",
        "AVAREZA",
        "IRA",
        "GULA",
        "PREGUICA",
    )
    assert "justificativa" in ca
    assert "temperatura_copy" in ca
    assert "primary_sins_ordered" in out["strategy"]
    assert out["strategy"]["primary_sins_ordered"][0] == ca["pecado_primario"]
    # 7 pecados × 4 passos
    assert len(out["copies"]) == 28


def test_generate_campaign_includes_campaign_id_only_when_persist_true(
    fixed_exchange_rates,
):
    orch = NexusOrchestrator(gemini_api_key=None, groq_api_key=None)
    out = orch.generate_campaign(
        {
            "name": "Teste persist off",
            "cost_usd": 1.0,
            "aliexpress_url": "",
            "persist": False,
        }
    )
    ca = out["strategy"]["cognitive_arbitrage"]
    assert "campaign_id" not in ca
    assert "product_id" not in ca
