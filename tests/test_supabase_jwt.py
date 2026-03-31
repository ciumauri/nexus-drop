import time

import jwt
import pytest
from fastapi import HTTPException

from src.Infrastructure.Auth.supabase_jwt import decode_supabase_user_id, get_supabase_jwt_secret
from src.Infrastructure.Auth.user_id import resolve_user_id_optional_jwt


def test_get_secret_empty(monkeypatch):
    monkeypatch.delenv("SUPABASE_JWT_SECRET", raising=False)
    assert get_supabase_jwt_secret() == ""


def test_decode_roundtrip(monkeypatch):
    monkeypatch.setenv("SUPABASE_JWT_SECRET", "unit-test-secret")
    token = jwt.encode(
        {
            "sub": "11111111-1111-1111-1111-111111111111",
            "aud": "authenticated",
            "exp": int(time.time()) + 3600,
        },
        "unit-test-secret",
        algorithm="HS256",
    )
    uid = decode_supabase_user_id(token)
    assert uid == "11111111-1111-1111-1111-111111111111"


def _clear_jwt_env(monkeypatch):
    monkeypatch.delenv("SUPABASE_JWT_SECRET", raising=False)
    monkeypatch.delenv("SUPABASE_URL", raising=False)
    monkeypatch.delenv("NEXT_PUBLIC_SUPABASE_URL", raising=False)


def test_resolve_fallback_body_user(monkeypatch):
    _clear_jwt_env(monkeypatch)
    assert resolve_user_id_optional_jwt(None, "u-1") == "u-1"


def test_resolve_fallback_missing(monkeypatch):
    _clear_jwt_env(monkeypatch)
    with pytest.raises(HTTPException) as exc:
        resolve_user_id_optional_jwt(None, None)
    assert exc.value.status_code == 400


def test_resolve_jwks_url_requires_bearer(monkeypatch):
    _clear_jwt_env(monkeypatch)
    monkeypatch.setenv("SUPABASE_URL", "https://xyzcompany.supabase.co")
    with pytest.raises(HTTPException) as exc:
        resolve_user_id_optional_jwt(None, "u-1")
    assert exc.value.status_code == 401


def test_resolve_jwt_mode(monkeypatch):
    monkeypatch.setenv("SUPABASE_JWT_SECRET", "s")
    token = jwt.encode(
        {
            "sub": "user-jwt",
            "aud": "authenticated",
            "exp": int(time.time()) + 3600,
        },
        "s",
        algorithm="HS256",
    )
    assert resolve_user_id_optional_jwt(f"Bearer {token}", None) == "user-jwt"


def test_resolve_jwt_mismatch(monkeypatch):
    monkeypatch.setenv("SUPABASE_JWT_SECRET", "s")
    token = jwt.encode(
        {
            "sub": "user-jwt",
            "aud": "authenticated",
            "exp": int(time.time()) + 3600,
        },
        "s",
        algorithm="HS256",
    )
    with pytest.raises(HTTPException) as exc:
        resolve_user_id_optional_jwt(f"Bearer {token}", "other")
    assert exc.value.status_code == 403
