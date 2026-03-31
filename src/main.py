from fastapi import FastAPI, HTTPException, BackgroundTasks, Header
from pydantic import BaseModel, Field, model_validator
from typing import Annotated, Dict, Any, List, Optional
import os
from dotenv import load_dotenv

# Load environment variables
load_dotenv()

from src.Application.Services.nexus_orchestrator import NexusOrchestrator
from src.Infrastructure.External.supabase_activity_log import log_nexus_activity
from src.Infrastructure.Auth.supabase_jwt import get_supabase_jwt_secret, is_supabase_jwt_enforced
from src.Infrastructure.Auth.user_id import resolve_user_id_optional_jwt
from src.Application.Services.bulk_campaign_service import (
    BULK_MAX_ITEMS,
    run_bulk_for_products,
)
from src.Application.UseCases.publish_campaign_usecase import PublishCampaignUseCase, CampaignData, PublishResult
from src.Infrastructure.Marketplaces.meli_adapter import MercadoLivreAdapter
from src.Infrastructure.Marketplaces.amazon_adapter import AmazonAdapter
from src.Infrastructure.Marketplaces.shopee_adapter import ShopeeAdapter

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
    campaign_id: Optional[int] = Field(
        default=None,
        description="ID interno (PostgreSQL) quando persistido",
    )
    persisted_at: Optional[str] = Field(
        default=None,
        description="ISO timestamp quando devolvido por endpoints que expõem persistência",
    )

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


# Inicialização dos serviços
orchestrator = NexusOrchestrator(
    gemini_api_key=os.getenv("GEMINI_API_KEY", "sua_key_aqui"),
    groq_api_key=os.getenv("GROQ_API_KEY")
)

# Inicialização dos adaptadores (se as chaves estiverem configuradas)
meli_adapter = None
amazon_adapter = None
shopee_adapter = None

if os.getenv("MELI_ACCESS_TOKEN"):
    meli_adapter = MercadoLivreAdapter(
        client_id=os.getenv("MELI_CLIENT_ID", ""),
        client_secret=os.getenv("MELI_CLIENT_SECRET", ""),
        access_token=os.getenv("MELI_ACCESS_TOKEN", "")
    )

if all([
    os.getenv("AMAZON_REFRESH_TOKEN"),
    os.getenv("AMAZON_LWA_APP_ID"),
    os.getenv("AMAZON_LWA_CLIENT_SECRET")
]):
    amazon_adapter = AmazonAdapter(
        refresh_token=os.getenv("AMAZON_REFRESH_TOKEN"),
        lwa_app_id=os.getenv("AMAZON_LWA_APP_ID"),
        lwa_client_secret=os.getenv("AMAZON_LWA_CLIENT_SECRET"),
        aws_access_key=os.getenv("AMAZON_AWS_ACCESS_KEY"),
        aws_secret_key=os.getenv("AMAZON_AWS_SECRET_KEY"),
        role_arn=os.getenv("AMAZON_ROLE_ARN"),
        marketplace_ids=["ATVPDKIKX0DER"]  # USA
    )

if os.getenv("SHOPEE_PARTNER_ID"):
    shopee_adapter = ShopeeAdapter(
        partner_id=os.getenv("SHOPEE_PARTNER_ID"),
        partner_key=os.getenv("SHOPEE_PARTNER_KEY")
    )

publish_usecase = PublishCampaignUseCase(
    meli_adapter=meli_adapter,
    amazon_adapter=amazon_adapter,
    shopee_adapter=shopee_adapter
)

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
    from sqlalchemy import func as sa_func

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


