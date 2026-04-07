"""Configuração operacional: `system_runtime_settings` na DB, com fallback para env."""

from __future__ import annotations

import json
import os
import threading
import time
from typing import Any, Dict, List, Optional, Tuple

from sqlalchemy import text

from src.Infrastructure.Persistence.database import SessionLocal

_CACHE_TTL = 5.0
_lock = threading.Lock()
_cache_at = 0.0
_cache: Dict[str, str] = {}


def invalidate_runtime_settings_cache() -> None:
    global _cache_at
    with _lock:
        _cache_at = 0.0


def prime_runtime_settings_cache() -> None:
    """Força um único carregamento do mapa (útil antes de serializar dezenas de chaves no mesmo pedido)."""
    _snapshot()


def _parse_bool(raw: str, default: bool = False) -> bool:
    s = (raw or "").strip().lower()
    if s in ("1", "true", "yes", "on"):
        return True
    if s in ("0", "false", "no", "off"):
        return False
    return default


def _load_db_map() -> Dict[str, str]:
    db = SessionLocal()
    try:
        rows = db.execute(text("SELECT key, value FROM system_runtime_settings")).fetchall()
        return {str(r[0]): str(r[1]) for r in rows if r[0] is not None}
    except Exception:
        return {}
    finally:
        db.close()


def _snapshot() -> Dict[str, str]:
    global _cache_at, _cache
    now = time.monotonic()
    with _lock:
        if _cache and (now - _cache_at) < _CACHE_TTL:
            return dict(_cache)
    m = _load_db_map()
    with _lock:
        _cache = m
        _cache_at = time.monotonic()
    return dict(m)


def get_runtime_raw(key: str) -> Optional[str]:
    m = _snapshot()
    if key in m:
        return str(m[key]) if m[key] is not None else ""
    env = os.getenv(key)
    if env is not None and str(env).strip() != "":
        return str(env).strip()
    return None


def get_runtime_str(key: str, default: str = "") -> str:
    v = get_runtime_raw(key)
    return v if v is not None else default


def get_runtime_bool(key: str, *, default: bool = False) -> bool:
    v = get_runtime_raw(key)
    if v is None:
        return default
    return _parse_bool(v, default)


def _coerce_numeric_from_raw(raw: Optional[str]) -> Optional[float]:
    """Aceita número em texto ou JSON acidental `{\"parsedValue\": n}` na coluna `value`."""
    if raw is None:
        return None
    s = str(raw).strip()
    if not s:
        return None
    try:
        return float(s)
    except ValueError:
        pass
    if s.startswith("{"):
        try:
            o = json.loads(s)
            if isinstance(o, dict):
                pv = o.get("parsedValue")
                if pv is not None:
                    return float(pv)
        except (json.JSONDecodeError, TypeError, ValueError):
            pass
    return None


def get_runtime_int(key: str, default: int) -> int:
    v = get_runtime_raw(key)
    if v is None:
        return default
    n = _coerce_numeric_from_raw(v)
    if n is not None:
        try:
            return int(n)
        except (ValueError, OverflowError):
            return default
    return default


def get_runtime_float(key: str, default: float) -> float:
    v = get_runtime_raw(key)
    if v is None:
        return default
    n = _coerce_numeric_from_raw(v)
    if n is not None:
        try:
            return float(n)
        except (ValueError, OverflowError):
            return default
    return default


