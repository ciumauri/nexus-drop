import asyncio
import json

from fastapi import FastAPI, HTTPException, BackgroundTasks, Body, Header, Request
from fastapi.responses import StreamingResponse
from pydantic import BaseModel, Field, field_validator, model_validator
from typing import Annotated, Dict, Any, List, Optional
from datetime import datetime, timezone
import os
from dotenv import load_dotenv
from sqlalchemy import Date, cast, func as sa_func

# Load environment variables
load_dotenv()

from celery.result import AsyncResult
from src.Infrastructure.External.supabase_activity_log import log_nexus_activity
from src.Infrastructure.External.supabase_integrations import (
    PLATFORMS as INTEGRATION_PLATFORMS,
    fetch_integration_row,
    list_integrations_masked,
    upsert_integration,
)
from src.Infrastructure.Auth.supabase_jwt import get_supabase_jwt_secret, is_supabase_jwt_enforced
from src.Infrastructure.Auth.user_id import resolve_user_id_optional_jwt
from src.Application.Services.bulk_campaign_service import (
    BULK_MAX_ITEMS,
    run_bulk_for_products,
)
from src.Application.UseCases.publish_campaign_usecase import CampaignData, PublishResult
from src.Application.Services.bulk_publish_service import run_publish_bulk_for_user
from src.Infrastructure.celery_app import app as celery_worker_app
from src.Infrastructure.celery_tasks import (
    campaign_bulk_task,
    campaign_images_task,
    publish_bulk_task,
)
from src.Infrastructure.bulk_idempotency import (
    campaign_bulk_fingerprint,
    campaign_images_fingerprint,
    lookup_bulk_task_id,
    normalize_idempotency_key,
    publish_bulk_fingerprint,
    store_bulk_task_mapping,
)
from src.Infrastructure.task_owner_store import task_owner_get, task_owner_set
from src.Application.Services.listing_price_snapshot import (
    normalize_listing_prices_for_db,
)
from src.Application.Services.margin_guard_snapshot import implied_margin_pct
from src.Application.Services.margin_policy_stub import margin_alert_threshold_pct
from src.Application.Services.product_cognitive_service import score_product_cognitive
from src.nexus_runtime import (
    get_amazon_adapter,
    get_meli_adapter,
    get_orchestrator,
    get_publish_usecase,
    get_shopee_adapter,
)
from src.Application.Services.campaign_images_job import run_campaign_images_job
from src.Infrastructure.AI.openai_image_service import is_openai_image_configured

app = FastAPI(
    title="Nexus Drop Global API",
    description="Sistema de Arbitragem Global e Dropshipping por Impulso",
    version="1.0.0"
)

class ProductRequest(BaseModel):
    name: Optional[str] = Field(default=None, description="Nome do produto (novo produto)")
    cost_usd: Optional[float] = Field(default=None, gt=0, description="Custo em USD (novo produto)")
    aliexpress_url: Optional[str] = Field(default=None, description="URL AliExpress (novo produto)")
    existing_product_id: Optional[int] = Field(
        default=None,
        description="ID em products: reutiliza o produto e grava nova campanha (user_id tem de ser o dono).",
    )
    aliexpress_description: Optional[str] = Field(
        default=None,
        description="Descrição original (AliExpress); melhora a seleção cognitiva dos 7 pecados",
    )
    target_markets: List[str] = Field(default=["MELI"], description="Markplaces alvo")
    persist: bool = Field(
        default=True,
        description="Gravar produto/campanha no PostgreSQL com cognitive_selection",
    )
    user_id: Optional[str] = Field(
        default=None,
        description="Supabase auth.user.id (para filtrar campanhas por utilizador).",
    )
    source: Optional[str] = Field(
        default=None,
        description="Proveniência auto-mining (AM-*), gravada em products.source",
    )
    external_url: Optional[str] = Field(
        default=None,
        description="URL na fonte externa (paralelo a aliexpress_url quando aplicável)",
    )

    @model_validator(mode="after")
    def _require_fields_for_new_product(self):
        if self.existing_product_id is not None:
            return self
        if not self.name or self.cost_usd is None or not self.aliexpress_url:
            raise ValueError(
                "Para criar produto novo, envie name, cost_usd e aliexpress_url (ou use existing_product_id)."
            )
        return self

class CampaignResponse(BaseModel):
    product: Dict[str, Any]
    copies: Dict[str, Any]  # Mudado para Any para aceitar objetos
    image_prompts: Dict[str, Any]  # Mudado para Any
    strategy: Dict[str, Any]
    generated_images: Optional[Dict[str, Any]] = Field(
        default=None,
        description="IMG-1: metadados por gatilho (url DALL·E, modelo, etc.)",
    )
    campaign_id: Optional[int] = Field(
        default=None,
        description="ID interno (PostgreSQL) quando persistido",
    )
    persisted_at: Optional[str] = Field(
        default=None,
        description="ISO timestamp quando devolvido por endpoints que expõem persistência",
    )


class GenerateCampaignImagesBody(BaseModel):
    sins: Optional[List[str]] = Field(
        default=None,
        description="Chaves em image_prompts; omitir = todas (até NEXUS_DALLE_MAX_KEYS).",
    )


class GenerateCampaignImagesResponse(BaseModel):
    campaign_id: int
    generated: Dict[str, Any] = Field(default_factory=dict)
    errors: Dict[str, str] = Field(default_factory=dict)


class CampaignPatchBody(BaseModel):
    cover_image_sin: Optional[str] = Field(
        default=None,
        description="IMG-3: pecado cuja imagem gerada é capa no publish; null remove.",
    )


class ProductShortlistBody(BaseModel):
    in_shortlist: bool = Field(
        ...,
        description="true = favorito (Meus produtos); false = remover do atalho.",
    )


def _seller_shortlist_at_iso_for_list(
    p: Any,
    uid: Optional[str],
    mined_map: Dict[int, Any],
) -> Optional[str]:
    """Teus manuais: coluna no produto. Vitrine minerada: tabela ``user_mined_product_shortlist``."""
    if uid and p.user_id == uid:
        return p.seller_shortlist_at.isoformat() if p.seller_shortlist_at else None
    if uid and p.user_id is None and p.source:
        t = mined_map.get(p.id)
        return t.isoformat() if t else None
    return None


class CampaignListItem(BaseModel):
    campaign_id: int
    persisted_at: Optional[str] = None
    status: Optional[str] = None
    product: Dict[str, Any]
    strategy: Dict[str, Any] = Field(default_factory=dict)

class PublishRequest(BaseModel):
    campaign_data: CampaignData
    auto_publish: bool = Field(default=False, description="Publicar automaticamente nos marketplaces")
    target_markets: List[str] = Field(default=["MELI"], description="Markplaces para publicação")
    campaign_id: Optional[int] = Field(default=None, description="ID da campanha persistida")
    user_id: Optional[str] = Field(default=None, description="Supabase auth.user.id (dono)")

class PublishResponse(BaseModel):
    results: List[PublishResult]
    total_published: int
    success_rate: float


class BulkCampaignRequest(BaseModel):
    product_ids: List[int] = Field(
        ...,
        min_length=1,
        max_length=BULK_MAX_ITEMS,
        description="IDs em products (do utilizador)",
    )
    target_markets: List[str] = Field(default=["MELI"])
    publish: bool = Field(default=False, description="Publicar de imediato nos adaptadores configurados")
    user_id: Optional[str] = Field(
        default=None,
        description="Obrigatório só se SUPABASE_JWT_SECRET não estiver definido na API",
    )


class BulkCampaignItemResponse(BaseModel):
    product_id: int
    campaign_id: Optional[int] = None
    success: bool = False
    error: Optional[str] = None
    published: Optional[int] = None


class BulkCampaignResponse(BaseModel):
    results: List[BulkCampaignItemResponse]
    total: int
    ok: int


class TenantSummaryResponse(BaseModel):
    campaign_count: int
    product_count: int
    publication_count: int


class DailyMetricPoint(BaseModel):
    date: str
    campaigns_created: int
    publications_created: int


class TenantDailyMetricsResponse(BaseModel):
    days: int
    series: List[DailyMetricPoint]


class TenantMarginGuardLastResponse(BaseModel):
    """Último pulso horário com preview de margem (Redis; gravado pelo worker no `beat_tick`)."""

    updated_at: str
    threshold_pct: Optional[float] = None
    thin_margin_count: int = 0
    preview_rows: List[Dict[str, Any]] = Field(default_factory=list)
    margin_policy_violations: Optional[int] = None


class TenantPublicationRecentRow(BaseModel):
    """Publicação + custo produto + margem implícita USD (snapshot gravado no publish — SH-3)."""

    publication_id: int
    campaign_id: int
    product_id: int
    marketplace: str
    marketplace_listing_id: Optional[str] = None
    url: Optional[str] = None
    success: bool
    created_at: Optional[str] = None
    cost_usd: float
    listing_prices: Optional[Dict[str, float]] = None
    implied_margin_pct_usd: Optional[float] = None
    below_margin_threshold: Optional[bool] = None


class TenantPublicationsRecentResponse(BaseModel):
    threshold_pct: float
    rows: List[TenantPublicationRecentRow]


class TenantOpportunityRow(BaseModel):
    opportunity_id: int
    product_id: Optional[int] = None
    name: str
    cost_usd: Optional[float] = None
    listing_price_brl: Optional[float] = None
    source: str
    external_url: Optional[str] = None
    aliexpress_url: Optional[str] = None
    mined_at: Optional[str] = None
    status: str
    cognitive_selection: Optional[Dict[str, Any]] = None


class TenantOpportunitiesResponse(BaseModel):
    rows: List[TenantOpportunityRow]


class OpportunityStatusBody(BaseModel):
    status: str = Field(..., min_length=2, max_length=24)


class OpportunityBulkStatusBody(BaseModel):
    opportunity_ids: List[int] = Field(..., min_length=1)
    status: str = Field(..., min_length=2, max_length=24)

    @field_validator("opportunity_ids")
    @classmethod
    def _normalize_ids(cls, v: List[int]) -> List[int]:
        if any(i <= 0 for i in v):
            raise ValueError("opportunity_ids deve conter apenas IDs positivos.")
        out = list(dict.fromkeys(v))
        if len(out) > 50:
            raise ValueError("Máximo 50 oportunidades únicas por pedido.")
        return out


