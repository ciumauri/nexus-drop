"""Testes da heurística infer_primary_sins (incl. AVAREZA)."""

from src.Infrastructure.AI.ad_generator import AdGeneratorService


def test_infer_avareza_from_promo_text():
    order = AdGeneratorService.infer_primary_sins(
        "Fone Bluetooth",
        "https://aliexpress.com/flash-sale-promo-desconto",
    )
    assert "AVAREZA" in order
    assert order[0] == "AVAREZA"


def test_infer_preguica_automation():
    order = AdGeneratorService.infer_primary_sins(
        "Aspirador robô WiFi",
        "",
    )
    assert order[0] == "PREGUICA"


def test_infer_all_seven_sins_present():
    order = AdGeneratorService.infer_primary_sins("item genérico xyz", "")
    assert len(order) == 7
    assert set(order) == {
        "LUXURIA",
        "INVEJA",
        "SOBERBA",
        "AVAREZA",
        "IRA",
        "GULA",
        "PREGUICA",
    }