# (key, kind, default, label_pt, description_pt, category_pt)
_RUNTIME_DEFS_RAW: Tuple[Tuple[str, str, Any, str, str, str], ...] = (
    (
        "NEXUS_CELERY_BEAT_SCHEDULE_DISABLED",
        "bool",
        False,
        "Desativar toda a agenda Celery Beat",
        "Quando ativo, não corre mining, pulso horário nem refresh de cotações agendados.",
        "Celery",
    ),
    (
        "NEXUS_MINING_ALIEXPRESS_DISABLED",
        "bool",
        False,
        "Desativar job diário AliExpress (stub AM-2)",
        "A tarefa continua agendada mas sai logo sem trabalhar.",
        "Mineração",
    ),
    (
        "NEXUS_MINING_SHOPEE_DISABLED",
        "bool",
        False,
        "Desativar job diário radar marketplace (AM-3)",
        "Idem: skip imediato na tarefa.",
        "Mineração",
    ),
    (
        "NEXUS_MINING_STUB_PERSIST",
        "bool",
        False,
        "Persistir produtos stub de mineração (demo)",
        "Requer UUID em «Utilizador stub».",
        "Mineração",
    ),
    (
        "NEXUS_MINING_STUB_USER_ID",
        "str",
        "",
        "UUID do utilizador para stubs de mineração",
        "auth.users.id (Supabase) usado quando a persistência stub está ligada.",
        "Mineração",
    ),
    (
        "NEXUS_MINING_ASSIGN_USER_ID",
        "str",
        "",
        "UUID alvo (modo legado)",
        "Só usado quando «Mineração só num tenant» está ligado; por defeito a vitrine é pública.",
        "Mineração",
    ),
    (
        "NEXUS_MINING_PRIVATE_ASSIGN_ONLY",
        "bool",
        False,
        "Mineração só num tenant (legado)",
        "Se ligado, grava minerados em ASSIGN (ou UUID do pedido execute-sync); senão, vitrine pública.",
        "Mineração",
    ),
    (
        "NEXUS_MARKETPLACE_SPY_MODE",
        "str",
        "playwright",
        "Modo spy: playwright ou stub",
        "playwright = ML, Shopee, Amazon BR e Magalu via Chromium; stub = dados fixos (CI).",
        "Mineração",
    ),
    (
        "NEXUS_MINING_STUB_DEDUP_HOURS",
        "int",
        20,
        "Horas de deduplicação stub",
        "Evita duplicar linha demo a cada tick.",
        "Mineração",
    ),
    (
        "NEXUS_AM2_STUB_LISTING_URL",
        "str",
        "",
        "URL real AM-2 (stub)",
        "Só usado se «Persistir stub AM-2» estiver ligado: link gravado na vitrine (ex. item AliExpress). Vazio = homepage.",
        "Mineração",
    ),
    (
        "NEXUS_AM2_STUB_PERSIST",
        "bool",
        False,
        "Persistir stub AM-2 (1 produto demo)",
        "Quando ligado, cada tick AM-2 insere/atualiza dedup um produto com source aliexpress_stub (URL em NEXUS_AM2_STUB_LISTING_URL ou homepage). Por defeito desligado.",
        "Mineração",
    ),
    (
        "NEXUS_MARKETPLACE_SPY_CHANNELS",
        "str",
        "all",
        "Canais marketplace_spy",
        "all ou lista separada por vírgulas (ex.: meli_br,shopee_br).",
        "Mineração",
    ),
    (
        "NEXUS_MARKETPLACE_SPY_MAX_STUB_PERSISTS_PER_TICK",
        "int",
        200,
        "Máx. persistências por tick (spy)",
        "Linhas gravadas por execução do radar (round-robin). Defeito 200; teto 500 no código.",
        "Mineração",
    ),
    (
        "NEXUS_MINING_ACTIVITY_LOG_USER_ID",
        "str",
        "",
        "UUID do resumo AM-3 no feed",
        "auth.users.id que recebe uma linha em activity_logs após cada tick do radar (vazio = não regista).",
        "Mineração",
    ),
    (
        "NEXUS_SPY_STUB_COST_USD",
        "float",
        9.99,
        "Custo USD stub (spy)",
        "Valor usado quando o anúncio não traz preço (ex. Amazon regex).",
        "Mineração",
    ),
    (
        "NEXUS_MINING_BRL_USD_RATE",
        "float",
        0.185,
        "Taxa BRL → USD (mineração)",
        "Multiplica preço em reais para preencher cost_usd (aproximação).",
        "Mineração",
    ),
    (
        "NEXUS_SPY_ITEMS_PER_CHANNEL",
        "int",
        25,
        "Itens a pedir por canal (HTTP)",
        "Máximo 30 por canal por tick (Playwright). Defeito 25 para aproximar dezenas de linhas por execução.",
        "Mineração",
    ),
    (
        "NEXUS_SPY_HTTP_TIMEOUT_SEC",
        "int",
        22,
        "Timeout HTTP spy (s)",
        "Por pedido a cada marketplace.",
        "Mineração",
    ),
    (
        "NEXUS_SPY_MELI_CATEGORY_ID",
        "str",
        "",
        "Categoria Mercado Livre (MLB…)",
        "Vazio = usa a query textual em «Query Meli».",
        "Mineração",
    ),
    (
        "NEXUS_SPY_MELI_QUERY",
        "str",
        "celulares-telefones",
        "Slug categoria Meli (fallback de URL)",
        "Só usado se as URLs nacionais «mais vendidos» não devolverem links.",
        "Mineração",
    ),
    (
        "NEXUS_SPY_MELI_LISTA_URL",
        "str",
        "",
        "URL lista Mercado Livre (override)",
        "Vazio = tenta produtos-mais-vendidos, /mais-vendidos, depois slug/mais-vendidos e slug.",
        "Mineração",
    ),
    (
        "NEXUS_SPY_SHOPEE_QUERY",
        "str",
        "",
        "Keyword Shopee BR",
        "Ordenação fixa: mais vendidos (sortBy=sales). Vazio = keyword «celular» só no código.",
        "Mineração",
    ),
    (
        "NEXUS_SPY_AMAZON_URL",
        "str",
        "",
        "URL absoluta Amazon BR (radar)",
        "Se preenchida, ignora query e bestsellers.",
        "Mineração",
    ),
    (
        "NEXUS_SPY_AMAZON_QUERY",
        "str",
        "",
        "Keyword Amazon.com.br",
        "Vazio = página Mais vendidos (gp/bestsellers). Senão busca com ordenação popularidade.",
        "Mineração",
    ),
    (
        "NEXUS_SPY_MAGALU_URL",
        "str",
        "",
        "URL absoluta Magalu (radar)",
        "Se preenchida, ignora query e /mais-vendidos/.",
        "Mineração",
    ),
    (
        "NEXUS_SPY_MAGALU_QUERY",
        "str",
        "",
        "Keyword Magazine Luiza",
        "Vazio = /mais-vendidos/. Senão /busca/{keyword}.",
        "Mineração",
    ),
    (
        "NEXUS_SPY_MAGALU_FALLBACK_QUERY",
        "str",
        "",
        "Keyword Magalu (2.ª página)",
        "Só quando MAGALU_QUERY vazio: após /mais-vendidos/ tenta /busca/{este valor}; defeito celular no código.",
        "Mineração",
    ),
    (
        "NEXUS_MARGIN_GUARD_DISABLED",
        "bool",
        False,
        "Desativar MarginGuard no pulso horário",
        "SH-1 não corre lógica de snapshot quando ativo.",
        "MarginGuard",
    ),
    (
        "NEXUS_MARGIN_GUARD_PUBLISHED_HEAL",
        "bool",
        False,
        "Heal em campanhas publicadas",
        "Scan published + cotação cache (opt-in).",
        "MarginGuard",
    ),
    (
        "NEXUS_MARGIN_GUARD_AUTO_REPRICE",
        "bool",
        False,
        "Republicação automática após heal",
        "Perigoso em produção sem revisão.",
        "MarginGuard",
    ),
    (
        "NEXUS_MARGIN_GUARD_HEAL_MAX_CAMPAIGNS",
        "int",
        20,
        "Máx. campanhas por heal",
        "Limite por tick.",
        "MarginGuard",
    ),
    (
        "NEXUS_MARGIN_GUARD_HEAL_MAX_ACTIONS",
        "int",
        10,
        "Máx. acções de heal",
        "Republish / updates por tick.",
        "MarginGuard",
    ),
    (
        "NEXUS_MARGIN_HEAL_BUFFER_PCT",
        "float",
        2.0,
        "Buffer % no recálculo de preço",
        "Acima do limiar ao reprecificar lista.",
        "MarginGuard",
    ),
    (
        "NEXUS_MARGIN_ALERT_PCT",
        "float",
        15.0,
        "Limiar de alerta de margem %",
        "SH-3: margem implícita abaixo disto conta como candidata.",
        "MarginGuard",
    ),
    (
        "NEXUS_THIN_MARGIN_ACTIVITY_LOG",
        "bool",
        False,
        "Registar margem fina no feed",
        "AL-4: aviso no activity_logs quando margem implícita < limiar.",
        "MarginGuard",
    ),
    (
        "NEXUS_SH_MARGIN_LOCK_TTL_SEC",
        "int",
        3300,
        "TTL lock Redis pulso SH (s)",
        "Deve ser inferior ao intervalo entre ticks horários.",
        "MarginGuard",
    ),
    (
        "NEXUS_SH_USER_MARGIN_SNAPSHOT_TTL_SEC",
        "int",
        7200,
        "TTL snapshot Redis por utilizador (s)",
        "GET /tenant/margin-guard/last.",
        "MarginGuard",
    ),
    (
        "NEXUS_SH_USER_MARGIN_SNAPSHOT_DISABLED",
        "bool",
        False,
        "Desativar gravação de snapshots por user",
        "Não grava Redis por utilizador no tick.",
        "MarginGuard",
    ),
    (
        "NEXUS_SH_USER_MARGIN_SNAPSHOT_ACTIVITY_LOG",
        "bool",
        False,
        "Feed quando snapshot user é gravado",
        "AL-4 opt-in.",
        "MarginGuard",
    ),
    (
        "NEXUS_SH_QUOTE_REFRESH_ENABLED",
        "bool",
        False,
        "Agendar refresh de cotações (Beat)",
        "SH-2: tick a cada ~2h quando ligado.",
        "Cotações",
    ),
    (
        "NEXUS_SH_QUOTE_REFRESH_DISABLED",
        "bool",
        False,
        "Forçar off do job de refresh",
        "Ganha sobre «enabled» quando ambos definidos.",
        "Cotações",
    ),
    (
        "NEXUS_SH_QUOTE_REFRESH_MAX_URLS",
        "int",
        12,
        "Máx. URLs por tick de refresh",
        "Limite de trabalho por execução.",
        "Cotações",
    ),
    (
        "NEXUS_SH_QUOTE_HTTP_ENABLED",
        "bool",
        False,
        "HTTP para preencher cache (AliExpress)",
        "Frágil; só staging com cuidado.",
        "Cotações",
    ),
    (
        "NEXUS_SH_QUOTE_HTTP_TIMEOUT_SEC",
        "int",
        12,
        "Timeout HTTP cotações (s)",
        "",
        "Cotações",
    ),
    (
        "NEXUS_SH_QUOTE_HTTP_ALLOW_HOSTS",
        "str",
        "",
        "Hosts permitidos (HTTP)",
        "Lista separada por vírgulas; vazio = lista interna (AliExpress).",
        "Cotações",
    ),
    (
        "NEXUS_SH_QUOTE_HTTP_USER_AGENT",
        "str",
        "",
        "User-Agent HTTP",
        "Vazio = defeito interno.",
        "Cotações",
    ),
    (
        "NEXUS_SH_QUOTE_ACTIVITY_LOG",
        "bool",
        False,
        "Feed quando cache de cotação é atualizado",
        "AL-4 por tenant.",
        "Cotações",
    ),
    (
        "NEXUS_SH_QUOTE_CACHE_TTL_SEC",
        "int",
        3600,
        "TTL cache Redis cotações (s)",
        "Máx. 7 dias aplicado no código.",
        "Cotações",
    ),
    (
        "NEXUS_BULK_CONCURRENCY",
        "int",
        3,
        "Paralelismo em bulks",
        "Teto 8 no código.",
        "Bulk",
    ),
    (
        "NEXUS_IDEMPOTENCY_TTL",
        "int",
        86400,
        "TTL idempotência Redis (s)",
        "Chave Idempotency-Key.",
        "Bulk",
    ),
    (
        "NEXUS_BULK_FINGERPRINT_TTL",
        "int",
        600,
        "TTL fingerprint bulk (s)",
        "Dedup sem header explícito.",
        "Bulk",
    ),
    (
        "NEXUS_TASK_SSE_MAX_SEC",
        "int",
        2700,
        "Duração máx. SSE tarefas (s)",
        "60–7200; alinhar com NEXT_PUBLIC_NEXUS_TASK_SSE_MAX_SEC no front.",
        "API / tarefas",
    ),
    (
        "NEXUS_DALLE_MODEL",
        "str",
        "dall-e-3",
        "Modelo DALL·E",
        "",
        "Imagens",
    ),
    (
        "NEXUS_DALLE_SIZE",
        "str",
        "1024x1024",
        "Tamanho DALL·E",
        "",
        "Imagens",
    ),
    (
        "NEXUS_DALLE_QUALITY",
        "str",
        "standard",
        "Qualidade DALL·E",
        "",
        "Imagens",
    ),
    (
        "NEXUS_DALLE_MAX_KEYS",
        "int",
        7,
        "Máx. gatilhos DALL·E por pedido",
        "",
        "Imagens",
    ),
    (
        "NEXUS_IMAGE_GEN_ACTIVITY_LOG",
        "bool",
        False,
        "Feed após gerar imagens",
        "AL-4.",
        "Imagens",
    ),
    (
        "NEXUS_IMAGE_STORAGE_UPLOAD",
        "bool",
        False,
        "Upload PNG para Supabase Storage",
        "IMG-2; requer bucket e service role.",
        "Imagens",
    ),
    (
        "NEXUS_IMAGE_STORAGE_BUCKET",
        "str",
        "nexus-campaign-images",
        "ID do bucket Storage",
        "",
        "Imagens",
    ),
)