class TenantOpportunityBulkResponse(BaseModel):
    updated: int
    opportunity_ids: List[int]


_OPP_STATUS = frozenset({"open", "accepted", "dismissed", "converted"})


def _opportunity_activity_level(status: str) -> str:
    return "success" if status in ("accepted", "converted") else "info"


class IntegrationMaskedItem(BaseModel):
    platform: str
    is_active: bool
    updated_at: Optional[str] = None
    configured: Dict[str, Any] = Field(default_factory=dict)


class TenantIntegrationsResponse(BaseModel):
    remote_available: bool = Field(
        default=True,
        description="False quando SUPABASE_URL/SERVICE_ROLE_KEY não permitem ler integrations.",
    )
    integrations: List[IntegrationMaskedItem]


class IntegrationPutBody(BaseModel):
    """Campos opcionais: só chaves enviadas no JSON são aplicadas; strings vazias ignoram (mantém anterior)."""

    is_active: Optional[bool] = None
    client_id: Optional[str] = None
    client_secret: Optional[str] = None
    access_token: Optional[str] = None
    settings: Optional[Dict[str, str]] = None


class IntegrationPutResponse(BaseModel):
    ok: bool
    platform: str


class AdminPlatformStatusResponse(BaseModel):
    is_platform_admin: bool


class RuntimeSettingItemOut(BaseModel):
    key: str
    kind: str
    label: str
    description: str
    category: str
    default: Any
    effective_value: Any
    source: str


class AdminSessionResponse(BaseModel):
    """Um pedido: papel de admin + lista de settings (só preenchida se admin)."""

    is_platform_admin: bool
    settings: Optional[List[RuntimeSettingItemOut]] = None


class RuntimeSettingsGetResponse(BaseModel):
    settings: List[RuntimeSettingItemOut]


class RuntimeSettingsPutBody(BaseModel):
    updates: Dict[str, Any] = Field(default_factory=dict)
    remove_keys: List[str] = Field(default_factory=list)


class RuntimeSettingsPutResponse(BaseModel):
    ok: bool
    updated: int
    removed: int


class AdminMiningRunBody(BaseModel):
    """Corpo opcional: lista de jobs a enfileirar. Vazio ou omissa = ambos."""

    jobs: List[str] = Field(
        default_factory=list,
        description="marketplace_spy (AM-3, demanda) e aliexpress (AM-2, fonte). Lista vazia = ambos, ordem reversa.",
    )
    spy_channel_ids: Optional[List[str]] = Field(
        default=None,
        description=(
            "Só com jobs que incluem marketplace_spy. Subconjunto: meli_br, shopee_br, amazon_com_br, magalu_br. "
            "Omitido ou vazio = todos os canais permitidos por NEXUS_MARKETPLACE_SPY_CHANNELS."
        ),
    )


class AdminMiningRunTaskOut(BaseModel):
    task_name: str
    task_id: str


class AdminMiningRunResponse(BaseModel):
    ok: bool
    tasks: List[AdminMiningRunTaskOut]
    message: str


class AdminMiningSyncResponse(BaseModel):
    """Resultado de mineração corrida no processo da API (sem fila Celery)."""

    ok: bool
    jobs: List[str]
    marketplace_spy: Optional[Dict[str, Any]] = None
    aliexpress: Optional[Dict[str, Any]] = None
    message: str


class AdminMiningSeedDemoBody(BaseModel):
    count: int = Field(default=2, ge=1, le=5)


class AdminMiningSeedDemoResponse(BaseModel):
    ok: bool
    product_ids: List[int]
    opportunity_ids: List[int]
    message: str


def _validate_admin_spy_channel_ids(
    spy_channel_ids: Optional[List[str]],
    jobs: List[str],
) -> Optional[List[str]]:
    """Normaliza e valida ids do registry AM-3; ``None`` = sem filtro (todos os habilitados)."""
    if not spy_channel_ids:
        return None
    if "marketplace_spy" not in jobs:
        raise HTTPException(
            status_code=400,
            detail="spy_channel_ids só se usa quando jobs inclui marketplace_spy.",
        )
    from src.Application.Services.marketplace_spy.registry import list_registered_marketplace_spy_ids

    reg = set(list_registered_marketplace_spy_ids())
    norm: List[str] = []
    seen: set[str] = set()
    for raw in spy_channel_ids:
        if raw is None:
            continue
        x = str(raw).strip().lower()
        if not x or x in seen:
            continue
        if x not in reg:
            raise HTTPException(
                status_code=400,
                detail=f"spy_channel_ids: id desconhecido {raw!r}. Válidos: {', '.join(sorted(reg))}.",
            )
        seen.add(x)
        norm.append(x)
    return norm or None


def _normalize_admin_mining_jobs(raw: List[str]) -> List[str]:
    """Ordem canónica mineração reversa: AM-3 (marketplaces) → AM-2 (AliExpress)."""
    canonical = ("marketplace_spy", "aliexpress")
    ok_set = set(canonical)
    out: List[str] = []
    for j in raw:
        if j not in ok_set:
            raise HTTPException(
                status_code=400,
                detail=f"Job desconhecido: {j}. Use: {', '.join(canonical)}.",
            )
        if j not in out:
            out.append(j)
    if not out:
        return list(canonical)
    if set(out) == ok_set:
        return list(canonical)
    return out


def _admin_mining_sync_message(jobs: List[str]) -> str:
    """Texto curto alinhado com os blocos não nulos na resposta JSON."""
    has_spy = "marketplace_spy" in jobs
    has_ali = "aliexpress" in jobs
    if has_spy and has_ali:
        return "Mineração executada no servidor. Detalhe nos blocos `marketplace_spy` e `aliexpress`."
    if has_spy:
        return (
            "Mineração executada no servidor (só radar AM-3). "
            "Detalhe em `marketplace_spy`; `aliexpress` não foi pedido neste pedido."
        )
    if has_ali:
        return (
            "Mineração executada no servidor (só AM-2 AliExpress). "
            "Detalhe em `aliexpress`; `marketplace_spy` não foi pedido neste pedido."
        )
    return "Mineração executada no servidor."


def _merged_integration_settings(
    platform: str,
    prev_settings: Dict[str, Any],
    body: IntegrationPutBody,
) -> Dict[str, Any]:
    merged = dict(prev_settings)
    raw = body.model_dump(exclude_unset=True)
    if platform == "meli":
        for k in ("client_id", "client_secret", "access_token"):
            if k not in raw:
                continue
            v = raw[k]
            if isinstance(v, str) and v.strip():
                merged[k] = v
        extra = raw.get("settings")
        if isinstance(extra, dict):
            for k, v in extra.items():
                if isinstance(v, str) and v.strip():
                    merged[str(k)] = v
        return merged
    extra = raw.get("settings")
    if isinstance(extra, dict):
        for k, v in extra.items():
            if isinstance(v, str) and v.strip():
                merged[str(k)] = v
    for k in ("client_id", "client_secret", "access_token"):
        if k not in raw:
            continue
        v = raw[k]
        if isinstance(v, str) and v.strip():
            merged[k] = v
    return merged


class BulkPublishCampaignRequest(BaseModel):
    campaign_ids: List[int] = Field(
        ...,
        min_length=1,
        max_length=BULK_MAX_ITEMS,
        description="IDs em campaigns (do utilizador)",
    )
    target_markets: List[str] = Field(default=["MELI"])
    user_id: Optional[str] = Field(
        default=None,
        description="Obrigatório só se JWT não estiver configurado na API",
    )


class BulkPublishItemResponse(BaseModel):
    campaign_id: int
    success: bool = False
    error: Optional[str] = None
    marketplaces_attempted: int = 0
    marketplaces_ok: int = 0


class BulkPublishCampaignResponse(BaseModel):
    results: List[BulkPublishItemResponse]
    total: int
    ok: int


class TaskAcceptedResponse(BaseModel):
    task_id: str
    status: str = "accepted"
    poll_path: str
    stream_path: str = Field(
        description="GET SSE (`text/event-stream`): servidor mantém ligação e envia estados — evita polling no browser.",
    )
    reused: bool = Field(
        default=False,
        description="True se este task_id já existia (Idempotency-Key ou dedup por corpo recente).",
    )


def _task_accepted(task_id: str, *, reused: bool = False) -> TaskAcceptedResponse:
    return TaskAcceptedResponse(
        task_id=task_id,
        poll_path=f"/tasks/{task_id}",
        stream_path=f"/tasks/{task_id}/events",
        reused=reused,
    )


class TaskStatusResponse(BaseModel):
    task_id: str
    state: str
    result: Optional[Dict[str, Any]] = None
    error: Optional[str] = None
    progress: Optional[int] = Field(
        default=None,
        description="0–100 durante execução (Celery meta); 100 em SUCCESS.",
    )
    current: Optional[int] = Field(
        default=None, description="Itens concluídos no lote (quando disponível)."
    )
    total: Optional[int] = Field(
        default=None, description="Total de itens no lote (quando disponível)."
    )


def _publish_campaign_async_task(publish_uc: Any, campaign_data: Any, user_id: Optional[str]) -> None:
    """BackgroundTasks: publicação com credenciais por tenant quando `user_id` está definido."""
    publish_uc.execute(campaign_data, user_id=user_id)


def _celery_task_progress_fields(ar: AsyncResult) -> tuple[Optional[int], Optional[int], Optional[int]]:
    info = ar.info
    if not isinstance(info, dict):
        return None, None, None
    prog = info.get("progress")
    cur = info.get("current")
    tot = info.get("total")
    p_int = int(prog) if isinstance(prog, (int, float)) else None
    c_int = int(cur) if isinstance(cur, (int, float)) else None
    t_int = int(tot) if isinstance(tot, (int, float)) else None
    return p_int, c_int, t_int


