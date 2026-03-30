from __future__ import annotations

import os
from typing import Any, Dict, List, Optional

from src.Domain.Marketing.frameworks import EmotionalSins
from src.Infrastructure.AI.copy_models import CopyGenDeps, MobileCopyOutput

try:
    from pydantic_ai import Agent, RunContext
    from pydantic_ai.settings import ModelSettings
except ImportError:  # pragma: no cover
    Agent = None  # type: ignore[misc, assignment]
    RunContext = None  # type: ignore[misc, assignment]
    ModelSettings = None  # type: ignore[misc, assignment]


def _build_copy_agent(model: Any) -> Any:
    """Agente com saída estruturada e regras por pecado via deps."""
    agent = Agent(
        model,
        deps_type=CopyGenDeps,
        output_type=MobileCopyOutput,
        instructions=(
            "Você é especialista em copywriting para dropshipping mobile-first (93% mobile). "
            "Obedeça as regras detalhadas nas instruções dinâmicas. "
            "Sem clichês ('incrível', 'revolucionário'). CTA claro."
        ),
    )

    @agent.instructions
    def inject_framework_rules(ctx: RunContext[CopyGenDeps]) -> str:
        return ctx.deps.system_rules

    return agent


class AdGeneratorService:
    """Geração de anúncios com Pydantic AI (Groq + Google Gemini), saída validada."""

    def __init__(self, gemini_api_key: str = None, groq_api_key: str = None):
        self.gemini_api_key = gemini_api_key or os.getenv("GEMINI_API_KEY")
        self.groq_api_key = groq_api_key or os.getenv("GROQ_API_KEY")
        self._gemini_model_name = os.getenv("GEMINI_MODEL", "gemini-2.0-flash")
        self._groq_model_name = os.getenv("GROQ_MODEL", "llama-3.1-8b-instant")

        self._agent_groq: Any = None
        self._agent_google: Any = None

        if Agent is None:
            print(
                "Pacote 'pydantic-ai' não instalado. Rode: pip install pydantic-ai"
            )
        else:
            if self.groq_api_key:
                try:
                    from pydantic_ai.models.groq import GroqModel
                    from pydantic_ai.providers.groq import GroqProvider

                    gq = GroqModel(
                        self._groq_model_name,
                        provider=GroqProvider(api_key=self.groq_api_key),
                    )
                    self._agent_groq = _build_copy_agent(gq)
                except Exception as e:
                    print(f"Groq (Pydantic AI) indisponível: {e}")

            if self.gemini_api_key:
                try:
                    from pydantic_ai.models.google import GoogleModel
                    from pydantic_ai.providers.google import GoogleProvider

                    prov = GoogleProvider(api_key=self.gemini_api_key)
                    gm = GoogleModel(self._gemini_model_name, provider=prov)
                    self._agent_google = _build_copy_agent(gm)
                except Exception as e:
                    print(f"Gemini (Pydantic AI) indisponível: {e}")

        self.preferred_ai = "groq" if self._agent_groq else "gemini"

    @staticmethod
    def infer_primary_sins(product_name: str, aliexpress_url: str = "") -> List[str]:
        text = f"{product_name} {aliexpress_url}".lower()
        prioritized: List[str] = []

        automation_kw = (
            "autom", "automa", "smart", "robot", "robô", "wifi", "wi-fi",
            "alexa", "google home", "vácuo", "vacuo", "sensor", "programá",
            "programa", "timer", "wireless", "carregador sem fio", "limpador",
            "aspirador", "mop", "self-cleaning", "iot", "hub ", "plug inteligente",
        )
        security_kw = (
            "segur", "prote", "alarm", "câmera", "camera", "cctv", "trava",
            "antifurto", "defesa", "tactical", "colete", "lanterna tática",
            "gravador", "rastreador", "gps veicular", "cadeado",
        )
        gula_kw = (
            "food", "snack", "kit ", "pack", "combo", "café", "cafe", "wine",
            "bebida", "garrafa", "suplement", "whey", "protein", "cozinha",
            "comida", "lanche", "chocolate", "tempero", "condimento", "bulk",
        )

        if any(k in text for k in automation_kw):
            prioritized.append("PREGUICA")
        if any(k in text for k in security_kw):
            prioritized.append("IRA")
        if any(k in text for k in gula_kw):
            prioritized.append("GULA")

        avareza_kw = (
            "flash", "sale", "desconto", "promo", "liquid", "oferta", "clearance",
            "limited time", "preço de erro", "mega sale", "black friday", "cupom",
            "promoção", "off ", "% off", "deal",
        )
        if any(k in text for k in avareza_kw):
            prioritized.append("AVAREZA")

        rest = [s for s in EmotionalSins.GATILHOS.keys() if s not in prioritized]
        return prioritized + rest

    @staticmethod
    def _sin_tone_instruction(sin: str) -> str:
        extra = {
            "IRA": (
                'Use tom de "Basta!" e "Pare de ser enganado". '
                "Foque na solução definitiva e na proteção contra frustração."
            ),
            "GULA": (
                "Use adjetivos que remetam a volume, transbordamento e satisfação completa; "
                "combos e abundância sem culpa."
            ),
            "PREGUICA": (
                'Foque em "aperte um botão e esqueça". '
                "Prometa o fim do trabalho braçal, conforto extremo e ganho de tempo."
            ),
        }
        return extra.get(sin, "")

    def _build_system_rules(self, sin: str, style: str = "performance") -> str:
        base_perf = """
REGRAS ESSENCIAIS:
1. Mobile-first: título curto (mirar ≤40 caracteres), corpo mirar ≤125 caracteres.
2. Gatilhos dos 7 pecados capitais quando aplicável.
3. Linguagem direta, sem clichês.
4. CTA claro.

INSTRUÇÕES POR GATILHO (quando for o gatilho da rodada):
- IRA: tom "Basta!" e "Pare de ser enganado"; solução definitiva.
- GULA: volume, transbordamento, satisfação completa.
- PREGUICA: "aperte um botão e esqueça"; fim do trabalho braçal.
"""
        base_psych = """
REGRAS DE OURO:
1. 93% mobile: frases curtas, impacto imediato.
2. Não implorar pela venda.
3. Cold reading das dores.
4. Sem 'descubra', 'incrível'.

INSTRUÇÕES POR GATILHO:
- IRA: "Basta!" / "Pare de ser enganado"; solução definitiva.
- GULA: volume, transbordamento, satisfação completa.
- PREGUICA: um botão e pronto; fim do esforço manual.
"""
        base = base_perf if style == "performance" else base_psych
        tone = self._sin_tone_instruction(sin)
        gatilho_desc = EmotionalSins.GATILHOS.get(sin, "")
        if tone:
            return f"{base}\nGATILHO ATUAL ({sin}): {gatilho_desc}\nREFORÇO DE TOM: {tone}"
        return f"{base}\nGATILHO ATUAL ({sin}): {gatilho_desc}"

    def _build_user_prompt(
        self,
        product_name: str,
        step: int,
        sin: str,
        region: str,
        primary_sins: List[str],
    ) -> str:
        top = ", ".join(primary_sins[:3])
        return f"""
PRODUTO: {product_name}
PASSO DO FRAMEWORK (Impulse): {step}
GATILHO DESTA VARIAÇÃO: {sin}
REGIÃO: {region}

PECADOS PRIORITÁRIOS PARA ESTE PRODUTO (mais aderentes primeiro): {", ".join(primary_sins)}
Destaque especial se este gatilho ({sin}) estiver entre os três primeiros: {top}

Gere uma única variante de copy otimizada para celular.
"""

    def _run_agent(
        self,
        agent: Any,
        *,
        system_rules: str,
        user_prompt: str,
        product_name: str,
        sin: str,
        temperatura_copy: Optional[float] = None,
    ) -> Dict[str, str]:
        if agent is None:
            return self._fallback_copy(product_name, sin)
        try:
            deps = CopyGenDeps(system_rules=system_rules)
            model_settings = None
            if temperatura_copy is not None and ModelSettings is not None:
                t = max(0.0, min(1.0, float(temperatura_copy)))
                model_settings = ModelSettings(temperature=0.2 + 0.8 * t)
            result = agent.run_sync(
                user_prompt,
                deps=deps,
                model_settings=model_settings,
            )
            return result.output.model_dump()
        except Exception as e:
            print(f"Erro Pydantic AI: {e}")
            return self._fallback_copy(product_name, sin)

    def generate_copy(
        self,
        product_name: str,
        step: int,
        sin: str,
        region: str = "LATAM",
        ai_provider: str = None,
        aliexpress_url: str = "",
        primary_sins: Optional[List[str]] = None,
        temperatura_copy: Optional[float] = None,
    ) -> Dict[str, str]:
        provider = ai_provider or self.preferred_ai
        pri = primary_sins if primary_sins is not None else self.infer_primary_sins(
            product_name, aliexpress_url
        )

        use_groq_first = provider == "groq" and self._agent_groq
        use_gem_first = provider == "gemini" and self._agent_google

        if use_groq_first:
            rules = self._build_system_rules(sin, "performance")
            up = self._build_user_prompt(product_name, step, sin, region, pri)
            return self._run_agent(
                self._agent_groq,
                system_rules=rules,
                user_prompt=up,
                product_name=product_name,
                sin=sin,
                temperatura_copy=temperatura_copy,
            )
        if use_gem_first:
            rules = self._build_system_rules(sin, "psych")
            up = self._build_user_prompt(product_name, step, sin, region, pri)
            return self._run_agent(
                self._agent_google,
                system_rules=rules,
                user_prompt=up,
                product_name=product_name,
                sin=sin,
                temperatura_copy=temperatura_copy,
            )
        if provider == "groq" and self._agent_google:
            rules = self._build_system_rules(sin, "psych")
            up = self._build_user_prompt(product_name, step, sin, region, pri)
            return self._run_agent(
                self._agent_google,
                system_rules=rules,
                user_prompt=up,
                product_name=product_name,
                sin=sin,
                temperatura_copy=temperatura_copy,
            )
        if self._agent_groq:
            rules = self._build_system_rules(sin, "performance")
            up = self._build_user_prompt(product_name, step, sin, region, pri)
            return self._run_agent(
                self._agent_groq,
                system_rules=rules,
                user_prompt=up,
                product_name=product_name,
                sin=sin,
                temperatura_copy=temperatura_copy,
            )
        if self._agent_google:
            rules = self._build_system_rules(sin, "psych")
            up = self._build_user_prompt(product_name, step, sin, region, pri)
            return self._run_agent(
                self._agent_google,
                system_rules=rules,
                user_prompt=up,
                product_name=product_name,
                sin=sin,
                temperatura_copy=temperatura_copy,
            )
        return self._fallback_copy(product_name, sin)

    def generate_multiple_variations(
        self,
        product_name: str,
        step: int,
        sin: str,
        count: int = 3,
        ai_provider: str = None,
        temperatura_copy: Optional[float] = None,
    ) -> List[Dict[str, Any]]:
        provider = ai_provider or self.preferred_ai
        pri = self.infer_primary_sins(product_name, "")
        variations: List[Dict[str, str]] = []

        agent = None
        style = "performance"
        if provider == "groq" and self._agent_groq:
            agent = self._agent_groq
        elif self._agent_google:
            agent = self._agent_google
            style = "psych"
        elif self._agent_groq:
            agent = self._agent_groq

        if agent is None:
            return [self._fallback_copy(product_name, sin) for _ in range(count)]

        rules = self._build_system_rules(sin, style)
        for i in range(count):
            user_prompt = f"""
{self._build_user_prompt(product_name, step, sin, "LATAM", pri)}
Variação {i + 1} de {count}: seja criativa e distinta das anteriores.
"""
            out = self._run_agent(
                agent,
                system_rules=rules,
                user_prompt=user_prompt,
                product_name=product_name,
                sin=sin,
                temperatura_copy=temperatura_copy,
            )
            out = {**out, "variation": i + 1, "ai_provider": provider}
            variations.append(out)
        return variations

    def _fallback_copy(self, product_name: str, sin: str) -> Dict[str, str]:
        fallbacks = {
            "LUXURIA": {
                "headline_mobile": "Luxo Exclusivo",
                "body_text": f"{product_name} para quem exige o melhor",
                "cta_text": "Garantir Agora",
            },
            "INVEJA": {
                "headline_mobile": "Acesso VIP",
                "body_text": f"Enquanto eles esperam, você tem {product_name}",
                "cta_text": "Ser Exclusivo",
            },
            "SOBERBA": {
                "headline_mobile": "Nível Superior",
                "body_text": f"{product_name} não é para qualquer um",
                "cta_text": "Provar Seu Valor",
            },
            "AVAREZA": {
                "headline_mobile": "Oportunidade Única",
                "body_text": f"{product_name} com preço exclusivo",
                "cta_text": "Aproveitar Agora",
            },
            "IRA": {
                "headline_mobile": "Basta de Problemas",
                "body_text": f"Pare de ser enganado. {product_name} é a solução definitiva.",
                "cta_text": "Proteger Agora",
            },
            "GULA": {
                "headline_mobile": "Satisfação Total",
                "body_text": f"{product_name}: abundância e prazer em cada uso.",
                "cta_text": "Quero Esse Kit",
            },
            "PREGUICA": {
                "headline_mobile": "Um Toque e Pronto",
                "body_text": f"{product_name} faz o trabalho por você. Esqueça o esforço.",
                "cta_text": "Automatizar Já",
            },
        }
        return fallbacks.get(
            sin,
            {
                "headline_mobile": "Premium Exclusivo",
                "body_text": f"Produto exclusivo: {product_name}",
                "cta_text": "Comprar Agora",
            },
        )

    def get_ai_status(self) -> Dict[str, Any]:
        return {
            "framework": "pydantic_ai",
            "gemini": bool(self._agent_google),
            "groq": bool(self._agent_groq),
            "preferred": self.preferred_ai,
            "gemini_model": self._gemini_model_name if self._agent_google else None,
            "groq_model": self._groq_model_name if self._agent_groq else None,
        }
