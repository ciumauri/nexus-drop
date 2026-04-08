#!/usr/bin/env python3
"""
Teste **real** contra a API em execução: HTTP verdadeiro, respostas verdadeiras, sem mocks.

Pré-requisitos
--------------
1. API a correr (ex.: `make dev` → FastAPI na porta exposta, normalmente 8000).
2. `DATABASE_URL` na API aponta para o teu Supabase; o UUID que usas tem
   `profiles.is_platform_admin = true` (ver docs/SAAS.md).
3. Modo **dev** (sem JWT obrigatório): define `NEXUS_LIVE_USER_ID` com esse UUID.
   Modo **JWT**: `NEXUS_LIVE_BEARER` **ou** `NEXUS_LIVE_MINT_JWT=1` (gera HS256 com
   `SUPABASE_JWT_SECRET` + primeiro `profiles.is_platform_admin`, precisa `DATABASE_URL`).

Variáveis de ambiente
---------------------
  NEXUS_LIVE_API_URL   Base URL (defeito: http://127.0.0.1:9000 — compose dev)
  NEXUS_LIVE_USER_ID   UUID admin (obrigatório se não houver Bearer nem mint)
  NEXUS_LIVE_BEARER    Access token Supabase se a API exige Authorization
  NEXUS_LIVE_MINT_JWT  `1` / `true` — emite JWT de teste (só ambiente seguro)

Exemplos
--------
  NEXUS_LIVE_MINT_JWT=1 python scripts/test_mining_live.py

  export NEXUS_LIVE_USER_ID='xxxxxxxx-xxxx-xxxx-xxxx-xxxxxxxxxxxx'
  python scripts/test_mining_live.py

  python scripts/test_mining_live.py --spy-only --timeout 420
"""

from __future__ import annotations

import argparse
import json
import os
import sys
from typing import Any, Dict, List, Optional, Tuple

try:
    import requests
except ImportError:
    print("Instala requests: pip install requests", file=sys.stderr)
    sys.exit(3)


def _load_dotenv() -> None:
    root = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
    path = os.path.join(root, ".env")
    if not os.path.isfile(path):
        return
    try:
        from dotenv import load_dotenv

        load_dotenv(path)
    except ImportError:
        pass


def _auth_headers(bearer: Optional[str]) -> Dict[str, str]:
    if not bearer:
        return {}
    return {"Authorization": f"Bearer {bearer.strip()}"}


def _auth_params(user_id: Optional[str], bearer: Optional[str]) -> Dict[str, str]:
    if bearer:
        return {"user_id": user_id} if user_id else {}
    if not user_id:
        print(
            "Erro: sem Bearer, é obrigatório NEXUS_LIVE_USER_ID (UUID admin).",
            file=sys.stderr,
        )
        sys.exit(3)
    return {"user_id": user_id.strip()}


def _get_spy_mode(settings: List[Dict[str, Any]]) -> str:
    for row in settings:
        if row.get("key") == "NEXUS_MARKETPLACE_SPY_MODE":
            v = row.get("effective_value")
            if v is None or v == "":
                v = row.get("default")
            return str(v or "").strip().lower()
    return ""


def _validate_marketplace_spy(spy: Dict[str, Any], *, expect_real: bool) -> List[str]:
    errs: List[str] = []
    if spy.get("skipped"):
        if "reason" not in spy:
            errs.append("marketplace_spy.skipped sem reason")
        return errs
    if spy.get("status") != "ok":
        errs.append(f"marketplace_spy.status esperado 'ok', veio {spy.get('status')!r}")
    if spy.get("strategy") != "multi_marketplace_spy":
        errs.append(f"marketplace_spy.strategy inesperada: {spy.get('strategy')!r}")
    if spy.get("spy_scope") not in (None, "all", "channels"):
        errs.append(f"marketplace_spy.spy_scope inesperado: {spy.get('spy_scope')!r}")
    ch = spy.get("channels")
    if not isinstance(ch, dict) or not ch:
        errs.append("marketplace_spy.channels deve ser dict não vazio")
    else:
        for pid, meta in ch.items():
            if not isinstance(meta, dict):
                errs.append(f"channel {pid}: meta não é object")
                continue
            if "error" in meta:
                errs.append(f"channel {pid}: erro API/mineração: {meta.get('error')}")
            elif "count" not in meta:
                errs.append(f"channel {pid}: falta count")
    ct = spy.get("candidates_total")
    if not isinstance(ct, int) or ct < 0:
        errs.append(f"candidates_total inválido: {ct!r}")
    if not isinstance(spy.get("stub_persist_details"), list):
        errs.append("stub_persist_details deve ser lista")
    if expect_real and isinstance(ct, int) and ct == 0 and isinstance(ch, dict):
        all_zero = all(
            isinstance(v, dict) and v.get("count", 0) == 0 and "error" not in v for v in ch.values()
        )
        if all_zero:
            errs.append(
                "Modo playwright/real: todos os canais com count=0 (bloqueio anti-bot, rede, ou HTML mudou). "
                "Revisa logs da API e NEXUS_SPY_*_QUERY."
            )
    return errs