def _task_status_snapshot_dict(task_id: str, ar: AsyncResult) -> Dict[str, Any]:
    """Payload alinhado com TaskStatusResponse (poll + eventos SSE)."""
    st = ar.state
    prog, cur, tot = _celery_task_progress_fields(ar)
    if st == "SUCCESS":
        res = ar.result
        payload: Optional[Dict[str, Any]] = None
        if isinstance(res, dict):
            payload = res
        elif res is not None:
            payload = {"detail": str(res)}
        t_done = tot
        if isinstance(res, dict) and isinstance(res.get("total"), int):
            t_done = int(res["total"])
        return {
            "task_id": task_id,
            "state": st,
            "result": payload,
            "progress": 100,
            "current": t_done,
            "total": t_done,
        }
    if st == "FAILURE":
        err_msg: Optional[str] = None
        try:
            err_msg = str(ar.result) if ar.result is not None else None
        except Exception:
            err_msg = "Tarefa falhou"
        if err_msg and len(err_msg) > 2000:
            err_msg = err_msg[:2000] + "…"
        return {
            "task_id": task_id,
            "state": st,
            "error": err_msg,
            "progress": prog,
            "current": cur,
            "total": tot,
        }
    return {
        "task_id": task_id,
        "state": st,
        "progress": prog,
        "current": cur,
        "total": tot,
    }


def _task_status_sse_max_seconds() -> int:
    from src.Infrastructure.Config.runtime_settings import get_runtime_int

    n = get_runtime_int("NEXUS_TASK_SSE_MAX_SEC", 2700)
    if n < 60:
        return 60
    if n > 7200:
        return 7200
    return n


# Orquestrador e marketplaces (lazy singleton em nexus_runtime.py; partilhado com Celery)
orchestrator = get_orchestrator()
publish_usecase = get_publish_usecase()
meli_adapter = get_meli_adapter()
amazon_adapter = get_amazon_adapter()
shopee_adapter = get_shopee_adapter()

@app.get("/")
def read_root():
    return {
        "status": "Nexus Drop Online", 
        "engine": "ImpulseCore v1",
        "marketplaces": {
            "meli": meli_adapter is not None,
            "amazon": amazon_adapter is not None,
            "shopee": shopee_adapter is not None
        }
    }


@app.get("/tenant/summary", response_model=TenantSummaryResponse)
def tenant_summary(
    authorization: Annotated[Optional[str], Header()] = None,
    user_id: Optional[str] = None,
):
    """Contagens por utilizador (campanhas, produtos, publicações persistidas)."""
    from src.Infrastructure.Persistence.database import SessionLocal
    from src.Infrastructure.Persistence.models import Campaign, Product, Publication

    uid = resolve_user_id_optional_jwt(authorization, user_id)
    db = SessionLocal()
    try:
        cc = (
            db.query(sa_func.count(Campaign.id))
            .filter(Campaign.user_id == uid)
            .scalar()
        ) or 0
        pc = (
            db.query(sa_func.count(Product.id))
            .filter(Product.user_id == uid)
            .scalar()
        ) or 0
        pubc = (
            db.query(sa_func.count(Publication.id))
            .filter(Publication.user_id == uid)
            .scalar()
        ) or 0
        return TenantSummaryResponse(
            campaign_count=int(cc),
            product_count=int(pc),
            publication_count=int(pubc),
        )
    finally:
        db.close()


@app.get("/tenant/margin-guard/last", response_model=TenantMarginGuardLastResponse)
def tenant_margin_guard_last(
    authorization: Annotated[Optional[str], Header()] = None,
    user_id: Optional[str] = None,
):
    """Snapshot por tenant do último `nexus.beat_tick` com preview de margem (requer Redis + worker)."""
    from src.Infrastructure.sh_user_margin_snapshot import get_user_margin_snapshot

    uid = resolve_user_id_optional_jwt(authorization, user_id)
    data = get_user_margin_snapshot(uid)
    if not data:
        raise HTTPException(
            status_code=404,
            detail="Sem snapshot MarginGuard em Redis. Confirma worker, beat e REDIS_URL na API.",
        )
    return TenantMarginGuardLastResponse(
        updated_at=str(data.get("updated_at") or ""),
        threshold_pct=data.get("threshold_pct"),
        thin_margin_count=int(data.get("thin_margin_count") or 0),
        preview_rows=list(data.get("preview_rows") or []),
        margin_policy_violations=data.get("margin_policy_violations"),
    )


@app.get("/tenant/publications/recent", response_model=TenantPublicationsRecentResponse)
def tenant_publications_recent(
    authorization: Annotated[Optional[str], Header()] = None,
    user_id: Optional[str] = None,
    limit: int = 25,
):
    """Últimas publicações do tenant com snapshot de preços listados e margem implícita (USD vs custo)."""
    from src.Infrastructure.Persistence.database import SessionLocal
    from src.Infrastructure.Persistence.models import Campaign, Product, Publication

    uid = resolve_user_id_optional_jwt(authorization, user_id)
    lim = min(max(int(limit), 1), 100)
    threshold = margin_alert_threshold_pct()
    db = SessionLocal()
    out_rows: List[TenantPublicationRecentRow] = []
    try:
        q = (
            db.query(Publication, Campaign, Product)
            .join(Campaign, Campaign.id == Publication.campaign_id)
            .join(Product, Product.id == Campaign.product_id)
            .filter(Publication.user_id == uid)
            .order_by(Publication.created_at.desc())
            .limit(lim)
        )
        for pub, _camp, prod in q.all():
            lp = pub.listing_prices if isinstance(pub.listing_prices, dict) else None
            list_usd: Optional[float] = None
            if lp:
                raw = lp.get("USD")
                try:
                    list_usd = float(raw) if raw is not None else None
                except (TypeError, ValueError):
                    list_usd = None
            cost = float(prod.cost_usd or 0)
            imp = implied_margin_pct(cost, list_usd) if list_usd is not None else None
            below = imp < threshold if imp is not None else None
            out_rows.append(
                TenantPublicationRecentRow(
                    publication_id=pub.id,
                    campaign_id=pub.campaign_id,
                    product_id=prod.id,
                    marketplace=pub.marketplace,
                    marketplace_listing_id=(pub.product_id or None),
                    url=pub.url,
                    success=bool(pub.success),
                    created_at=(pub.created_at.isoformat() if pub.created_at else None),
                    cost_usd=cost,
                    listing_prices=lp,
                    implied_margin_pct_usd=imp,
                    below_margin_threshold=below,
                )
            )
        return TenantPublicationsRecentResponse(threshold_pct=threshold, rows=out_rows)
    finally:
        db.close()


@app.get("/tenant/opportunities", response_model=TenantOpportunitiesResponse)
def tenant_opportunities_list(
    authorization: Annotated[Optional[str], Header()] = None,
    user_id: Optional[str] = None,
    limit: int = 50,
    include_dismissed: bool = False,
):
    """AM-5: fila `opportunities` do tenant (requer migração 008)."""
    from src.Infrastructure.Persistence.database import SessionLocal
    from src.Infrastructure.Persistence.models import Opportunity, Product

    uid = resolve_user_id_optional_jwt(authorization, user_id)
    lim = min(max(int(limit), 1), 100)
    db = SessionLocal()
    rows_out: List[TenantOpportunityRow] = []
    try:
        q = db.query(Opportunity).filter(Opportunity.user_id == uid)
        if not include_dismissed:
            q = q.filter(Opportunity.status != "dismissed")
        q = q.order_by(Opportunity.created_at.desc()).limit(lim)
        prod_cache: Dict[int, tuple[Optional[str], Optional[float]]] = {}
        for o in q.all():
            ali: Optional[str] = None
            list_brl: Optional[float] = None
            if o.product_id:
                if o.product_id not in prod_cache:
                    pr = db.query(Product).filter(Product.id == o.product_id).first()
                    if pr:
                        lp = getattr(pr, "listing_price_brl", None)
                        prod_cache[o.product_id] = (
                            pr.aliexpress_url,
                            float(lp) if lp is not None else None,
                        )
                    else:
                        prod_cache[o.product_id] = (None, None)
                ali, list_brl = prod_cache[o.product_id]
            rows_out.append(
                TenantOpportunityRow(
                    opportunity_id=o.id,
                    product_id=o.product_id,
                    name=o.name,
                    cost_usd=(float(o.cost_usd) if o.cost_usd is not None else None),
                    listing_price_brl=list_brl,
                    source=o.source,
                    external_url=o.external_url,
                    aliexpress_url=ali,
                    mined_at=(o.mined_at.isoformat() if o.mined_at else None),
                    status=(o.status or "open"),
                    cognitive_selection=o.cognitive_selection
                    if isinstance(o.cognitive_selection, dict)
                    else None,
                )
            )
        return TenantOpportunitiesResponse(rows=rows_out)
    finally:
        db.close()


@app.patch("/tenant/opportunities/{opportunity_id}/status", response_model=TenantOpportunityRow)
def tenant_opportunity_set_status(
    opportunity_id: int,
    body: OpportunityStatusBody,
    authorization: Annotated[Optional[str], Header()] = None,
    user_id: Optional[str] = None,
):
    """Atualiza estado da oportunidade (aceitar / dispensar / convertido)."""
    from src.Infrastructure.Persistence.database import SessionLocal
    from src.Infrastructure.Persistence.models import Opportunity, Product

    uid = resolve_user_id_optional_jwt(authorization, user_id)
    st = body.status.strip().lower()
    if st not in _OPP_STATUS:
        raise HTTPException(
            status_code=400,
            detail=f"status inválido. Usar: {', '.join(sorted(_OPP_STATUS))}",
        )
    db = SessionLocal()
    try:
        o = (
            db.query(Opportunity)
            .filter(Opportunity.id == opportunity_id, Opportunity.user_id == uid)
            .first()
        )
        if o is None:
            raise HTTPException(status_code=404, detail="Oportunidade não encontrada.")
        o.status = st
        db.commit()
        db.refresh(o)
        ali: Optional[str] = None
        list_brl: Optional[float] = None
        if o.product_id:
            pr = db.query(Product).filter(Product.id == o.product_id).first()
            if pr:
                ali = pr.aliexpress_url
                lp = getattr(pr, "listing_price_brl", None)
                list_brl = float(lp) if lp is not None else None
        label = (o.name or "—").strip()[:120] or "—"
        log_nexus_activity(
            uid,
            f"Oportunidade ({label}) → {st}",
            _opportunity_activity_level(st),
            {
                "source": "tenant/opportunities/status",
                "opportunity_id": o.id,
                "product_id": o.product_id,
                "status": st,
            },
        )
        return TenantOpportunityRow(
            opportunity_id=o.id,
            product_id=o.product_id,
            name=o.name,
            cost_usd=(float(o.cost_usd) if o.cost_usd is not None else None),
            listing_price_brl=list_brl,
            source=o.source,
            external_url=o.external_url,
            aliexpress_url=ali,
            mined_at=(o.mined_at.isoformat() if o.mined_at else None),
            status=o.status,
            cognitive_selection=o.cognitive_selection
            if isinstance(o.cognitive_selection, dict)
            else None,
        )
    finally:
        db.close()


