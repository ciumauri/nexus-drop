"""Validação opcional de JWT emitido pelo Supabase Auth (HS256, aud authenticated)."""

from __future__ import annotations

import os
from typing import Optional

import jwt
from jwt import PyJWTError

__all__ = ["get_supabase_jwt_secret", "decode_supabase_user_id"]


def get_supabase_jwt_secret() -> str:
    return (os.getenv("SUPABASE_JWT_SECRET") or "").strip()


def decode_supabase_user_id(token: str) -> str:
    """Lança PyJWTError se inválido ou expirado."""
    secret = get_supabase_jwt_secret()
    if not secret:
        raise RuntimeError("SUPABASE_JWT_SECRET não está definido")
    payload = jwt.decode(
        token,
        secret,
        algorithms=["HS256"],
        audience="authenticated",
    )
    sub = payload.get("sub")
    if not sub:
        raise PyJWTError("Token sem sub")
    return str(sub)
