"""Gravar linhas `products` + `opportunities` a partir da mineração (stub ou HTTP)."""

from __future__ import annotations

import logging
import re
from datetime import datetime, timedelta, timezone
from typing import Any, Dict, Optional

_UUID_RE = re.compile(
    r"^[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}$",
    re.I,
)

from src.Infrastructure.Config.runtime_settings import (
    get_runtime_bool,
    get_runtime_float,
    get_runtime_str,
)

logger = logging.getLogger(__name__)


def _stub_persist_enabled() -> bool:
    return get_runtime_bool("NEXUS_MINING_STUB_PERSIST", default=False)


def _stub_user_id() -> Optional[str]:
    uid = get_runtime_str("NEXUS_MINING_STUB_USER_ID", "").strip()
    return uid or None


def _assign_user_id() -> Optional[str]:
    uid = get_runtime_str("NEXUS_MINING_ASSIGN_USER_ID", "").strip()
    return uid or None


def _private_assign_only_mode() -> bool:
    """Se true, grava minerados só em NEXUS_MINING_ASSIGN_USER_ID (legado). Por defeito: catálogo público."""
    return get_runtime_bool("NEXUS_MINING_PRIVATE_ASSIGN_ONLY", default=False)


def _looks_like_uuid(value: str) -> bool:
    return bool(value and _UUID_RE.match(value.strip()))


def _resolve_persist_user_id(*, requester_user_id: Optional[str] = None) -> Optional[str]:
    """
    Por defeito: **None** = produto na vitrine pública (`user_id` NULL), visível a todos os tenants.

    Modo legado: `NEXUS_MINING_PRIVATE_ASSIGN_ONLY=true` + `NEXUS_MINING_ASSIGN_USER_ID` → grava nesse utilizador.
    Testes CI: `NEXUS_MINING_STUB_PERSIST` + `NEXUS_MINING_STUB_USER_ID` → grava nesse UUID.
    """
    if _private_assign_only_mode():
        a = _assign_user_id()
        if a:
            return a
    if _stub_persist_enabled():
        u = _stub_user_id()
        if u:
            return u
    if _private_assign_only_mode():
        r = (requester_user_id or "").strip()
        if r and _looks_like_uuid(r):
            return r
        return None
    return None


def _dedup_hours() -> float:
    h = get_runtime_float("NEXUS_MINING_STUB_DEDUP_HOURS", 20.0)
    return max(0.5, min(168.0, h))


def _is_stub_invalid_host(url: str) -> bool:
    return "stub.nexus-drop.invalid" in (url or "").strip().lower()


def _aliexpress_product_url(*, source: str, external_url: str) -> Optional[str]:
    """Só preenche `aliexpress_url` com URL real do domínio AliExpress (nunca host de demo interno)."""
    if "aliexpress" not in (source or "").lower():
        return None
    url = (external_url or "").strip()
    if not url or _is_stub_invalid_host(url):
        return None
    low = url.lower()
    if "aliexpress." in low:
        return url
    return None


