#!/usr/bin/env python3
"""
Um único tick AM-3 (radar multi-marketplace) **in-process** — mesmo código que o Celery
(`run_marketplace_spy_tick`), **sem** Redis/Beat.

Isto **não** é o que o Gemini descreveu: não existe `MarketplaceSpyService`, nem `asyncio` aqui;
o serviço real é síncrono em `src.Application.Services.marketplace_spy.service`.

Pré-requisitos
--------------
- `DATABASE_URL` válido (Supabase ou Postgres local).
- Modo **playwright**: Chromium instalado (`playwright install chromium` no host ou imagem Docker).
- `NEXUS_MARKETPLACE_SPY_MODE=playwright` (env, `.env` ou `system_runtime_settings`; a DB tem
  prioridade sobre env — ver secção abaixo).

Uso típico (forçar browser real)
--------------------------------
  cd /caminho/nexus-drop
  export NEXUS_MARKETPLACE_SPY_MODE=playwright
  python scripts/force_mining_tick.py

Ou, para **sobrepor** o valor em cache da tabela `system_runtime_settings` neste processo:

  python scripts/force_mining_tick.py --playwright

Saída: JSON no stdout (candidatos por canal, persistências, erros).

Activity feed (dashboard)
-------------------------
Para aparecer uma linha em ``activity_logs`` após o tick, define ``NEXUS_MINING_ACTIVITY_LOG_USER_ID``
com o teu UUID Supabase (o mesmo utilizador vê o resumo no /dashboard). Sem isso, o tick corre mas
não regista feed.

Expectativa de volume
---------------------
Não há garantia de “100–1000” por execução: `NEXUS_MARKETPLACE_SPY_MAX_STUB_PERSISTS_PER_TICK`
limita quantas linhas entram em `products` por tick; Shopee/ML costumam devolver **0** a partir de
IP de datacenter — usar proxy (`ENABLE_PROXY`, `CUSTOM_PROXIES`) se necessário.

Vitrine em `/produtos`
----------------------
A API lista `mined_only=true`: produtos com `source` e vitrine pública (`user_id` NULL). O front
já usa esse filtro; não precisas de coluna `is_trending` na tabela `products` para ver a grelha.
"""

from __future__ import annotations

import argparse
import json
import os
import sys


def _repo_root() -> str:
    return os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))


def _load_dotenv() -> None:
    path = os.path.join(_repo_root(), ".env")
    if not os.path.isfile(path):
        return
    try:
        from dotenv import load_dotenv

        load_dotenv(path)
    except ImportError:
        pass


def main() -> int:
    parser = argparse.ArgumentParser(description="Executa um tick AM-3 (marketplace_spy) agora.")
    parser.add_argument(
        "--playwright",
        action="store_true",
        help="Define NEXUS_MARKETPLACE_SPY_MODE=playwright e invalida cache de runtime (útil se a DB tem 'stub').",
    )
    parser.add_argument(
        "--stub",
        action="store_true",
        help="Força modo stub (dados fixos de CI; não abre browser).",
    )
    parser.add_argument(
        "--spy-channel",
        action="append",
        dest="spy_channels",
        metavar="ID",
        help=(
            "Só esse canal AM-3 (meli_br, shopee_br, amazon_com_br, magalu_br). "
            "Repete a flag para vários; omitir = todos os habilitados."
        ),
    )
    args = parser.parse_args()
    if args.playwright and args.stub:
        print("Usa só um de: --playwright ou --stub.", file=sys.stderr)
        return 2

    _load_dotenv()
    root = _repo_root()
    if root not in sys.path:
        sys.path.insert(0, root)

    if args.stub:
        os.environ["NEXUS_MARKETPLACE_SPY_MODE"] = "stub"

    from src.Infrastructure.Config import runtime_settings as rs

    if args.playwright:
        # `get_runtime_raw` lê primeiro a tabela `system_runtime_settings`; só env não basta.
        os.environ["NEXUS_MARKETPLACE_SPY_MODE"] = "playwright"
        _orig_load = rs._load_db_map

        def _load_with_playwright() -> dict:
            m = dict(_orig_load())
            m["NEXUS_MARKETPLACE_SPY_MODE"] = "playwright"
            return m

        rs._load_db_map = _load_with_playwright  # type: ignore[method-assign]

    rs.invalidate_runtime_settings_cache()

    from src.Application.Services.marketplace_spy.service import run_marketplace_spy_tick

    ch = args.spy_channels
    out = run_marketplace_spy_tick(spy_channel_ids=ch if ch else None)
    print(json.dumps(out, indent=2, ensure_ascii=False))

    spy = out if isinstance(out, dict) else {}
    if spy.get("status") != "ok":
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
