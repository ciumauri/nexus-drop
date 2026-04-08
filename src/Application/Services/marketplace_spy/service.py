"""
Orquestrador multi-canal: percorre todos os `MarketplaceSpyProvider` habilitados.

Novos marketplaces: implementar `MarketplaceSpyProvider`, `register_marketplace_spy_provider(...)`.
"""

from __future__ import annotations

import hashlib
import logging
import re
from typing import Any, Dict, List, Optional

from src.Application.Schemas.reverse_mining import MarketplaceTrendCandidate
from src.Application.Services.mining_persist import try_persist_mined_product
from src.Application.Services.marketplace_spy.mode import marketplace_spy_mode_is_stub
from src.Application.Services.marketplace_spy.playwright_spies import collect_all_channels_playwright
from src.Application.Services.marketplace_spy.registry import iter_enabled_marketplace_spies
from src.Infrastructure.Config.runtime_settings import get_runtime_float, get_runtime_int, get_runtime_str
from src.Infrastructure.External.supabase_activity_log import log_nexus_activity

logger = logging.getLogger(__name__)

_UUID_RE = re.compile(
    r"^[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}$",
    re.I,
)


# Alvo operacional: centenas de linhas por tick quando o radar traz candidatos suficientes.
_DEFAULT_PERSISTS_PER_TICK = 200
_MAX_PERSISTS_CEILING = 500


def _max_persists_per_tick() -> int:
    n = get_runtime_int(
        "NEXUS_MARKETPLACE_SPY_MAX_STUB_PERSISTS_PER_TICK",
        _DEFAULT_PERSISTS_PER_TICK,
    )
    return max(0, min(_MAX_PERSISTS_CEILING, n))


def _merge_round_robin(by_pid: Dict[str, List[MarketplaceTrendCandidate]]) -> List[MarketplaceTrendCandidate]:
    """Intercala canais para não saturar um só marketplace nas primeiras persistências."""
    pids = sorted(by_pid.keys())
    pools = {pid: list(cands) for pid, cands in by_pid.items()}
    out: List[MarketplaceTrendCandidate] = []
    safety = 5000
    while safety > 0:
        safety -= 1
        moved = False
        for pid in pids:
            if pools.get(pid):
                out.append(pools[pid].pop(0))
                moved = True
        if not moved:
            break
    return out


def _persist_source_key(c: MarketplaceTrendCandidate) -> str:
    meta = c.raw_metadata or {}
    key = (
        meta.get("meli_id")
        or meta.get("asin")
        or meta.get("itemid")
        or meta.get("shopid")
    )
    base = f"spy_{c.channel_id}"
    if key is not None:
        return f"{base}:{key}"[:64]
    url = (c.listing_url or "").encode()
    return f"{base}_{hashlib.sha256(url).hexdigest()[:14]}"[:64]


def _activity_log_target_user_id(requester_user_id: Optional[str]) -> Optional[str]:
    """Quem vê o evento no ActivityFeed (RLS: só esse UUID)."""
    r = (requester_user_id or "").strip()
    if r:
        return r
    return get_runtime_str("NEXUS_MINING_ACTIVITY_LOG_USER_ID", "").strip() or None


def _emit_spy_tick_activity(
    *,
    requester_user_id: Optional[str],
    per_channel: Dict[str, Any],
    candidates_total: int,
    persist_results: List[Dict[str, Any]],
    stub_mode: bool,
) -> None:
    uid = _activity_log_target_user_id(requester_user_id)
    if not uid or not _UUID_RE.match(uid):
        return

    inserted = sum(1 for r in persist_results if r.get("mining_persist") == "inserted")
    ch_counts: Dict[str, int] = {}
    for pid, meta in per_channel.items():
        if isinstance(meta, dict) and "error" not in meta:
            ch_counts[pid] = int(meta.get("count") or 0)
        elif isinstance(meta, dict):
            ch_counts[pid] = -1
        else:
            ch_counts[pid] = 0

    mode = "stub" if stub_mode else "playwright"
    msg = (
        f"Radar AM-3 ({mode}): {candidates_total} candidatos, {inserted} novos na vitrine "
        f"({len(persist_results)} tentativas de gravação)."
    )
    log_nexus_activity(
        uid,
        msg,
        "success" if inserted > 0 else "info",
        {
            "source": "marketplace_spy",
            "mode": mode,
            "channel_counts": ch_counts,
            "candidates_total": candidates_total,
            "persist_attempts": len(persist_results),
            "inserted": inserted,
        },
    )


