"""Modelos Pydantic para geração de copy via Pydantic AI."""

from dataclasses import dataclass
from typing import List

from pydantic import BaseModel, Field


class MobileCopyOutput(BaseModel):
    """Copy mobile validada pelo Pydantic AI (o prompt pede limites; sem max_length rígido para evitar falha se o modelo extrapolar)."""

    headline_mobile: str = Field(
        ...,
        description="Título curto para feed mobile (mirar ≤40 caracteres).",
    )
    body_text: str = Field(
        ...,
        description="Corpo do anúncio (mirar ≤125 caracteres).",
    )
    cta_text: str = Field(
        ...,
        description="CTA imperativo e curto.",
    )


@dataclass(frozen=True)
class CopyGenDeps:
    """Dependências injetadas nas instruções dinâmicas do agente."""

    system_rules: str
