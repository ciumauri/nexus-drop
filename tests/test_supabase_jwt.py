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


def test_resolve_fallback_body_user(monkeypatch):
    monkeypatch.delenv("SUPABASE_JWT_SECRET", raising=False)
    assert resolve_user_id_optional_jwt(None, "u-1") == "u-1"


def test_resolve_fallback_missing(monkeypatch):
    monkeypatch.delenv("SUPABASE_JWT_SECRET", raising=False)
    with pytest.raises(HTTPException) as exc:
        resolve_user_id_optional_jwt(None, None)
    assert exc.value.status_code == 400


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