def _validate_aliexpress(ali: Dict[str, Any]) -> List[str]:
    errs: List[str] = []
    if ali.get("skipped"):
        return errs
    if ali.get("status") != "stub":
        errs.append(f"aliexpress.status esperado 'stub' (AM-2 ainda placeholder), veio {ali.get('status')!r}")
    if ali.get("pipeline") != "AM-2":
        errs.append(f"aliexpress.pipeline esperado AM-2, veio {ali.get('pipeline')!r}")
    for k in ("items_queued", "message", "mining_persist", "stub_persist"):
        if k not in ali:
            errs.append(f"aliexpress falta chave {k!r}")
    return errs


def _mint_jwt_for_platform_admin() -> str:
    """HS256 compatível com `decode_supabase_user_id` (aud=authenticated)."""
    import time

    import jwt
    from sqlalchemy import create_engine, text

    db_url = (os.getenv("DATABASE_URL") or "").strip()
    secret = (os.getenv("SUPABASE_JWT_SECRET") or "").strip()
    if not db_url or not secret:
        print(
            "Mint JWT: define DATABASE_URL e SUPABASE_JWT_SECRET (mesmo .env que a API).",
            file=sys.stderr,
        )
        raise SystemExit(3)
    eng = create_engine(db_url)
    with eng.connect() as conn:
        row = conn.execute(
            text(
                "SELECT id::text FROM public.profiles "
                "WHERE COALESCE(is_platform_admin, false) = true LIMIT 1"
            )
        ).fetchone()
    if not row:
        print("Mint JWT: nenhuma linha com is_platform_admin=true em public.profiles.", file=sys.stderr)
        raise SystemExit(3)
    uid = row[0]
    token = jwt.encode(
        {
            "sub": uid,
            "aud": "authenticated",
            "exp": int(time.time()) + 7200,
            "role": "authenticated",
        },
        secret,
        algorithm="HS256",
    )
    if isinstance(token, bytes):
        return token.decode("ascii")
    return str(token)


def _validate_run(body: Dict[str, Any]) -> List[str]:
    errs: List[str] = []
    if not body.get("ok"):
        errs.append("mining/run ok=false")
    tasks = body.get("tasks")
    if not isinstance(tasks, list) or not tasks:
        errs.append("mining/run tasks vazia ou inválida")
    else:
        for t in tasks:
            if not t.get("task_id") or not t.get("task_name"):
                errs.append(f"task incompleta: {t!r}")
    return errs