def run_marketplace_spy_tick(
    requester_user_id: str | None = None,
    *,
    spy_channel_ids: List[str] | None = None,
) -> Dict[str, Any]:
    """
    Radar de demanda em N marketplaces; persistência na vitrine pública (produtos sem `user_id`),
    salvo modo legado (`NEXUS_MINING_PRIVATE_ASSIGN_ONLY` + ASSIGN ou `requester_user_id` no execute-sync)
    ou stub persist em testes.

    ``spy_channel_ids``: subset de ids do registry (ex. ``meli_br``). ``None`` ou lista vazia = todos os
    canais ainda permitidos por ``NEXUS_MARKETPLACE_SPY_CHANNELS``.
    """
    per_channel: Dict[str, Any] = {}
    by_pid: Dict[str, List[MarketplaceTrendCandidate]] = {}

    all_providers = list(iter_enabled_marketplace_spies())
    wanted: set[str] | None = None
    if spy_channel_ids:
        wanted = {x.strip().lower() for x in spy_channel_ids if (x or "").strip()}
    if wanted:
        providers = [p for p in all_providers if p.provider_id in wanted]
    else:
        providers = list(all_providers)

    spy_scope: str = "channels" if wanted else "all"
    spy_channels_run = [p.provider_id for p in providers]

    stub_mode = marketplace_spy_mode_is_stub()

    if stub_mode:
        for provider in providers:
            pid = provider.provider_id
            try:
                cands = provider.collect_candidates()
            except Exception as e:
                logger.exception("marketplace_spy: falha no provider %s", pid)
                per_channel[pid] = {"error": str(e)[:500], "display_name": provider.display_name}
                by_pid[pid] = []
                continue
            per_channel[pid] = {
                "display_name": provider.display_name,
                "count": len(cands),
            }
            by_pid[pid] = list(cands)
    else:
        ids = {p.provider_id for p in providers}
        try:
            by_pw = collect_all_channels_playwright(ids)
        except Exception as e:
            logger.exception("marketplace_spy: falha global Playwright (%s)", e)
            by_pw = {pid: [] for pid in ids}
        for provider in providers:
            pid = provider.provider_id
            cands = list(by_pw.get(pid, []))
            per_channel[pid] = {
                "display_name": provider.display_name,
                "count": len(cands),
            }
            by_pid[pid] = cands

    merged = _merge_round_robin(by_pid)
    persist_cap = _max_persists_per_tick()
    brl_usd = get_runtime_float("NEXUS_MINING_BRL_USD_RATE", 0.185)
    fallback_usd = get_runtime_float("NEXUS_SPY_STUB_COST_USD", 9.99)

    persisted = 0
    persist_results: List[Dict[str, Any]] = []
    for c in merged[:persist_cap] if persist_cap else []:
        brl = c.price_listing
        listing_brl: float | None = None
        if brl is not None and float(brl) > 0 and c.currency_listing.upper() in ("BRL", "R$", "BRL "):
            listing_brl = float(brl)
            usd = listing_brl * brl_usd
        elif brl is not None and float(brl) > 0:
            listing_brl = float(brl)
            usd = listing_brl * brl_usd
        else:
            usd = fallback_usd
        ext_url = (c.listing_url or "").strip() or f"https://stub.nexus-drop.invalid/{c.channel_id}"
        name = (c.listing_title or "").strip()[:200] or f"Produto {c.channel_id}"
        pr = try_persist_mined_product(
            source=_persist_source_key(c),
            name=name,
            external_url=ext_url,
            cost_usd=usd,
            listing_brl=listing_brl,
            requester_user_id=requester_user_id,
            is_trending=bool(c.is_trending),
        )
        persist_results.append({"channel_id": c.channel_id, **pr})
        persisted += 1

    out: Dict[str, Any] = {
        "status": "ok",
        "strategy": "multi_marketplace_spy",
        "spy_mode": "stub" if stub_mode else "playwright",
        "spy_scope": spy_scope,
        "spy_channels_run": spy_channels_run,
        "channels": per_channel,
        "candidates_total": len(merged),
        "max_persists_per_tick": persist_cap,
        "stub_persist_attempted": persisted,
        "stub_persist_details": persist_results,
    }
    try:
        _emit_spy_tick_activity(
            requester_user_id=requester_user_id,
            per_channel=per_channel,
            candidates_total=len(merged),
            persist_results=persist_results,
            stub_mode=stub_mode,
        )
    except Exception:
        logger.exception("marketplace_spy: falha ao registar activity_logs (ignorado)")
    return out
