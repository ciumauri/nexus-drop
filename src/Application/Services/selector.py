"""
Agente de Arbitragem Cognitiva: classifica o produto na matriz dos 7 pecados
antes da geração completa de copy (economia de tokens + decisão estratégica).
"""

from __future__ import annotations

import os
from typing import Literal, Optional, cast

from pydantic import BaseModel, Field

from src.Domain.Marketing.frameworks import EmotionalSins
from src.Infrastructure.AI.ad_generator import AdGeneratorService

try:
    from pydantic_ai import Agent
except ImportError:  # pragma: no cover
    Agent = None  # type: ignore[misc, assignment]

PecadoCapital = Literal[
    "LUXURIA",
    "INVEJA",
    "SOBERBA",
    "AVAREZA",
    "IRA",
    "GULA",
    "PREGUICA",
]


class SelectionResult(BaseModel):
    """Decisão estruturada do analista cognitivo."""

    pecado_primario: PecadoCapital = Field(
        ...,
        description="Pecado capital com maior potencial de CTR mobile / impulso.",
    )
    justificativa: str = Field(
        ...,
        max_length=1500,
        description="Por que este gatilho vence para este SKU e contexto mobile.",
    )
    temperatura_copy: float = Field(
        ...,
        ge=0.0,
        le=1.0,
        description="0.0 = tom mais frio/exclusivo; 1.0 = mais quente/agressivo.",
    )


def cognitive_selection_record(
    selection: SelectionResult, used_llm: bool, model_name: str
) -> dict:
    """Payload persistível em `products.cognitive_selection` / `campaigns.cognitive_selection`."""
    return {
        "pecado_primario": selection.pecado_primario,
        "justificativa": selection.justificativa,
        "temperatura_copy": selection.temperatura_copy,
        "selector_model": model_name,
        "selector_llm": used_llm,
    }


BUSINESS_RULES_TEXT = """
REGRAS DE NEGÓCIO (use como âncora; o produto pode exigir exceção bem fundamentada):

- PREGUICA: automação, robôs de limpeza, ergonomia, um toque resolve, esforço zero.
- IRA: segurança, dashcam, antifurto, proteção, sobrevivência, "basta de problema".
- GULA: cozinha gourmet, kits família, volume, combos, saciedade e abundância.
- AVAREZA: eletrônico com cara de "preço de erro", promoção relâmpago, levar vantagem.
- LUXURIA: estética sensorial, prazer visual/tátil, desejo de possuir algo belo.
- INVEJA: status, exclusividade, "os outros querem o que você tem".
- SOBERBA: elite, superioridade, não é para qualquer um, prova de nível.

Contexto: ~93% mobile, compra por impulso; escolha UM pecado primário com maior ROI esperado.
"""


SELECTOR_SYSTEM = f"""Você é um Analista de Arbitragem Global do Nexus Drop.
Analise título, descrição e URL do produto e escolha o pecado capital que maximiza CTR e conversão no mobile.

{BUSINESS_RULES_TEXT}

Responda apenas com o schema estruturado exigido (pecado_primario, justificativa, temperatura_copy).
A justificativa deve ser objetiva (2–5 frases), citando sinais do produto.
"""


def _heuristic_selection(
    product_title: str,
    description: str,
    url: str,
) -> SelectionResult:
    """Fallback sem LLM: mesma ordem heurística do AdGenerator + temperatura média."""
    ordered = AdGeneratorService.infer_primary_sins(
        f"{product_title} {description}".strip(), url
    )
    primary = ordered[0]
    temp = 0.75 if primary in ("IRA", "AVAREZA", "GULA") else 0.55
    if primary == "SOBERBA":
        temp = 0.35
    return SelectionResult(
        pecado_primario=cast(PecadoCapital, primary),
        justificativa=(
            f"Seleção heurística (sem LLM): prioridade '{primary}' pela matriz de palavras-chave "
            f"e regras PREGUICA/IRA/GULA/AVAREZA. Ordem sugerida: {', '.join(ordered[:4])}…"
        ),
        temperatura_copy=temp,
    )


class CognitiveArbitrageSelector:
    """Usa Pydantic AI + Gemini para classificar o produto; fallback heurístico se necessário."""

    def __init__(self, gemini_api_key: Optional[str] = None):
        self._gemini_api_key = gemini_api_key or os.getenv("GEMINI_API_KEY")
        self._model_name = os.getenv(
            "SELECTOR_GEMINI_MODEL",
            os.getenv("GEMINI_MODEL", "gemini-2.0-flash"),
        )
        self._agent = None
        if Agent and self._gemini_api_key:
            try:
                from pydantic_ai.models.google import GoogleModel
                from pydantic_ai.providers.google import GoogleProvider

                prov = GoogleProvider(api_key=self._gemini_api_key)
                gm = GoogleModel(self._model_name, provider=prov)
                self._agent = Agent(
                    gm,
                    output_type=SelectionResult,
                    instructions=SELECTOR_SYSTEM,
                )
            except Exception as e:
                print(f"Selector cognitivo (Gemini) indisponível: {e}")

    @property
    def model_name(self) -> str:
        return self._model_name

    @property
    def is_llm_ready(self) -> bool:
        return self._agent is not None

    def select(
        self,
        product_title: str,
        description: str = "",
        aliexpress_url: str = "",
    ) -> tuple[SelectionResult, bool]:
        """
        Retorna (SelectionResult, used_llm).
        """
        desc = (description or "").strip()
        url = (aliexpress_url or "").strip()
        title = (product_title or "").strip()

        if self._agent:
            user_prompt = f"""TÍTULO DO PRODUTO: {title}

DESCRIÇÃO (AliExpress ou fornecida pelo usuário):
{desc if desc else "(não informada — infira só pelo título e URL)"}

URL: {url if url else "(não informada)"}

Defina pecado_primario, justificativa e temperatura_copy (0=frio/exclusivo, 1=quente/agressivo)."""
            try:
                result = self._agent.run_sync(user_prompt)
                out = result.output
                if out.pecado_primario not in EmotionalSins.GATILHOS:
                    raise ValueError("pecado inválido")
                return out, True
            except Exception as e:
                print(f"Selector LLM falhou, usando heurística: {e}")

        return _heuristic_selection(title, desc, url), False


def merge_sin_order(pecado_primario: str, heuristic_order: list[str]) -> list[str]:
    """Coloca o pecado escolhido pelo agente em primeiro; mantém os demais sem duplicar."""
    rest = [s for s in heuristic_order if s != pecado_primario]
    if pecado_primario in EmotionalSins.GATILHOS:
        return [pecado_primario] + rest
    return heuristic_order