@app.patch("/tenant/opportunities/bulk-status", response_model=TenantOpportunityBulkResponse)
def tenant_opportunities_bulk_status(
    body: OpportunityBulkStatusBody,
    authorization: Annotated[Optional[str], Header()] = None,
    user_id: Optional[str] = None,
):
    """AM-5 / UI-2: atualiza estado de várias oportunidades do tenant num único pedido."""
    from src.Infrastructure.Persistence.database import SessionLocal
    from src.Infrastructure.Persistence.models import Opportunity

    uid = resolve_user_id_optional_jwt(authorization, user_id)
    st = body.status.strip().lower()
    if st not in _OPP_STATUS:
        raise HTTPException(
            status_code=400,
            detail=f"status inválido. Usar: {', '.join(sorted(_OPP_STATUS))}",
        )
    ids = body.opportunity_ids
    db = SessionLocal()
    try:
        rows = (
            db.query(Opportunity)
            .filter(Opportunity.user_id == uid, Opportunity.id.in_(ids))
            .all()
        )
        for o in rows:
            o.status = st
        db.commit()
        out_ids = [o.id for o in rows]
        if out_ids:
            log_nexus_activity(
                uid,
                f"{len(out_ids)} oportunidade(s) → {st}",
                _opportunity_activity_level(st),
                {
                    "source": "tenant/opportunities/bulk-status",
                    "status": st,
                    "updated": len(out_ids),
                    "opportunity_ids_head": out_ids[:12],
                },
            )
        return TenantOpportunityBulkResponse(updated=len(out_ids), opportunity_ids=out_ids)
    finally:
        db.close()


@app.get("/tenant/metrics/daily", response_model=TenantDailyMetricsResponse)
def tenant_metrics_daily(
    authorization: Annotated[Optional[str], Header()] = None,
    user_id: Optional[str] = None,
    days: int = 14,
):
    """Série diária (PostgreSQL): campanhas e publicações criadas por `created_at`, últimos N dias."""
    from datetime import datetime, timedelta, timezone

    from src.Infrastructure.Persistence.database import SessionLocal
    from src.Infrastructure.Persistence.models import Campaign, Publication

    uid = resolve_user_id_optional_jwt(authorization, user_id)
    n = min(max(int(days), 1), 90)
    end = datetime.now(timezone.utc).date()
    start = end - timedelta(days=n - 1)

    db = SessionLocal()
    try:
        day_c = cast(Campaign.created_at, Date)
        rows_c = (
            db.query(day_c, sa_func.count(Campaign.id))
            .filter(Campaign.user_id == uid)
            .filter(day_c >= start)
            .filter(day_c <= end)
            .group_by(day_c)
            .all()
        )
        cmap = {r[0]: int(r[1]) for r in rows_c if r[0] is not None}

        day_p = cast(Publication.created_at, Date)
        rows_p = (
            db.query(day_p, sa_func.count(Publication.id))
            .filter(Publication.user_id == uid)
            .filter(day_p >= start)
            .filter(day_p <= end)
            .group_by(day_p)
            .all()
        )
        pmap = {r[0]: int(r[1]) for r in rows_p if r[0] is not None}

        series: List[DailyMetricPoint] = []
        cur = start
        while cur <= end:
            series.append(
                DailyMetricPoint(
                    date=cur.isoformat(),
                    campaigns_created=cmap.get(cur, 0),
                    publications_created=pmap.get(cur, 0),
                )
            )
            cur += timedelta(days=1)

        return TenantDailyMetricsResponse(days=n, series=series)
    finally:
        db.close()


def _default_integration_items() -> List[IntegrationMaskedItem]:
    blank = {"has_client_id": False, "has_client_secret": False, "has_access_token": False}
    return [
        IntegrationMaskedItem(platform=p, is_active=True, updated_at=None, configured=blank)
        for p in sorted(INTEGRATION_PLATFORMS)
    ]


def _build_runtime_setting_items() -> List[RuntimeSettingItemOut]:
    from src.Infrastructure.Config.runtime_settings import (
        effective_runtime_value,
        prime_runtime_settings_cache,
        runtime_setting_definitions,
        source_for_key,
    )

    prime_runtime_settings_cache()
    items: List[RuntimeSettingItemOut] = []
    for d in runtime_setting_definitions():
        k = d["key"]
        items.append(
            RuntimeSettingItemOut(
                key=k,
                kind=d["kind"],
                label=d["label"],
                description=d["description"],
                category=d["category"],
                default=d["default"],
                effective_value=effective_runtime_value(k),
                source=source_for_key(k),
            )
        )
    return items


@app.get("/tenant/admin/status", response_model=AdminPlatformStatusResponse)
def tenant_admin_platform_status(
    authorization: Annotated[Optional[str], Header()] = None,
    user_id: Optional[str] = None,
):
    """Indica se o utilizador autenticado é administrador da plataforma (`profiles.is_platform_admin`)."""
    from src.Infrastructure.Auth.platform_admin import is_platform_admin
    from src.Infrastructure.Persistence.database import SessionLocal

    uid = resolve_user_id_optional_jwt(authorization, user_id)
    db = SessionLocal()
    try:
        return AdminPlatformStatusResponse(is_platform_admin=is_platform_admin(db, uid))
    finally:
        db.close()


@app.get("/tenant/admin/session", response_model=AdminSessionResponse)
def tenant_admin_session(
    authorization: Annotated[Optional[str], Header()] = None,
    user_id: Optional[str] = None,
):
    """Admin + lista de runtime settings num único pedido (menos latência no separador Definições)."""
    from src.Infrastructure.Auth.platform_admin import is_platform_admin
    from src.Infrastructure.Persistence.database import SessionLocal

    uid = resolve_user_id_optional_jwt(authorization, user_id)
    db = SessionLocal()
    try:
        if not is_platform_admin(db, uid):
            return AdminSessionResponse(is_platform_admin=False, settings=None)
        return AdminSessionResponse(
            is_platform_admin=True,
            settings=_build_runtime_setting_items(),
        )
    finally:
        db.close()


@app.get("/tenant/admin/runtime-settings", response_model=RuntimeSettingsGetResponse)
def tenant_admin_runtime_settings_get(
    authorization: Annotated[Optional[str], Header()] = None,
    user_id: Optional[str] = None,
):
    from src.Infrastructure.Auth.platform_admin import is_platform_admin
    from src.Infrastructure.Persistence.database import SessionLocal

    uid = resolve_user_id_optional_jwt(authorization, user_id)
    db = SessionLocal()
    try:
        if not is_platform_admin(db, uid):
            raise HTTPException(status_code=403, detail="Apenas administradores da plataforma.")
    finally:
        db.close()

    return RuntimeSettingsGetResponse(settings=_build_runtime_setting_items())


@app.put("/tenant/admin/runtime-settings", response_model=RuntimeSettingsPutResponse)
def tenant_admin_runtime_settings_put(
    body: RuntimeSettingsPutBody,
    authorization: Annotated[Optional[str], Header()] = None,
    user_id: Optional[str] = None,
):
    from src.Infrastructure.Auth.platform_admin import is_platform_admin
    from src.Infrastructure.Config.runtime_settings import (
        RUNTIME_SETTING_KEYS,
        delete_runtime_setting_keys,
        invalidate_runtime_settings_cache,
        parse_put_value,
        upsert_runtime_settings,
    )
    from src.Infrastructure.Persistence.database import SessionLocal

    uid = resolve_user_id_optional_jwt(authorization, user_id)
    db = SessionLocal()
    try:
        if not is_platform_admin(db, uid):
            raise HTTPException(status_code=403, detail="Apenas administradores da plataforma.")
        allowed = set(RUNTIME_SETTING_KEYS)
        for rk in body.remove_keys:
            if rk not in allowed:
                raise HTTPException(status_code=400, detail=f"Chave inválida para remover: {rk}")
        for uk in body.updates:
            if uk not in allowed:
                raise HTTPException(status_code=400, detail=f"Chave desconhecida: {uk}")
        to_store: Dict[str, str] = {}
        for k, v in body.updates.items():
            try:
                to_store[k] = parse_put_value(k, v)
            except ValueError as e:
                raise HTTPException(status_code=400, detail=str(e)) from e
        if to_store:
            upsert_runtime_settings(db, to_store)
        removed = 0
        if body.remove_keys:
            delete_runtime_setting_keys(db, list(body.remove_keys))
            removed = len(body.remove_keys)
        db.commit()
        invalidate_runtime_settings_cache()
        return RuntimeSettingsPutResponse(ok=True, updated=len(to_store), removed=removed)
    except HTTPException:
        db.rollback()
        raise
    except Exception:
        db.rollback()
        raise
    finally:
        db.close()


