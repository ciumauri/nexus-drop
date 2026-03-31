"""Validação de JWT do Supabase Auth: HS256 (Legacy Secret) ou JWKS (JWT Signing Keys)."""

from __future__ import annotations

import logging
import os
from typing import Optional

import jwt
from jwt import PyJWKClient, PyJWTError

logger = logging.getLogger(__name__)

__all__ = [
    "get_supabase_jwt_secret",
    "decode_supabase_user_id",
    "project_base_url_for_jwks",
    "is_supabase_jwt_enforced",
]


def get_supabase_jwt_secret() -> str:
    return (os.getenv("SUPABASE_JWT_SECRET") or "").strip()


def project_base_url_for_jwks() -> Optional[str]:
    """URL do projeto (https://….supabase.co) para /.well-known/jwks.json."""
    for key in ("SUPABASE_URL", "NEXT_PUBLIC_SUPABASE_URL"):
        raw = (os.getenv(key) or "").strip().rstrip("/")
        if raw:
            return raw
    return None


def is_supabase_jwt_enforced() -> bool:
    """True se deve existir Bearer: Legacy Secret (HS256) e/ou URL do projeto para JWKS."""
    if get_supabase_jwt_secret():
        return True
    return project_base_url_for_jwks() is not None


def decode_supabase_user_id(token: str) -> str:
    """
    Valida o access token e devolve auth.users.id (claim sub).

    - **HS256**: usa SUPABASE_JWT_SECRET (Legacy JWT Secret).
    - **RS256 / ES256 / …**: usa JWKS em `{project}/auth/v1/.well-known/jwks.json`
      (JWT Signing Keys no Supabase); exige SUPABASE_URL ou NEXT_PUBLIC_SUPABASE_URL na API.
    """
    try:
        header = jwt.get_unverified_header(token)
    except PyJWTError as e:
        raise PyJWTError("JWT com cabeçalho inválido") from e

    alg = str(header.get("alg") or "HS256").upper()
    secret = get_supabase_jwt_secret()
    base = project_base_url_for_jwks()

    if alg == "HS256":
        if not secret:
            raise RuntimeError(
                "Token HS256: defina SUPABASE_JWT_SECRET (Legacy JWT Secret em Settings → API)."
            )
        payload = jwt.decode(
            token,
            secret,
            algorithms=["HS256"],
            audience="authenticated",
        )
    else:
        if not base:
            raise RuntimeError(
                f"Token assinado com {alg}: defina SUPABASE_URL ou NEXT_PUBLIC_SUPABASE_URL "
                "na API para obter JWKS (JWT Signing Keys)."
            )
        jwks_url = f"{base}/auth/v1/.well-known/jwks.json"
        try:
            jwk_client = PyJWKClient(jwks_url)
            signing_key = jwk_client.get_signing_key_from_jwt(token)
        except PyJWTError as e:
            logger.warning("JWKS Supabase: %s", e)
            raise PyJWTError(
                "Não foi possível validar o token com JWKS (rede ou kid). "
                "Confirme SUPABASE_URL e que o projeto expõe auth/v1 JWKS."
            ) from e

        known = ("RS256", "RS384", "RS512", "ES256", "ES384", "ES512")
        candidates = [alg] if alg in known else list(known)

        payload = None
        last_err: Optional[PyJWTError] = None
        for a in candidates:
            try:
                payload = jwt.decode(
                    token,
                    signing_key.key,
                    algorithms=[a],
                    audience="authenticated",
                )
                break
            except PyJWTError as e:
                last_err = e
        if payload is None:
            raise last_err if last_err else PyJWTError("Falha na verificação JWT (JWKS)")

    sub = payload.get("sub")
    if not sub:
        raise PyJWTError("Token sem sub")
    return str(sub)
