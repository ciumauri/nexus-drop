"""Resolve o utilizador autenticado: JWT Supabase (recomendado) ou fallback dev com user_id no body."""

from __future__ import annotations

from typing import Optional

from fastapi import HTTPException
from jwt import PyJWTError

from src.Infrastructure.Auth.supabase_jwt import (
    decode_supabase_user_id,
    is_supabase_jwt_enforced,
)

__all__ = ["resolve_user_id_optional_jwt"]


def resolve_user_id_optional_jwt(
    authorization: Optional[str],
    body_user_id: Optional[str],
) -> str:
    """
    Se a validação JWT estiver ativa (SUPABASE_JWT_SECRET e/ou SUPABASE_URL para JWKS):
    exige Authorization Bearer; `body_user_id` / query só para confirmar igualdade com `sub`.
    Caso contrário: modo dev — exige body_user_id sem token.
    """
    if is_supabase_jwt_enforced():
        if not authorization or not authorization.lower().startswith("bearer "):
            raise HTTPException(
                status_code=401,
                detail=(
                    "Authorization: Bearer <access_token> obrigatório "
                    "(definiu SUPABASE_JWT_SECRET e/ou SUPABASE_URL para validação JWT)."
                ),
            )
        raw = authorization.split(" ", 1)[1].strip()
        if not raw:
            raise HTTPException(status_code=401, detail="Token em falta")
        try:
            uid = decode_supabase_user_id(raw)
        except PyJWTError:
            raise HTTPException(status_code=401, detail="Token inválido ou expirado") from None
        except RuntimeError:
            raise HTTPException(
                status_code=401,
                detail="Token inválido ou configuração JWT incompleta na API.",
            ) from None
        if body_user_id and body_user_id != uid:
            raise HTTPException(status_code=403, detail="user_id do body não coincide com o token")
        return uid
    if not body_user_id:
        raise HTTPException(
            status_code=400,
            detail=(
                "user_id obrigatório no body/query em modo dev, ou defina "
                "SUPABASE_JWT_SECRET e/ou SUPABASE_URL e envie Bearer token."
            ),
        )
    return body_user_id