RUNTIME_SETTING_KEYS: Tuple[str, ...] = tuple(d[0] for d in _RUNTIME_DEFS_RAW)
RUNTIME_KEY_KIND: Dict[str, str] = {d[0]: d[1] for d in _RUNTIME_DEFS_RAW}
RUNTIME_KEY_DEFAULT: Dict[str, Any] = {d[0]: d[2] for d in _RUNTIME_DEFS_RAW}


def runtime_setting_definitions() -> List[Dict[str, Any]]:
    out: List[Dict[str, Any]] = []
    for key, kind, default, label, desc, cat in _RUNTIME_DEFS_RAW:
        out.append(
            {
                "key": key,
                "kind": kind,
                "default": default,
                "label": label,
                "description": desc,
                "category": cat,
            }
        )
    return out


def effective_runtime_value(key: str) -> Any:
    kind = RUNTIME_KEY_KIND.get(key)
    if not kind:
        return None
    dflt = RUNTIME_KEY_DEFAULT[key]
    if kind == "bool":
        return get_runtime_bool(key, default=bool(dflt))
    if kind == "int":
        return get_runtime_int(key, int(dflt))
    if kind == "float":
        return get_runtime_float(key, float(dflt))
    return get_runtime_str(key, str(dflt))


def source_for_key(key: str) -> str:
    m = _snapshot()
    if key in m:
        return "database"
    if os.getenv(key) is not None and str(os.getenv(key)).strip() != "":
        return "environment"
    return "default"