@app.get("/tenant/metrics/daily", response_model=TenantDailyMetricsResponse)
def tenant_metrics_daily(
    authorization: Annotated[Optional[str], Header()] = None,
    user_id: Optional[str] = None,
    days: int = 14,
):
    """Série diária (PostgreSQL): campanhas e publicações criadas por `created_at`, últimos N dias."""
    from datetime import datetime, timedelta, timezone

    from sqlalchemy import Date, cast, func as sa_func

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
        return CampaignResponse(
            product={
                "name": product.name,
                "cost_usd": product.cost_usd,
                "prices": product.prices or {},
                "aliexpress_url": product.aliexpress_url,
            },
            copies=campaign.copies or {},
            image_prompts=campaign.image_prompts or {},
            strategy=campaign.strategy_config or {},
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
            # Publicação assíncrona
            background_tasks.add_task(
                publish_usecase.execute, 
                request.campaign_data
            )
            return PublishResponse(
                results=[],
                total_published=0,
                success_rate=0.0
            )
        else:
            # Publicação síncrona
            results = publish_usecase.execute(request.campaign_data)
            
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
    from src.Application.Services.bulk_campaign_service import (
        campaign_orm_to_publish_data,
        _persist_publications,
    )
    from src.Infrastructure.Persistence.database import SessionLocal
    from src.Infrastructure.Persistence.repositories import CampaignRepository

    uid = resolve_user_id_optional_jwt(authorization, request.user_id)
    ids = list(dict.fromkeys(request.campaign_ids))
    if len(ids) > BULK_MAX_ITEMS:
        raise HTTPException(
            status_code=400,
            detail=f"No máximo {BULK_MAX_ITEMS} campanhas por pedido.",
        )

    out: List[BulkPublishItemResponse] = []
    db = SessionLocal()
    try:
        cr = CampaignRepository(db)
        for cid in ids:
            row = cr.get_by_id_with_product(campaign_id=cid, user_id=uid)
            if row is None:
                out.append(
                    BulkPublishItemResponse(
                        campaign_id=cid,
                        success=False,
                        error="Campanha não encontrada.",
                    )
                )
                continue
            campaign, product = row
            try:
                pdata = campaign_orm_to_publish_data(
                    campaign, product, request.target_markets
                )
                pub_results = publish_usecase.execute(pdata)
            except Exception as e:
                out.append(
                    BulkPublishItemResponse(
                        campaign_id=cid,
                        success=False,
                        error=str(e),
                    )
                )
                continue
            attempted = len(pub_results)
            ok_n = sum(1 for r in pub_results if r.success)
            if attempted == 0:
                out.append(
                    BulkPublishItemResponse(
                        campaign_id=cid,
                        success=False,
                        error="Nenhum marketplace configurado para os mercados pedidos.",
                    )
                )
                continue
            try:
                _persist_publications(uid, cid, pub_results)
            except Exception:
                pass
            errs = [
                f"{r.marketplace}: {r.error or 'erro'}"
                for r in pub_results
                if not r.success
            ]
            err_msg = "; ".join(errs)[:500] if errs else None
            out.append(
                BulkPublishItemResponse(
                    campaign_id=cid,
                    success=(ok_n == attempted),
                    error=err_msg,
                    marketplaces_attempted=attempted,
                    marketplaces_ok=ok_n,
                )
            )
    finally:
        db.close()

    ok_count = sum(1 for r in out if r.success)
    failed = [r for r in out if not r.success]
    log_nexus_activity(
        uid,
        f"Publicação em lote: {ok_count}/{len(out)} campanhas OK",
        "success" if ok_count == len(out) and out else "warning",
        {
            "source": "campaign/publish/bulk",
            "total": len(out),
            "ok_count": ok_count,
            "failed": [
                {"campaign_id": r.campaign_id, "error": (r.error or "")[:300]}
                for r in failed[:25]
            ],
        },
    )

    return BulkPublishCampaignResponse(results=out, total=len(out), ok=ok_count)


@app.get("/product/list")
def list_products(
    authorization: Annotated[Optional[str], Header()] = None,
    user_id: Optional[str] = None,
    skip: int = 0,
    limit: int = 100,
):
    """Lista produtos do utilizador (mais recentes primeiro)."""
    from src.Infrastructure.Persistence.database import SessionLocal
    from src.Infrastructure.Persistence.repositories import ProductRepository

    uid = resolve_user_id_optional_jwt(authorization, user_id)
    db = SessionLocal()
    try:
        pr = ProductRepository(db)
        rows = pr.list_all(user_id=uid, skip=skip, limit=limit)
        return [
            {
                "product_id": p.id,
                "created_at": (p.created_at.isoformat() if p.created_at else None),
                "name": p.name,
                "cost_usd": p.cost_usd,
                "prices": p.prices or {},
                "aliexpress_url": p.aliexpress_url,
                "status": p.status,
            }
            for p in rows
        ]
    finally:
        db.close()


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
            }
            for p in rows
        ]
    finally:
        db.close()

@app.get("/health")
def health_check():
    """Health check do sistema"""
    return {
        "status": "healthy",
        "services": {
            "api": "operational",
            "gemini": "configured" if os.getenv("GEMINI_API_KEY") else "missing",
            "redis": "configured" if os.getenv("REDIS_URL") else "missing",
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