@app.post("/tenant/admin/mining/run", response_model=AdminMiningRunResponse)
def tenant_admin_mining_run(
    body: AdminMiningRunBody,
    authorization: Annotated[Optional[str], Header()] = None,
    user_id: Optional[str] = None,
):
    """Enfileira mineração reversa (AM-3 → AM-2 quando ambos). Requer worker + Redis; só `is_platform_admin`."""
    from src.Infrastructure.Auth.platform_admin import is_platform_admin
    from src.Infrastructure.Persistence.database import SessionLocal
    from src.Infrastructure.celery_tasks import mining_aliexpress_tick, mining_marketplace_spy_tick

    uid = resolve_user_id_optional_jwt(authorization, user_id)
    db = SessionLocal()
    try:
        if not is_platform_admin(db, uid):
            raise HTTPException(status_code=403, detail="Apenas administradores da plataforma.")
    finally:
        db.close()

    jobs = _normalize_admin_mining_jobs(body.jobs)
    spy_filter = _validate_admin_spy_channel_ids(body.spy_channel_ids, jobs)
    tasks_out: List[AdminMiningRunTaskOut] = []
    try:
        for job in jobs:
            if job == "marketplace_spy":
                mr = (
                    mining_marketplace_spy_tick.delay(spy_channel_ids=spy_filter)
                    if spy_filter is not None
                    else mining_marketplace_spy_tick.delay()
                )
                tasks_out.append(
                    AdminMiningRunTaskOut(
                        task_name="nexus.mining_marketplace_spy_tick",
                        task_id=str(mr.id),
                    )
                )
            elif job == "aliexpress":
                ar = mining_aliexpress_tick.delay()
                tasks_out.append(
                    AdminMiningRunTaskOut(
                        task_name="nexus.mining_aliexpress_tick",
                        task_id=str(ar.id),
                    )
                )
    except Exception as e:
        raise HTTPException(
            status_code=503,
            detail=f"Celery ou Redis indisponível — não foi possível enfileirar: {str(e)[:240]}",
        ) from e

    return AdminMiningRunResponse(
        ok=True,
        tasks=tasks_out,
        message="Tarefas enfileiradas. Confirma que o worker Celery está a consumir a fila `nexus`.",
    )


@app.post("/tenant/admin/mining/execute-sync", response_model=AdminMiningSyncResponse)
def tenant_admin_mining_execute_sync(
    body: AdminMiningRunBody,
    authorization: Annotated[Optional[str], Header()] = None,
    user_id: Optional[str] = None,
):
    """Executa AM-3 e/ou AM-2 já neste pedido (ignora cron e não usa Redis/Celery). Pode demorar (HTTP aos marketplaces)."""
    from src.Application.Services.aliexpress_mining_stub import run_aliexpress_mining_scan_stub
    from src.Application.Services.marketplace_spy.service import run_marketplace_spy_tick
    from src.Infrastructure.Auth.platform_admin import is_platform_admin
    from src.Infrastructure.Config.runtime_settings import get_runtime_bool
    from src.Infrastructure.Persistence.database import SessionLocal

    uid = resolve_user_id_optional_jwt(authorization, user_id)
    db = SessionLocal()
    try:
        if not is_platform_admin(db, uid):
            raise HTTPException(status_code=403, detail="Apenas administradores da plataforma.")
    finally:
        db.close()

    jobs = _normalize_admin_mining_jobs(body.jobs)
    spy_filter = _validate_admin_spy_channel_ids(body.spy_channel_ids, jobs)
    spy_out: Optional[Dict[str, Any]] = None
    ali_out: Optional[Dict[str, Any]] = None

    if "marketplace_spy" in jobs:
        if get_runtime_bool("NEXUS_MINING_SHOPEE_DISABLED", default=False):
            spy_out = {"skipped": True, "reason": "NEXUS_MINING_SHOPEE_DISABLED"}
        else:
            spy_out = run_marketplace_spy_tick(
                requester_user_id=uid,
                spy_channel_ids=spy_filter,
            )

    if "aliexpress" in jobs:
        if get_runtime_bool("NEXUS_MINING_ALIEXPRESS_DISABLED", default=False):
            ali_out = {"skipped": True, "reason": "NEXUS_MINING_ALIEXPRESS_DISABLED"}
        else:
            ali_out = run_aliexpress_mining_scan_stub(requester_user_id=uid)

    return AdminMiningSyncResponse(
        ok=True,
        jobs=list(jobs),
        marketplace_spy=spy_out,
        aliexpress=ali_out,
        message=_admin_mining_sync_message(list(jobs)),
    )


@app.post("/tenant/admin/mining/seed-demo", response_model=AdminMiningSeedDemoResponse)
def tenant_admin_mining_seed_demo(
    body: AdminMiningSeedDemoBody,
    authorization: Annotated[Optional[str], Header()] = None,
    user_id: Optional[str] = None,
):
    """Grava produtos com `source` na vitrine pública (`user_id` NULL) — útil quando o worker/stub ainda não corre."""
    from src.Application.Services.mining_admin_seed import run_admin_seed_demo_mined
    from src.Infrastructure.Auth.platform_admin import is_platform_admin
    from src.Infrastructure.Persistence.database import SessionLocal

    uid = resolve_user_id_optional_jwt(authorization, user_id)
    db = SessionLocal()
    try:
        if not is_platform_admin(db, uid):
            raise HTTPException(status_code=403, detail="Apenas administradores da plataforma.")
    finally:
        db.close()

    out = run_admin_seed_demo_mined(uid, body.count)
    if not out["ok"]:
        raise HTTPException(status_code=500, detail=out.get("error") or "Falha ao inserir linhas demo")
    n = len(out["product_ids"])
    return AdminMiningSeedDemoResponse(
        ok=True,
        product_ids=out["product_ids"],
        opportunity_ids=out["opportunity_ids"],
        message=f"Inseridos {n} produtos na vitrine pública de mineração. Abre /produtos para veres.",
    )


@app.get("/tenant/integrations", response_model=TenantIntegrationsResponse)
def tenant_integrations(
    authorization: Annotated[Optional[str], Header()] = None,
    user_id: Optional[str] = None,
):
    """Credenciais por marketplace (Supabase `integrations`); resposta mascarada."""
    uid = resolve_user_id_optional_jwt(authorization, user_id)
    rows = list_integrations_masked(uid)
    if rows is None:
        return TenantIntegrationsResponse(
            remote_available=False,
            integrations=_default_integration_items(),
        )
    return TenantIntegrationsResponse(
        remote_available=True,
        integrations=[IntegrationMaskedItem(**r) for r in rows],
    )


@app.put("/tenant/integrations/{platform}", response_model=IntegrationPutResponse)
def tenant_integration_put(
    platform: str,
    body: IntegrationPutBody,
    authorization: Annotated[Optional[str], Header()] = None,
    user_id: Optional[str] = None,
):
    if platform not in INTEGRATION_PLATFORMS:
        raise HTTPException(status_code=404, detail="Plataforma desconhecida.")
    uid = resolve_user_id_optional_jwt(authorization, user_id)
    if list_integrations_masked(uid) is None:
        raise HTTPException(
            status_code=503,
            detail="Integrações remotas indisponíveis: defina SUPABASE_URL e SUPABASE_SERVICE_ROLE_KEY na API.",
        )
    prev = fetch_integration_row(uid, platform)
    prev_settings: Dict[str, Any] = (prev or {}).get("settings") or {}
    if not isinstance(prev_settings, dict):
        prev_settings = {}
    merged = _merged_integration_settings(platform, prev_settings, body)
    raw_dump = body.model_dump(exclude_unset=True)
    is_active = (
        raw_dump["is_active"]
        if "is_active" in raw_dump and raw_dump["is_active"] is not None
        else (prev["is_active"] if prev else True)
    )
    if not upsert_integration(uid, platform, merged, bool(is_active)):
        raise HTTPException(status_code=502, detail="Falha ao gravar integração no Supabase.")
    return IntegrationPutResponse(ok=True, platform=platform)


@app.post("/campaign/generate", response_model=CampaignResponse)
def generate_campaign(
    request: ProductRequest,
    authorization: Annotated[Optional[str], Header()] = None,
):
    """Gera campanha completa para dropshipping global"""
    try:
        jwt_enforced = is_supabase_jwt_enforced()
        payload = request.model_dump(exclude_none=True)
        # Com JWT ativo: sempre autenticar (evita abuso de LLM com persist=false sem token).
        if jwt_enforced:
            payload["user_id"] = resolve_user_id_optional_jwt(
                authorization, request.user_id
            )
        uid_for_log: Optional[str] = payload.get("user_id")
        campaign = orchestrator.generate_campaign(payload)
        campaign_id = _extract_campaign_id(campaign.get("strategy"))
        if uid_for_log:
            ca = (campaign.get("strategy") or {}).get("cognitive_arbitrage") or {}
            pecado = ca.get("pecado_primario")
            pname = (campaign.get("product") or {}).get("name") or "Produto"
            log_nexus_activity(
                uid_for_log,
                f"Campanha gerada: {pname}",
                "success",
                {
                    "sin": pecado,
                    "campaign_id": campaign_id,
                    "source": "campaign/generate",
                },
            )
        return CampaignResponse(
            product=campaign["product"],
            copies=campaign["copies"],
            image_prompts=campaign["image_prompts"],
            strategy=campaign["strategy"],
            generated_images=None,
            campaign_id=campaign_id,
            persisted_at=None,
        )
    except HTTPException:
        raise
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@app.post("/campaign/bulk", response_model=BulkCampaignResponse)
def campaign_bulk(
    request: BulkCampaignRequest,
    authorization: Annotated[Optional[str], Header()] = None,
):
    """
    Gera uma campanha por produto (reutiliza linha em `products`).
    Com `SUPABASE_JWT_SECRET` definido, envie `Authorization: Bearer` (access token do Supabase).
    """
    try:
        uid = resolve_user_id_optional_jwt(authorization, request.user_id)
        summary = run_bulk_for_products(
            user_id=uid,
            product_ids=request.product_ids,
            target_markets=request.target_markets,
            publish=request.publish,
            orchestrator=orchestrator,
            publish_usecase=publish_usecase,
        )
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))
    return BulkCampaignResponse(
        results=[
            BulkCampaignItemResponse(
                product_id=r.product_id,
                campaign_id=r.campaign_id,
                success=r.success,
                error=r.error,
                published=r.published,
            )
            for r in summary.results
        ],
        total=len(summary.results),
        ok=summary.ok_count,
    )