def main() -> int:
    _load_dotenv()
    p = argparse.ArgumentParser(description="Teste HTTP real: rotas admin de mineração")
    p.add_argument(
        "--url",
        default=os.getenv("NEXUS_LIVE_API_URL", "http://127.0.0.1:9000").rstrip("/"),
    )
    p.add_argument("--user-id", default=os.getenv("NEXUS_LIVE_USER_ID", "").strip() or None)
    p.add_argument("--bearer", default=os.getenv("NEXUS_LIVE_BEARER", "").strip() or None)
    p.add_argument(
        "--mint-jwt",
        action="store_true",
        help="Gera Bearer HS256 (admin em profiles); ou env NEXUS_LIVE_MINT_JWT=1",
    )
    p.add_argument("--timeout", type=float, default=float(os.getenv("NEXUS_LIVE_TIMEOUT_SEC", "360")))
    p.add_argument("--spy-only", action="store_true", help="Só AM-3 (execute-sync)")
    p.add_argument("--ali-only", action="store_true", help="Só AM-2 (execute-sync)")
    p.add_argument(
        "--allow-zero-candidates",
        action="store_true",
        help="Não falhar se playwright devolver 0 candidatos (redes bloqueadas, etc.)",
    )
    p.add_argument("--also-run-celery", action="store_true", help="Depois enfileira POST /tenant/admin/mining/run")
    args = p.parse_args()
    if args.spy_only and args.ali_only:
        print("Usa só um de --spy-only / --ali-only", file=sys.stderr)
        return 3

    base = args.url
    want_mint = args.mint_jwt or os.getenv("NEXUS_LIVE_MINT_JWT", "").strip().lower() in (
        "1",
        "true",
        "yes",
        "on",
    )
    bearer = args.bearer
    if want_mint:
        if bearer:
            print("Aviso: mint substitui NEXUS_LIVE_BEARER / --bearer.", file=sys.stderr)
        bearer = _mint_jwt_for_platform_admin()
        print("  Bearer: JWT emitido localmente (sub = platform admin em profiles).")

    headers = _auth_headers(bearer)
    params_base = _auth_params(args.user_id, bearer)
    timeout = (30.0, args.timeout)

    print(f"→ GET {base}/health")
    r = requests.get(f"{base}/health", timeout=timeout)
    if r.status_code != 200:
        print(f"Health falhou: {r.status_code} {r.text[:500]}", file=sys.stderr)
        return 2
    print("  health OK")

    print(f"→ GET {base}/tenant/admin/status")
    r = requests.get(f"{base}/tenant/admin/status", headers=headers, params=params_base, timeout=timeout)
    if r.status_code != 200:
        print(f"admin/status: {r.status_code} {r.text}", file=sys.stderr)
        return 2
    st = r.json()
    if not st.get("is_platform_admin"):
        print(
            "Este utilizador não é platform admin (profiles.is_platform_admin). Corrige no Supabase.",
            file=sys.stderr,
        )
        return 2
    print("  is_platform_admin=true")

    print(f"→ GET {base}/tenant/admin/runtime-settings")
    r = requests.get(
        f"{base}/tenant/admin/runtime-settings",
        headers=headers,
        params=params_base,
        timeout=timeout,
    )
    if r.status_code != 200:
        print(f"runtime-settings: {r.status_code} {r.text}", file=sys.stderr)
        return 2
    rs = r.json()
    settings = rs.get("settings") or []
    spy_mode = _get_spy_mode(settings)
    print(f"  NEXUS_MARKETPLACE_SPY_MODE (efectivo na API) ≈ {spy_mode or '(não listado)'}")

    if args.spy_only:
        jobs: List[str] = ["marketplace_spy"]
    elif args.ali_only:
        jobs = ["aliexpress"]
    else:
        jobs = []

    body_exec: Dict[str, Any] = {"jobs": jobs} if jobs else {}
    print(f"→ POST {base}/tenant/admin/mining/execute-sync  (corpo: {body_exec or 'default ambos'})")
    r = requests.post(
        f"{base}/tenant/admin/mining/execute-sync",
        headers={**headers, "Content-Type": "application/json"},
        params=params_base,
        json=body_exec,
        timeout=timeout,
    )
    if r.status_code != 200:
        print(f"execute-sync: {r.status_code} {r.text}", file=sys.stderr)
        return 2
    ex = r.json()
    print(json.dumps(ex, indent=2, ensure_ascii=False))

    errs: List[str] = []
    if not ex.get("ok"):
        errs.append("execute-sync ok=false")
    spy = ex.get("marketplace_spy")
    ali = ex.get("aliexpress")
    expect_real = spy_mode == "playwright"
    if spy is not None and isinstance(spy, dict):
        errs.extend(
            _validate_marketplace_spy(
                spy,
                expect_real=expect_real and not args.allow_zero_candidates,
            )
        )
    if ali is not None and isinstance(ali, dict):
        errs.extend(_validate_aliexpress(ali))

    if errs:
        print("\n--- FALHA na validação dos dados ---", file=sys.stderr)
        for e in errs:
            print(f"  • {e}", file=sys.stderr)
        return 1

    print("\n--- Validação dos dados: OK ---")

    if args.also_run_celery:
        print(f"→ POST {base}/tenant/admin/mining/run")
        r2 = requests.post(
            f"{base}/tenant/admin/mining/run",
            headers={**headers, "Content-Type": "application/json"},
            params=params_base,
            json=body_exec if jobs else {},
            timeout=(30.0, 60.0),
        )
        if r2.status_code != 200:
            print(f"mining/run: {r2.status_code} {r2.text}", file=sys.stderr)
            return 2
        run_body = r2.json()
        print(json.dumps(run_body, indent=2, ensure_ascii=False))
        re = _validate_run(run_body)
        if re:
            for e in re:
                print(f"  • {e}", file=sys.stderr)
            return 1

    return 0


if __name__ == "__main__":
    raise SystemExit(main())