def serialize_setting_value(key: str, value: Any) -> str:
    kind = RUNTIME_KEY_KIND[key]
    if kind == "bool":
        if isinstance(value, str):
            v = _parse_bool(value, False)
        else:
            v = bool(value)
        return "1" if v else "0"
    if kind == "int":
        return str(int(value))
    if kind == "float":
        return str(float(value))
    return str(value).strip()


def parse_put_value(key: str, value: Any) -> str:
    """Valida e normaliza valor de API (bool, int, float, str)."""
    if key not in RUNTIME_KEY_KIND:
        raise ValueError(f"Chave desconhecida: {key}")
    kind = RUNTIME_KEY_KIND[key]
    if kind == "bool":
        if isinstance(value, bool):
            return "1" if value else "0"
        if isinstance(value, (int, float)):
            return "1" if value else "0"
        if isinstance(value, str):
            return serialize_setting_value(key, value)
        raise ValueError(f"Tipo inválido para {key}")
    if kind == "int":
        return str(int(value))
    if kind == "float":
        return str(float(value))
    if not isinstance(value, str):
        return str(value)
    return value.strip()


def upsert_runtime_settings(db: Any, updates: Dict[str, str]) -> None:
    for k, v in updates.items():
        db.execute(
            text(
                "INSERT INTO system_runtime_settings (key, value, updated_at) "
                "VALUES (:k, :v, NOW()) "
                "ON CONFLICT (key) DO UPDATE SET value = EXCLUDED.value, updated_at = NOW()"
            ),
            {"k": k, "v": v},
        )


def delete_runtime_setting_keys(db: Any, keys: List[str]) -> None:
    for k in keys:
        db.execute(text("DELETE FROM system_runtime_settings WHERE key = :k"), {"k": k})