@app.post("/campaign/bulk/async", response_model=TaskAcceptedResponse, status_code=202)
def campaign_bulk_async(
    request: BulkCampaignRequest,
    authorization: Annotated[Optional[str], Header()] = None,
    idempotency_key: Annotated[
        Optional[str],
        Header(alias="Idempotency-Key", convert_underscores=False),
    ] = None,
):
    """Enfileira geração em lote no Celery. Requer Redis + worker. Estado: GET /tasks/{task_id} ou SSE GET /tasks/{task_id}/events."""
    uid = resolve_user_id_optional_jwt(authorization, request.user_id)
    idem = normalize_idempotency_key(idempotency_key)
    fp = campaign_bulk_fingerprint(
        uid,
        list(request.product_ids),
        list(request.target_markets),
        request.publish,
    )
    existing = lookup_bulk_task_id(
        user_id=uid,
        kind="campaign_bulk",
        idempotency_key=idem,
        body_fingerprint=fp,
    )
    if existing:
        task_owner_set(existing, uid)
        return _task_accepted(existing, reused=True)
    ar = campaign_bulk_task.delay(
        user_id=uid,
        product_ids=list(request.product_ids),
        target_markets=list(request.target_markets),
        publish=request.publish,
    )
    if not task_owner_set(ar.id, uid):
        raise HTTPException(
            status_code=503,
            detail="Fila indisponível (REDIS_URL ou Redis). Use POST /campaign/bulk síncrono.",
        )
    store_bulk_task_mapping(
        user_id=uid,
        kind="campaign_bulk",
        task_id=ar.id,
        idempotency_key=idem,
        body_fingerprint=fp,
    )
    return _task_accepted(ar.id)


@app.get("/tasks/{task_id}", response_model=TaskStatusResponse)
def get_task_status(
    task_id: str,
    authorization: Annotated[Optional[str], Header()] = None,
    user_id: Optional[str] = None,
):
    """Estado de tarefa Celery (só o utilizador que a criou)."""
    uid = resolve_user_id_optional_jwt(authorization, user_id)
    owner = task_owner_get(task_id)
    if owner is None or owner != uid:
        raise HTTPException(status_code=404, detail="Tarefa não encontrada.")
    ar = AsyncResult(task_id, app=celery_worker_app)
    snap = _task_status_snapshot_dict(task_id, ar)
    return TaskStatusResponse.model_validate(snap)


@app.get("/tasks/{task_id}/events")
async def stream_task_events(
    request: Request,
    task_id: str,
    authorization: Annotated[Optional[str], Header()] = None,
    user_id: Optional[str] = None,
):
    """SSE (`text/event-stream`): o servidor observa Celery e envia JSON por evento — sem polling no cliente.

    Se o cliente fechar a ligação, deixamos de agendar novos `to_thread`; uma leitura já em curso pode terminar
    (consulta Redis/Celery breve), mas não há loop infinito após disconnect.
    """
    uid = resolve_user_id_optional_jwt(authorization, user_id)
    owner = task_owner_get(task_id)
    if owner is None or owner != uid:
        raise HTTPException(status_code=404, detail="Tarefa não encontrada.")

    max_sec = _task_status_sse_max_seconds()
    loop = asyncio.get_running_loop()
    started = loop.time()

    async def event_gen():
        delay = 0.5
        max_delay = 5.0
        while True:
            if await request.is_disconnected():
                return
            if loop.time() - started > max_sec:
                to = {
                    "task_id": task_id,
                    "state": "TIMEOUT",
                    "error": (
                        "Tempo máximo da ligação SSE ultrapassado; a tarefa pode continuar em segundo plano "
                        "(vê o feed no dashboard ou GET /tasks/{id})."
                    ),
                }
                yield f"data: {json.dumps(to, ensure_ascii=False)}\n\n"
                return

            def _snap() -> Dict[str, Any]:
                ar = AsyncResult(task_id, app=celery_worker_app)
                return _task_status_snapshot_dict(task_id, ar)

            snap = await asyncio.to_thread(_snap)
            yield f"data: {json.dumps(snap, ensure_ascii=False)}\n\n"
            st = snap.get("state")
            if st in ("SUCCESS", "FAILURE"):
                return
            await asyncio.sleep(delay)
            delay = min(delay * 1.25, max_delay)

    return StreamingResponse(
        event_gen(),
        media_type="text/event-stream",
        headers={
            "Cache-Control": "no-cache",
            "Connection": "keep-alive",
            "X-Accel-Buffering": "no",
        },
    )


def _extract_campaign_id(strategy: Any) -> Optional[int]:
    if not isinstance(strategy, dict):
        return None
    ca = strategy.get("cognitive_arbitrage")
    if not isinstance(ca, dict):
        return None
    cid = ca.get("campaign_id")
    return int(cid) if isinstance(cid, int) else None


@app.get("/campaign/by-id/{campaign_id}", response_model=CampaignResponse)
def get_campaign_by_id(
    campaign_id: int,
    authorization: Annotated[Optional[str], Header()] = None,
    user_id: Optional[str] = None,
):
    """Carrega campanha específica do utilizador (PostgreSQL)."""
    from src.Infrastructure.Persistence.database import SessionLocal
    from src.Infrastructure.Persistence.repositories import CampaignRepository

    uid = resolve_user_id_optional_jwt(authorization, user_id)
    db = SessionLocal()
    try:
        cr = CampaignRepository(db)
        row = cr.get_by_id_with_product(campaign_id=campaign_id, user_id=uid)
        if row is None:
            raise HTTPException(status_code=404, detail="Campanha não encontrada.")
        campaign, product = row
        ts = campaign.updated_at or campaign.created_at
        persisted_at = ts.isoformat() if ts is not None else None
        gi = campaign.generated_images
        return CampaignResponse(
            product={
                "name": product.name,
                "cost_usd": product.cost_usd,
                "listing_price_brl": getattr(product, "listing_price_brl", None),
                "prices": product.prices or {},
                "aliexpress_url": product.aliexpress_url,
            },
            copies=campaign.copies or {},
            image_prompts=campaign.image_prompts or {},
            strategy=campaign.strategy_config or {},
            generated_images=gi if isinstance(gi, dict) else None,
            campaign_id=campaign.id,
            persisted_at=persisted_at,
        )
    finally:
        db.close()


@app.post(
    "/campaign/by-id/{campaign_id}/images/generate",
    response_model=GenerateCampaignImagesResponse,
)
def generate_campaign_images(
    campaign_id: int,
    body: GenerateCampaignImagesBody = GenerateCampaignImagesBody(),
    authorization: Annotated[Optional[str], Header()] = None,
    user_id: Optional[str] = None,
):
    """Gera imagens (DALL·E) a partir de `image_prompts`; opcional IMG-2 grava no Storage."""
    uid = resolve_user_id_optional_jwt(authorization, user_id)
    res = run_campaign_images_job(
        user_id=uid,
        campaign_id=campaign_id,
        sins=list(body.sins) if body.sins else None,
        require_openai=True,
    )
    if not res.get("success"):
        code = res.get("code")
        if code == "no_openai":
            raise HTTPException(
                status_code=503,
                detail="OPENAI_API_KEY não configurada na API.",
            )
        if code == "not_found":
            raise HTTPException(status_code=404, detail="Campanha não encontrada.")
        if code == "no_prompts":
            raise HTTPException(
                status_code=400,
                detail="Campanha sem image_prompts utilizáveis.",
            )
        if code == "gen_failed":
            raise HTTPException(
                status_code=502,
                detail=res.get("detail") or {"message": "Nenhuma imagem gerada."},
            )
        raise HTTPException(status_code=500, detail=str(code))
    return GenerateCampaignImagesResponse(
        campaign_id=int(res["campaign_id"]),
        generated=res["generated"],
        errors=res.get("errors") or {},
    )


@app.post(
    "/campaign/by-id/{campaign_id}/images/generate/async",
    response_model=TaskAcceptedResponse,
    status_code=202,
)
def generate_campaign_images_async(
    campaign_id: int,
    body: GenerateCampaignImagesBody = GenerateCampaignImagesBody(),
    authorization: Annotated[Optional[str], Header()] = None,
    idempotency_key: Annotated[
        Optional[str],
        Header(alias="Idempotency-Key", convert_underscores=False),
    ] = None,
    user_id: Optional[str] = None,
):
    """Enfileira geração DALL·E (vários gatilhos podem demorar). Estado: GET /tasks/{task_id} ou SSE GET /tasks/{task_id}/events."""
    uid = resolve_user_id_optional_jwt(authorization, user_id)
    if not is_openai_image_configured():
        raise HTTPException(
            status_code=503,
            detail="OPENAI_API_KEY não configurada na API.",
        )
    idem = normalize_idempotency_key(idempotency_key)
    sins_arg = list(body.sins) if body.sins else None
    fp = campaign_images_fingerprint(uid, campaign_id, sins_arg)
    existing = lookup_bulk_task_id(
        user_id=uid,
        kind="campaign_images",
        idempotency_key=idem,
        body_fingerprint=fp,
    )
    if existing:
        task_owner_set(existing, uid)
        return _task_accepted(existing, reused=True)
    ar = campaign_images_task.delay(uid, campaign_id, sins_arg)
    if not task_owner_set(ar.id, uid):
        raise HTTPException(
            status_code=503,
            detail="Fila indisponível (REDIS_URL ou Redis). Use POST síncrono.",
        )
    store_bulk_task_mapping(
        user_id=uid,
        kind="campaign_images",
        task_id=ar.id,
        idempotency_key=idem,
        body_fingerprint=fp,
    )
    return _task_accepted(ar.id)


