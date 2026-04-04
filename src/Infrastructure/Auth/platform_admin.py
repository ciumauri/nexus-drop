"""Administrador da plataforma: coluna `profiles.is_platform_admin` (Supabase)."""

from __future__ import annotations

from typing import Any

from sqlalchemy import text


def is_platform_admin(db: Any, user_id: str) -> bool:
    if not user_id or not isinstance(user_id, str):
        return False
    try:
        row = db.execute(
            text(
                "SELECT COALESCE(is_platform_admin, false) FROM public.profiles "
                "WHERE id = CAST(:uid AS uuid) LIMIT 1"
            ),
            {"uid": user_id.strip()},
        ).fetchone()
        return bool(row and row[0])
    except Exception:
        return False
