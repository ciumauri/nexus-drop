"""Geração de imagens a partir de prompts (DALL·E 3 / API compatível OpenAI). Secrets só no backend."""

from __future__ import annotations

import logging
import os
from typing import Any, Callable, Dict, Optional, Tuple

from src.Infrastructure.Config.runtime_settings import get_runtime_int, get_runtime_str

logger = logging.getLogger(__name__)

# DALL·E 3: limite prático de caracteres no prompt
_MAX_PROMPT_LEN = 3900


def _resolve_api_key() -> str:
    return (os.getenv("OPENAI_API_KEY") or "").strip()


def is_openai_image_configured() -> bool:
    return bool(_resolve_api_key())


def is_openai_configured() -> bool:
    return bool(_resolve_api_key())


def _resolve_model() -> str:
    return get_runtime_str("NEXUS_DALLE_MODEL", "dall-e-3").strip()


def _resolve_size() -> str:
    return get_runtime_str("NEXUS_DALLE_SIZE", "1024x1024").strip()


def _resolve_quality() -> str:
    return get_runtime_str("NEXUS_DALLE_QUALITY", "standard").strip()


def generate_one_image(
    *,
    prompt: str,
    api_key: Optional[str] = None,
    model: Optional[str] = None,
    size: Optional[str] = None,
    quality: Optional[str] = None,
) -> Tuple[Optional[Dict[str, Any]], Optional[str]]:
    """Devolve ({url, revised_prompt, model, size, quality} ou None, mensagem de erro)."""
    key = api_key if api_key is not None else _resolve_api_key()
    if not key:
        return None, "OPENAI_API_KEY não definida."

    text = (prompt or "").strip()
    if not text:
        return None, "Prompt vazio."

    text = text[:_MAX_PROMPT_LEN]
    m = model or _resolve_model()
    sz = size or _resolve_size()
    q = quality or _resolve_quality()

    try:
        from openai import OpenAI
    except ImportError:  # pragma: no cover
        return None, 'Pacote "openai" não disponível.'

    client = OpenAI(api_key=key)
    try:
        resp = client.images.generate(
            model=m,
            prompt=text,
            size=sz,
            quality=q,
            n=1,
        )
    except Exception as exc:  # pragma: no cover - API
        logger.warning("OpenAI images.generate falhou: %s", exc)
        return None, str(exc)[:500]

    if not resp.data:
        return None, "Resposta OpenAI sem imagens."

    item = resp.data[0]
    url = getattr(item, "url", None)
    if not url:
        return None, "OpenAI não devolveu URL (ver modelo / resposta)."

    revised = getattr(item, "revised_prompt", None)
    out: Dict[str, Any] = {
        "url": url,
        "model": m,
        "size": sz,
        "quality": q,
    }
    if revised:
        out["revised_prompt"] = revised
    return out, None


def generate_images_for_prompts(
    prompts: Dict[str, str],
    *,
    only_keys: Optional[list[str]] = None,
    api_key: Optional[str] = None,
    max_keys: int = 7,
    progress_callback: Optional[Callable[[int, int], None]] = None,
) -> Tuple[Dict[str, Any], Dict[str, str]]:
    """
    Gera uma imagem por chave em `prompts`.
    Devolve (resultados_ok, erros_por_chave). `resultados_ok` inclui metadados por sin.
    """
    if not prompts:
        return {}, {}

    keys = list(only_keys) if only_keys else list(prompts.keys())
    keys = [k for k in keys if k in prompts and (prompts[k] or "").strip()]
    limit = get_runtime_int("NEXUS_DALLE_MAX_KEYS", max_keys)
    if limit < 1:
        limit = 1
    keys = keys[:limit]

    ok: Dict[str, Any] = {}
    errors: Dict[str, str] = {}

    total = len(keys)
    if progress_callback is not None and total > 0:
        progress_callback(0, total)

    for i, k in enumerate(keys, start=1):
        img, err = generate_one_image(prompt=prompts[k], api_key=api_key)
        if img:
            ok[k] = img
        else:
            errors[k] = err or "desconhecido"
        if progress_callback is not None and total > 0:
            progress_callback(i, total)

    return ok, errors
