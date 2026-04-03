"""Testes do agente de arbitragem cognitiva (selector)."""

import pytest
from pydantic import ValidationError

from src.Application.Services.selector import (
    CognitiveArbitrageSelector,
    SelectionResult,
    cognitive_selection_record,
    merge_sin_order,
    _heuristic_selection,
)


def test_merge_sin_order_puts_primary_first():
    order = merge_sin_order("IRA", ["LUXURIA", "INVEJA", "IRA", "GULA"])
    assert order[0] == "IRA"
    assert "IRA" not in order[1:]
    assert set(order) == {"LUXURIA", "INVEJA", "IRA", "GULA"}


def test_merge_sin_order_unknown_primary_keeps_heuristic():
    order = merge_sin_order("INVALID", ["A", "B"])
    assert order == ["A", "B"]


def test_cognitive_selection_record_shape():
    r = SelectionResult(
        pecado_primario="GULA",
        justificativa="Kit cozinha volume.",
        temperatura_copy=0.6,
    )
    d = cognitive_selection_record(r, True, "gemini-test")
    assert d["pecado_primario"] == "GULA"
    assert d["selector_llm"] is True
    assert d["selector_model"] == "gemini-test"
    assert d["temperatura_copy"] == 0.6


def test_selection_result_validation():
    r = SelectionResult(
        pecado_primario="PREGUICA",
        justificativa="Automação reduz trabalho manual.",
        temperatura_copy=0.8,
    )
    assert r.temperatura_copy == 0.8


def test_selection_result_temperatura_bounds():
    with pytest.raises(ValidationError):
        SelectionResult(
            pecado_primario="LUXURIA",
            justificativa="x",
            temperatura_copy=1.5,
        )


def test_heuristic_robot_prioritizes_preguica():
    r = _heuristic_selection(
        "Smart robot vacuum cleaner",
        "Automatic charging dock",
        "",
    )
    assert r.pecado_primario == "PREGUICA"
    assert 0.0 <= r.temperatura_copy <= 1.0


def test_heuristic_security_prioritizes_ira():
    r = _heuristic_selection(
        "Dashcam 4K car security",
        "Night vision CCTV",
        "",
    )
    assert r.pecado_primario == "IRA"


def test_heuristic_flash_sale_avareza():
    r = _heuristic_selection(
        "Estojo colorido",
        "Black Friday flash sale 70% off limited time desconto",
        "",
    )
    assert r.pecado_primario == "AVAREZA"


def test_selector_without_key_uses_heuristic():
    sel = CognitiveArbitrageSelector(gemini_api_key=None)
    assert sel.is_llm_ready is False
    out, used_llm = sel.select("Robot mop automatic", "", "")
    assert used_llm is False
    assert out.pecado_primario == "PREGUICA"