@app.patch("/campaign/by-id/{campaign_id}", response_model=CampaignResponse)
def patch_campaign_by_id(
    campaign_id: int,
    body: CampaignPatchBody,
    authorization: Annotated[Optional[str], Header()] = None,
    user_id: Optional[str] = None,
):
    """Actualiza campos de campanha (ex.: capa de imagem para publicação)."""
    from src.Domain.Marketing.frameworks import EmotionalSins
    from src.Infrastructure.Persistence.database import SessionLocal
    from src.Infrastructure.Persistence.repositories import CampaignRepository

    uid = resolve_user_id_optional_jwt(authorization, user_id)
    updates = body.model_dump(exclude_unset=True)
    if not updates:
        raise HTTPException(status_code=400, detail="Nenhum campo para atualizar.")
    if "cover_image_sin" in updates:
        v = updates["cover_image_sin"]
        if v is not None and v not in EmotionalSins.GATILHOS:
            raise HTTPException(status_code=400, detail="cover_image_sin inválido.")

    db = SessionLocal()
    try:
        cr = CampaignRepository(db)
        merged = cr.merge_strategy_config(
            campaign_id=campaign_id,
            user_id=uid,
            patch=updates,
        )
        if merged is None:
            raise HTTPException(status_code=404, detail="Campanha não encontrada.")
        campaign, product = merged
        ts = campaign.updated_at or campaign.created_at
        persisted_at = ts.isoformat() if ts is not None else None
        gi = campaign.generated_images
        return CampaignResponse(
            product={
                "name": product.name,
                "cost_usd": product.cost_usd,
                "listing_price_brl": getattr(product, "listing_price_brl", None),
                "prices": product.prices or {},
                "aliexpress_url": product.aliexpress_url,
            },
            copies=campaign.copies or {},
            image_prompts=campaign.image_prompts or {},
            strategy=campaign.strategy_config or {},
            generated_images=gi if isinstance(gi, dict) else None,
            campaign_id=campaign.id,
            persisted_at=persisted_at,
        )
    finally:
        db.close()


@app.get("/campaign/list", response_model=List[CampaignListItem])
def list_campaigns(
    authorization: Annotated[Optional[str], Header()] = None,
    user_id: Optional[str] = None,
    skip: int = 0,
    limit: int = 50,
):
    """Lista campanhas persistidas (mais recentes primeiro) do utilizador."""
    from src.Infrastructure.Persistence.database import SessionLocal
    from src.Infrastructure.Persistence.repositories import CampaignRepository

    uid = resolve_user_id_optional_jwt(authorization, user_id)
    db = SessionLocal()
    try:
        cr = CampaignRepository(db)
        rows = cr.list_latest_with_product(user_id=uid, skip=skip, limit=limit)
        out: List[CampaignListItem] = []
        for campaign, product in rows:
            ts = campaign.updated_at or campaign.created_at
            persisted_at = ts.isoformat() if ts is not None else None
            out.append(
                CampaignListItem(
                    campaign_id=campaign.id,
                    persisted_at=persisted_at,
                    status=campaign.status,
                    product={
                        "name": product.name,
                        "cost_usd": product.cost_usd,
                        "listing_price_brl": getattr(product, "listing_price_brl", None),
                        "prices": product.prices or {},
                        "aliexpress_url": product.aliexpress_url,
                    },
                    strategy=campaign.strategy_config or {},
                )
            )
        return out
    finally:
        db.close()

@app.post("/campaign/publish", response_model=PublishResponse)
def publish_campaign(
    request: PublishRequest,
    background_tasks: BackgroundTasks,
    authorization: Annotated[Optional[str], Header()] = None,
):
    """Publica campanha nos marketplaces configurados"""
    try:
        if is_supabase_jwt_enforced():
            uid = resolve_user_id_optional_jwt(authorization, request.user_id)
        else:
            uid = request.user_id
        if request.auto_publish:
            background_tasks.add_task(
                _publish_campaign_async_task,
                publish_usecase,
                request.campaign_data,
                uid,
            )
            return PublishResponse(
                results=[],
                total_published=0,
                success_rate=0.0
            )
        else:
            results = publish_usecase.execute(request.campaign_data, user_id=uid)
            
            success_count = sum(1 for r in results if r.success)
            success_rate = success_count / len(results) if results else 0.0

            # Persistir publicações por utilizador/campanha (se info disponível)
            if request.campaign_id is not None and uid:
                try:
                    from src.Infrastructure.Persistence.database import SessionLocal
                    from src.Infrastructure.Persistence.repositories import PublicationRepository

                    db = SessionLocal()
                    try:
                        pr = PublicationRepository(db)
                        snap = normalize_listing_prices_for_db(request.campaign_data.prices)
                        for r in results:
                            pr.create(
                                {
                                    "user_id": uid,
                                    "campaign_id": request.campaign_id,
                                    "marketplace": r.marketplace,
                                    "product_id": r.product_id,
                                    "url": r.url,
                                    "success": r.success,
                                    "error_message": r.error,
                                    "listing_prices": snap,
                                    "published_at": datetime.now(timezone.utc)
                                    if r.success
                                    else None,
                                }
                            )
                    finally:
                        db.close()
                except Exception as e:
                    print(f"Persistência de publicações ignorada: {e}")
            
            if uid and results:
                ok_n = sum(1 for r in results if r.success)
                log_nexus_activity(
                    uid,
                    f"Publicação em marketplaces: {ok_n}/{len(results)} com sucesso",
                    "success" if ok_n == len(results) else "warning",
                    {
                        "campaign_id": request.campaign_id,
                        "source": "campaign/publish",
                        "marketplaces": [r.marketplace for r in results],
                    },
                )
            return PublishResponse(
                results=results,
                total_published=len(results),
                success_rate=success_rate
            )
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@app.post("/campaign/publish/bulk", response_model=BulkPublishCampaignResponse)
def publish_campaign_bulk(
    request: BulkPublishCampaignRequest,
    authorization: Annotated[Optional[str], Header()] = None,
):
    """Publica várias campanhas persistidas (dono), na ordem dos IDs (deduplicados)."""
    uid = resolve_user_id_optional_jwt(authorization, request.user_id)
    ids = list(dict.fromkeys(request.campaign_ids))
    try:
        raw = run_publish_bulk_for_user(
            user_id=uid,
            campaign_ids=ids,
            target_markets=request.target_markets,
            publish_usecase=publish_usecase,
        )
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))
    return BulkPublishCampaignResponse(
        results=[BulkPublishItemResponse(**r) for r in raw["results"]],
        total=raw["total"],
        ok=raw["ok"],
    )


@app.post("/campaign/publish/bulk/async", response_model=TaskAcceptedResponse, status_code=202)
def publish_campaign_bulk_async(
    request: BulkPublishCampaignRequest,
    authorization: Annotated[Optional[str], Header()] = None,
    idempotency_key: Annotated[
        Optional[str],
        Header(alias="Idempotency-Key", convert_underscores=False),
    ] = None,
):
    """Enfileira publicação em lote no Celery. Estado: GET /tasks/{task_id} ou SSE GET /tasks/{task_id}/events."""
    uid = resolve_user_id_optional_jwt(authorization, request.user_id)
    cids = list(dict.fromkeys(request.campaign_ids))
    idem = normalize_idempotency_key(idempotency_key)
    fp = publish_bulk_fingerprint(uid, cids, list(request.target_markets))
    existing = lookup_bulk_task_id(
        user_id=uid,
        kind="publish_bulk",
        idempotency_key=idem,
        body_fingerprint=fp,
    )
    if existing:
        task_owner_set(existing, uid)
        return _task_accepted(existing, reused=True)
    ar = publish_bulk_task.delay(
        user_id=uid,
        campaign_ids=cids,
        target_markets=list(request.target_markets),
    )
    if not task_owner_set(ar.id, uid):
        raise HTTPException(
            status_code=503,
            detail="Fila indisponível (REDIS_URL ou Redis). Use POST /campaign/publish/bulk síncrono.",
        )
    store_bulk_task_mapping(
        user_id=uid,
        kind="publish_bulk",
        task_id=ar.id,
        idempotency_key=idem,
        body_fingerprint=fp,
    )
    return _task_accepted(ar.id)


@app.get("/product/list")
def list_products(
    authorization: Annotated[Optional[str], Header()] = None,
    user_id: Optional[str] = None,
    skip: int = 0,
    limit: int = 100,
    mined_only: bool = False,
    manual_only: bool = False,
    shortlist_only: bool = False,
):
    """Lista produtos: os teus manuais + vitrine pública minerada (`user_id` NULL com `source`).

    Filtros mutuamente exclusivos (no máximo um): ``mined_only`` (só vitrine pública minerada),
    ``manual_only`` (só os teus sem `source`), ``shortlist_only`` (Meus produtos / favoritos).
    """
    from src.Infrastructure.Persistence.database import SessionLocal
    from src.Infrastructure.Persistence.repositories import ProductRepository

    if sum(1 for x in (mined_only, manual_only, shortlist_only) if x) > 1:
        raise HTTPException(
            status_code=400,
            detail="Usa no máximo um filtro: mined_only, manual_only ou shortlist_only.",
        )
    uid = resolve_user_id_optional_jwt(authorization, user_id)
    db = SessionLocal()
    try:
        pr = ProductRepository(db)
        rows = pr.list_all(
            user_id=uid,
            skip=skip,
            limit=limit,
            mined_only=mined_only,
            manual_only=manual_only,
            shortlist_only=shortlist_only,
        )
        mined_map: Dict[int, Any] = {}
        if uid:
            mids = [p.id for p in rows if p.user_id is None and p.source]
            if mids:
                mined_map = pr.get_mined_shortlist_timestamps_for_user(uid, mids)
        return [
            {
                "product_id": p.id,
                "created_at": (p.created_at.isoformat() if p.created_at else None),
                "name": p.name,
                "cost_usd": p.cost_usd,
                "listing_price_brl": getattr(p, "listing_price_brl", None),
                "prices": p.prices or {},
                "aliexpress_url": p.aliexpress_url,
                "status": p.status,
                "source": p.source,
                "external_url": p.external_url,
                "mined_at": (p.mined_at.isoformat() if p.mined_at else None),
                "cognitive_selection": p.cognitive_selection,
                "seller_shortlist_at": _seller_shortlist_at_iso_for_list(p, uid, mined_map),
                "is_trending": p.is_trending,
            }
            for p in rows
        ]
    finally:
        db.close()