def try_persist_mined_product(
    *,
    source: str,
    name: str,
    external_url: str,
    cost_usd: Optional[float] = None,
    listing_brl: Optional[float] = None,
    requester_user_id: Optional[str] = None,
    is_trending: Optional[bool] = True,
) -> Dict[str, Any]:
    """
    Insere linha em `products` (vitrine pública: `user_id` NULL) para todos os tenants verem e usarem em campanhas.

    Com `NEXUS_MINING_PRIVATE_ASSIGN_ONLY=true`: grava na conta de `NEXUS_MINING_ASSIGN_USER_ID` ou do pedido (legado).
    Com `NEXUS_MINING_STUB_PERSIST` + `NEXUS_MINING_STUB_USER_ID`: grava nesse UUID (testes / demo privada).
    URLs em `stub.nexus-drop.invalid` ignoram-se na vitrine pública se `NEXUS_MINING_STUB_PERSIST` estiver desligado.
    Deduplica por `external_url` (http) no mesmo âmbito (público vs tenant).
    `is_trending`: sinal da vitrine (listas tendência / radar); `None` grava NULL.
    `listing_brl`: preço na listagem em reais (radar BR); coluna ``listing_price_brl`` + ``prices.BRL``.
    `cost_usd`: custo fornecedor em USD (ex. AliExpress); opcional. Não preencher com conversão fictícia a partir do BRL.
    Exige pelo menos um dos dois preços (> 0); caso contrário não insere (sem valor stub).
    """
    user_id = _resolve_persist_user_id(requester_user_id=requester_user_id)
    if user_id is None and _stub_persist_enabled() and not _stub_user_id():
        logger.warning(
            "mining_persist: stub persist ativo mas falta NEXUS_MINING_STUB_USER_ID "
            "(e sem modo legado ASSIGN)"
        )
        return {
            "mining_persist": "skipped",
            "stub_persist": "skipped",
            "stub_persist_reason": "missing_user_id",
        }

    if _is_stub_invalid_host(external_url) and not _stub_persist_enabled():
        return {
            "mining_persist": "skipped",
            "stub_persist": "skipped",
            "stub_persist_reason": "stub_listing_url",
            "mining_persist_hint": (
                "URLs em stub.nexus-drop.invalid não entram na vitrine sem "
                "NEXUS_MINING_STUB_PERSIST (+ UUID). Para anúncios reais: "
                "NEXUS_MARKETPLACE_SPY_MODE=playwright no servidor ou em runtime settings."
            ),
        }

    listing_val: Optional[float] = None
    if listing_brl is not None:
        try:
            lv = float(listing_brl)
            if lv > 0:
                listing_val = lv
        except (TypeError, ValueError):
            pass
    cost_val: Optional[float] = None
    if cost_usd is not None:
        try:
            cv = float(cost_usd)
            if cv > 0:
                cost_val = cv
        except (TypeError, ValueError):
            pass
    if listing_val is None and cost_val is None:
        return {
            "mining_persist": "skipped",
            "stub_persist": "skipped",
            "stub_persist_reason": "missing_price",
            "mining_persist_hint": (
                "É necessário preço de listagem (BRL) ou custo fornecedor (USD). "
                "O radar só grava quando extrai preço real do anúncio."
            ),
        }

    from sqlalchemy import and_

    from src.Infrastructure.Persistence.database import SessionLocal
    from src.Infrastructure.Persistence.models import Opportunity, Product

    db = None
    hours = _dedup_hours()
    since = datetime.now(timezone.utc) - timedelta(hours=hours)
    try:
        db = SessionLocal()
        uid_filter = Product.user_id == user_id if user_id is not None else Product.user_id.is_(None)
        if external_url and external_url.startswith("http"):
            exists = (
                db.query(Product.id)
                .filter(
                    and_(
                        uid_filter,
                        Product.external_url == external_url,
                        Product.created_at >= since,
                    )
                )
                .first()
            )
        else:
            exists = (
                db.query(Product.id)
                .filter(
                    and_(
                        uid_filter,
                        Product.source == source,
                        Product.created_at >= since,
                    )
                )
                .first()
            )
        if exists:
            h = float(hours)
            return {
                "mining_persist": "skipped",
                "stub_persist": "skipped",
                "stub_persist_reason": "dedup_window",
                "stub_persist_hours": h,
                "mining_persist_hint": (
                    "Já existe na vitrine um produto com o mesmo URL (ou mesma fonte) "
                    f"nas últimas {h:g} h. Aguarda, reduz NEXUS_MINING_STUB_DEDUP_HOURS na configuração, "
                    "ou remove/apaga a linha duplicada em produtos."
                ),
            }

        mined = datetime.now(timezone.utc)
        price_row: Dict[str, float] = {}
        if cost_val is not None:
            price_row["USD"] = cost_val
        if listing_val is not None:
            price_row["BRL"] = listing_val
        row = Product(
            user_id=user_id,
            name=name[:255],
            cost_usd=cost_val,
            listing_price_brl=listing_val,
            aliexpress_url=_aliexpress_product_url(source=source, external_url=external_url),
            prices=price_row if price_row else None,
            status="active",
            source=source[:64],
            external_url=external_url,
            mined_at=mined,
            is_trending=is_trending,
        )
        db.add(row)
        db.flush()
        out: Dict[str, Any] = {
            "mining_persist": "inserted",
            "stub_persist": "inserted",
            "stub_product_id": row.id,
        }
        opp: Optional[Opportunity] = None
        if user_id is not None:
            opp = Opportunity(
                user_id=user_id,
                product_id=row.id,
                source=source[:64],
                external_url=external_url,
                name=name[:255],
                cost_usd=cost_val,
                status="open",
                mined_at=mined,
            )
            db.add(opp)
            db.flush()
            out["stub_opportunity_id"] = opp.id
            log_opp = opp.id
        else:
            log_opp = None
        db.commit()
        db.refresh(row)
        if opp is not None:
            db.refresh(opp)
        logger.info(
            "mining_persist: product_id=%s opportunity_id=%s source=%s user=%s",
            row.id,
            log_opp,
            source,
            (user_id[:8] + "…") if user_id else "public",
        )
        return out
    except Exception as e:
        logger.warning("mining_persist: falha ao gravar: %s", e)
        if db is not None:
            db.rollback()
        return {
            "mining_persist": "error",
            "stub_persist": "error",
            "stub_persist_reason": str(e)[:200],
        }
    finally:
        if db is not None:
            db.close()


def try_persist_stub_mined_product(
    *,
    source: str,
    name: str,
    external_url: str,
    cost_usd: Optional[float] = None,
    listing_brl: Optional[float] = None,
    requester_user_id: Optional[str] = None,
    is_trending: Optional[bool] = True,
) -> Dict[str, Any]:
    """Alias retrocompatível com o nome antigo."""
    return try_persist_mined_product(
        source=source,
        name=name,
        external_url=external_url,
        cost_usd=cost_usd,
        listing_brl=listing_brl,
        requester_user_id=requester_user_id,
        is_trending=is_trending,
    )