@app.get("/product/{product_id}")
def get_product(
    product_id: int,
    authorization: Annotated[Optional[str], Header()] = None,
    user_id: Optional[str] = None,
):
    """Detalhe de um produto do tenant (pré-preencher nova campanha com `existing_product_id`)."""
    from src.Infrastructure.Persistence.database import SessionLocal
    from src.Infrastructure.Persistence.repositories import ProductRepository

    uid = resolve_user_id_optional_jwt(authorization, user_id)
    db = SessionLocal()
    try:
        pr = ProductRepository(db)
        p = pr.get_by_id(product_id)
        if p is None:
            raise HTTPException(status_code=404, detail="Produto não encontrado.")
        if p.user_id and uid and p.user_id != uid:
            raise HTTPException(status_code=403, detail="Produto não pertence ao utilizador.")
        shortlist_iso: Optional[str] = None
        if uid and p.user_id == uid:
            shortlist_iso = (
                p.seller_shortlist_at.isoformat() if p.seller_shortlist_at else None
            )
        elif uid and p.user_id is None and p.source:
            mp = pr.get_mined_shortlist_timestamps_for_user(uid, [p.id])
            t = mp.get(p.id)
            shortlist_iso = t.isoformat() if t else None
        return {
            "product_id": p.id,
            "created_at": (p.created_at.isoformat() if p.created_at else None),
            "name": p.name,
            "cost_usd": p.cost_usd,
            "listing_price_brl": getattr(p, "listing_price_brl", None),
            "prices": p.prices or {},
            "aliexpress_url": p.aliexpress_url,
            "status": p.status,
            "source": p.source,
            "external_url": p.external_url,
            "mined_at": (p.mined_at.isoformat() if p.mined_at else None),
            "cognitive_selection": p.cognitive_selection,
            "seller_shortlist_at": shortlist_iso,
            "is_trending": p.is_trending,
        }
    finally:
        db.close()


@app.patch("/product/{product_id}/shortlist")
def patch_product_shortlist(
    product_id: int,
    body: ProductShortlistBody,
    authorization: Annotated[Optional[str], Header()] = None,
    user_id: Optional[str] = None,
):
    """Marca ou desmarca produto nos atalhos do vendedor (Meus produtos)."""
    from datetime import datetime, timezone

    from src.Infrastructure.Persistence.database import SessionLocal
    from src.Infrastructure.Persistence.repositories import ProductRepository

    uid = resolve_user_id_optional_jwt(authorization, user_id)
    if not uid:
        raise HTTPException(
            status_code=401,
            detail="Autenticação necessária para favoritos (atalhos).",
        )
    db = SessionLocal()
    try:
        pr = ProductRepository(db)
        p = pr.get_by_id(product_id)
        if p is None:
            raise HTTPException(status_code=404, detail="Produto não encontrado.")
        if p.user_id and p.user_id != uid:
            raise HTTPException(status_code=403, detail="Produto não pertence ao utilizador.")

        if p.user_id == uid:
            ts = datetime.now(timezone.utc) if body.in_shortlist else None
            pr.update(product_id, {"seller_shortlist_at": ts})
            p2 = pr.get_by_id(product_id)
            if p2 is None:
                raise HTTPException(status_code=404, detail="Produto não encontrado.")
            active = p2.seller_shortlist_at is not None
            return {
                "product_id": p2.id,
                "seller_shortlist_at": (
                    p2.seller_shortlist_at.isoformat() if p2.seller_shortlist_at else None
                ),
                "in_shortlist": active,
            }

        if p.user_id is None and p.source:
            ts2 = pr.set_mined_product_shortlist(
                uid, product_id, in_shortlist=body.in_shortlist
            )
            return {
                "product_id": product_id,
                "seller_shortlist_at": ts2.isoformat() if ts2 else None,
                "in_shortlist": ts2 is not None,
            }

        raise HTTPException(
            status_code=400,
            detail="Este produto não está elegível para favoritos na vitrine.",
        )
    finally:
        db.close()


@app.post("/product/{product_id}/cognitive-score")
def product_cognitive_score(
    product_id: int,
    force: bool = False,
    authorization: Annotated[Optional[str], Header()] = None,
    user_id: Optional[str] = None,
):
    """AM-4: corre o selector cognitivo e grava `products.cognitive_selection` (heurística ou LLM)."""
    uid = resolve_user_id_optional_jwt(authorization, user_id)
    orch = get_orchestrator()
    try:
        return score_product_cognitive(
            product_id=product_id,
            user_id=uid,
            selector=orch.selector,
            force=force,
        )
    except ValueError as e:
        msg = str(e)
        if "não encontrado" in msg:
            raise HTTPException(status_code=404, detail=msg) from e
        if "não pertence" in msg:
            raise HTTPException(status_code=403, detail=msg) from e
        raise HTTPException(status_code=400, detail=msg) from e


@app.get("/publication/list")
def list_publications(
    authorization: Annotated[Optional[str], Header()] = None,
    user_id: Optional[str] = None,
    skip: int = 0,
    limit: int = 100,
):
    """Lista publicações do utilizador (mais recentes primeiro)."""
    from src.Infrastructure.Persistence.database import SessionLocal
    from src.Infrastructure.Persistence.repositories import PublicationRepository

    uid = resolve_user_id_optional_jwt(authorization, user_id)
    db = SessionLocal()
    try:
        pr = PublicationRepository(db)
        rows = pr.list_all(user_id=uid, skip=skip, limit=limit)
        return [
            {
                "publication_id": p.id,
                "created_at": (p.created_at.isoformat() if p.created_at else None),
                "campaign_id": p.campaign_id,
                "marketplace": p.marketplace,
                "product_id": p.product_id,
                "url": p.url,
                "success": p.success,
                "error_message": p.error_message,
                "listing_prices": p.listing_prices
                if isinstance(p.listing_prices, dict)
                else None,
            }
            for p in rows
        ]
    finally:
        db.close()


def _redis_health_status() -> str:
    """URL configurada + ping rápido (broker Celery / cache)."""
    url = (os.getenv("REDIS_URL") or "").strip()
    if not url:
        return "missing"
    try:
        import redis as redis_lib

        r = redis_lib.from_url(url, socket_connect_timeout=2, decode_responses=False)
        r.ping()
        return "reachable"
    except Exception:
        return "unreachable"


@app.get("/health")
def health_check():
    """Health check do sistema"""
    broker = _redis_health_status()
    return {
        "status": "healthy",
        "services": {
            "api": "operational",
            "gemini": "configured" if os.getenv("GEMINI_API_KEY") else "missing",
            "redis": "configured" if os.getenv("REDIS_URL") else "missing",
            "redis_ping": broker,
            "celery_broker": broker,
            "database": "configured" if os.getenv("DATABASE_URL") else "missing",
            "activity_logs": (
                "configured"
                if (os.getenv("SUPABASE_SERVICE_ROLE_KEY") and (os.getenv("SUPABASE_URL") or os.getenv("NEXT_PUBLIC_SUPABASE_URL")))
                else "optional_missing"
            ),
            "supabase_jwt": "configured" if is_supabase_jwt_enforced() else "optional_missing",
        }
    }

@app.get("/marketplaces/status")
def marketplaces_status():
    """Verifica status dos marketplaces configurados"""
    return {
        "mercadolivre": {
            "configured": meli_adapter is not None,
            "status": "ready" if meli_adapter else "not_configured"
        },
        "amazon": {
            "configured": amazon_adapter is not None,
            "status": "ready" if amazon_adapter else "not_configured"
        },
        "shopee": {
            "configured": shopee_adapter is not None,
            "status": "ready" if shopee_adapter else "not_configured"
        }
    }

@app.get("/ai/status")
def ai_status():
    """Verifica status das APIs de IA"""
    status = orchestrator.ad_generator.get_ai_status()
    status["cognitive_selector"] = {
        "llm_ready": orchestrator.selector.is_llm_ready,
        "model": orchestrator.selector.model_name,
    }
    return status

@app.get("/exchange/rates")
def get_exchange_rates():
    """Retorna taxas de câmbio atuais"""
    try:
        rates = orchestrator.exchange_service.get_all_rates()
        return {
            "status": "success",
            "rates": rates,
            "timestamp": orchestrator.exchange_service.get_last_update()
        }
    except Exception as e:
        return {
            "status": "error",
            "message": str(e),
            "rates": {}
        }

@app.post("/exchange/seed")
def seed_exchange_rates():
    """Popula taxas de câmbio para teste. Desativado por defeito (defina ALLOW_EXCHANGE_SEED=1)."""
    flag = (os.getenv("ALLOW_EXCHANGE_SEED") or "").strip().lower()
    if flag not in ("1", "true", "yes"):
        raise HTTPException(
            status_code=403,
            detail="POST /exchange/seed desativado. Para desenvolvimento, defina ALLOW_EXCHANGE_SEED=1 na API.",
        )
    try:
        # Taxas de exemplo (valores aproximados)
        sample_rates = {
            ("USD", "BRL"): 5.45,
            ("USD", "EUR"): 0.92,
            ("USD", "ARS"): 890.50,
            ("USD", "MXN"): 17.15,
            ("USD", "COP"): 3920.0
        }
        
        seeded = []
        for base, target in sample_rates:
            orchestrator.exchange_service.set_rate(base, target, sample_rates[(base, target)])
            seeded.append(f"{base}/{target}")
        
        return {
            "status": "success",
            "seeded_rates": seeded,
            "message": "Taxas de câmbio populadas com sucesso"
        }
    except Exception as e:
        return {
            "status": "error",
            "message": str(e)
        }

@app.get("/framework/steps")
def get_framework_steps():
    """Retorna os passos do framework de marketing"""
    from src.Domain.Marketing.frameworks import ImpulseFramework, EmotionalSins
    
    return {
        "impulse_steps": ImpulseFramework.STEPS,
        "emotional_sins": EmotionalSins.GATILHOS
    }

if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="0.0.0.0", port=8000)
