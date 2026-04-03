# Nexus Drop — roadmap de automação (vs. fluxo “um clique”)

Referência de mercado: plataformas como [WeDrop](https://wedrop.com.br/inscricao/) maximizam **volume** e **baixa fricção** (conta → loja → catálogo → venda). O Nexus Drop diferencia pelo **motor cognitivo** (7 pecados + `CognitiveArbitrageSelector` + PydanticAI). Este documento alinha **o que falta** para fechar o ciclo **descoberta → geração → publicação → manutenção de margem**, usando a stack já adotada: **Next.js + Supabase + FastAPI + Redis/Celery**.

**Legenda das caixas:** `[x]` = já está feito no repositório (código). `[ ]` = ainda não feito. Texto **(parcial)** = parte feita; a linha fica `[ ]` até o critério estar fechado.

---

## Objetivo estratégico

Transformar o Nexus num fluxo **quase autónomo**: o vendedor passa de “colar URL” para **aceitar oportunidades já classificadas**, **publicar em lote** e **confiar na reposição automática de preço**, com **transparência** (feed de atividade em tempo real).

---

## Fase 1 — Automação “elite” (backend + workers)

### A. Descoberta automática (auto-mining)

- [x] **AM-1** — Extensão de `products`: colunas `source`, `external_url`, `mined_at` (Alembic `005_product_mining`); modelo SQLAlchemy; `MinedProductDraft` em `Application/Schemas/mined_product.py`. **Falta:** ingest dos workers AM-2/3.
- [ ] **AM-2** — **(parcial)** `nexus.mining_aliexpress_tick` + stub; Beat **04:00 UTC**; **opt-in** persistência demo (`NEXUS_MINING_STUB_PERSIST` + `NEXUS_MINING_STUB_USER_ID`, dedup `NEXUS_MINING_STUB_DEDUP_HOURS`). **Falta:** API/scraper real, catálogo minerado.
- [ ] **AM-3** — **(parcial)** `nexus.mining_shopee_tick` + stub; Beat **05:00 UTC**; mesmo opt-in de persistência stub que AM-2. **Falta:** Open Platform / ingest real.
- [ ] **AM-4** — **(parcial)** Coluna `products.cognitive_selection` + `POST /product/{id}/cognitive-score`; geração de campanha grava o mesmo payload no produto (novo ou `existing_product_id`); dashboard mostra pecado / botão Classificar. **Falta:** fila assíncrona se N grande; re-score automático no ingest minerador.
- [ ] **AM-5** — **(parcial)** `GET /product/list?mined_only=true` + `cognitive_selection` na resposta; vitrine no dashboard. **Falta:** modelo “oportunidade” dedicado / fila se for assíncrono.

### B. Publicação em lote (bulk push)

- [x] **BP-1** — Serviços bulk + FastAPI: `run_bulk_for_products` / `run_publish_bulk_for_user`; Celery + Redis; `POST …/bulk/async` e `publish/bulk/async`; `GET /tasks/{id}`; idempotência (`Idempotency-Key` + fingerprint, `reused`); `bulk_idempotency.py`, `task_owner_store`.
- [x] **BP-2** — Paralelismo por item: `ThreadPoolExecutor` em `bulk_campaign_service` / `bulk_publish_service`; `NEXUS_BULK_CONCURRENCY`; um `NexusOrchestrator` por thread na geração.
- [x] **BP-3** — Adaptadores Meli / Amazon / Shopee nos fluxos de publicação (`PublishCampaignUseCase`, `nexus_runtime`).
- [x] **BP-4** — `POST /campaign/bulk`, `/campaign/publish/bulk` + async com validação Pydantic e idempotência.
- [ ] **BP-5** — **(parcial)** Limites + Redis (`test_bulk_queue_limits`, integração `make test-integration`). Stress **N=50** mockado: `tests/test_bulk_stress_optional.py`, `RUN_BULK_STRESS=1` ou `make test-stress`. **Falta:** stress contra API/IA real em staging.

### C. Sincronização de estoque e preço (self-healing)

- [ ] **SH-1** — **(parcial)** `run_margin_guard_tick()` + snapshot DB + **`margin_watchlist_preview`** + Redis por user + **`GET /tenant/margin-guard/last`** + ramo opt-in **`published_heal`** (campanhas `published`, cotação `aliexpress_supply_client` → cache SH-4, reprecificação + **`run_publish_bulk_for_user`** com `NEXUS_MARGIN_GUARD_AUTO_REPRICE=1`). **Falta:** preço lista real no marketplace (só `products.prices`), ingest automático no cache sem passo manual, fila/approvals.
- [ ] **SH-2** — **(parcial)** Stub + **`aliexpress_supply_client`** leem **`sh_quote_cache`** por URL real do produto; ainda sem HTTP/scraper/API Ali por defeito. **Falta:** fetch confiável, SKU, CAPTCHA/rate limits.
- [ ] **SH-3** — **(parcial)** `margin_policy` stub + reprecificação no heal (escala `prices`, republicação). **Falta:** preço de venda real por marketplace (API Meli/Shopee), update incremental vs listing id.
- [ ] **SH-4** — **(parcial)** Redis: lock tick + **`sh_quote_cache`** (`quote_cache_*_for_product_url`, TTL `NEXUS_SH_QUOTE_CACHE_TTL_SEC`). **Falta:** locks finos por SKU / invalidação.
- [x] **SH-5** — Celery Beat com tarefa horária `nexus.beat_tick` (inclui stub SH-1 + lock SH-4); desligar com `NEXUS_CELERY_BEAT_SCHEDULE_DISABLED=1`. **Falta:** lógica real `check_all_campaigns` / margem.

---

## Fase 2 — Interface “fricção zero” (Next.js + Shadcn)

- [x] **UI-1** — Integrações + publicação com overlay Supabase→env para **Meli**, **Amazon SP-API** e **Shopee** (`build_amazon_adapter_for_user`, `resolve_shopee_for_publish`); Shopee exige `access_token` em integrations ou `SHOPEE_ACCESS_TOKEN`. **Falta:** polish wizard multi-passo.
- [ ] **UI-2** — **(parcial)** Cartão **MarginGuard (último pulso)** + oportunidades mineradas / Classificar (AM-4). **Falta:** vitrine rica (ações em lote, stress scores) quando ingest AM-2/3 estiver ativo.
- [x] **UI-3** — TanStack Table + filtro + ordenação em inventário e campanhas; checkboxes e bulk mantidos. **Opcional:** CTA “Nexus Flash Publish” / polish visual extra.
- [x] **UI-4** — Barra com **%** na fila Celery (`progress`/`current`/`total` em `GET /tasks/{id}` + `onProgress` no front); pedido síncrono mantém indeterminado. **Opcional:** SSE em vez de poll.

---

## Fase 3 — “Pulo do gato”: imagens com IA

- [ ] **IMG-1** — Pipeline `image_prompts` → DALL·E 3 ou API compatível (secrets só backend).
- [ ] **IMG-2** — Armazenar URLs (Supabase Storage / S3) ligadas a `campaign_id` / `product_id` (RLS se metadados em Postgres).
- [ ] **IMG-3** — UI pré-visualização / substituir capa antes do publish em lote (opcional).

---

## Fase 4 — Transparência: log de atividade + Realtime

**Baseline no repo:** `supabase_activity_log.py`; eventos em generate, publish, `campaign/bulk`, `campaign/publish/bulk`; front `useNexusRealtime` + `ActivityFeed` no dashboard; SEC-1 no FastAPI.

### Base de dados (Supabase)

- [ ] **AL-1** — **(parcial)** Tabela `activity_logs`: DDL em [`docs/supabase/activity_logs.sql`](./supabase/activity_logs.sql) — **tu aplicas no Supabase** (não é “feito” até estar na tua instância).
- [ ] **AL-2** — **(parcial)** RLS + inserts via service role: backend já usa service role; **policies finais no teu projeto**.
- [ ] **AL-3** — **(parcial)** Realtime na tabela: **ativar no dashboard Supabase** se ainda não estiver.

### Backend

- [ ] **AL-4** — **(parcial)** `log_nexus_activity` em orquestrador + bulk + **MarginGuard** (margem fina no preview, opt-in `NEXUS_THIN_MARGIN_ACTIVITY_LOG=1`; snapshot Redis por user, opt-in `NEXUS_SH_USER_MARGIN_SNAPSHOT_ACTIVITY_LOG=1`). **Falta:** mais eventos SH (preço real, recálculo).

### Frontend

- [x] **AL-5** — Hook `useNexusRealtime` — `web/src/hooks/use-nexus-realtime.ts`.
- [x] **AL-6** — Componente `ActivityFeed` — `web/src/components/nexus/activity-feed.tsx`.
- [x] **AL-7** — `ActivityFeed` no `DashboardOverview` — `web/src/components/nexus/dashboard-overview.tsx`.

---

## Fase 5 — Fundações de segurança e produto (paralelo)

- [x] **SEC-1** — JWT Supabase no FastAPI; `user_id` do token; Bearer + HS256 ou JWKS; dev sem secret; `POST /exchange/seed` só com `ALLOW_EXCHANGE_SEED`.
- [ ] **SEC-2** — **(parcial)** SQL `profiles` + `integrations` + RLS — [`docs/supabase/nexus_saas.sql`](./supabase/nexus_saas.sql); validar/completar no Supabase.
- [ ] **SEC-3** — **(parcial)** Gráfico dashboard: **feito** `GET /tenant/metrics/daily` + gráfico (criações/dia); **falta** lucro/margem real via APIs de vendas.

---

## Ordem sugerida de execução (equipa / Cursor)

1. Fechar **AL-1…AL-3** no Supabase (deploy) se ainda não estiverem ativos.
2. ~~**AL-5…AL-7**~~ (feito no código).
3. ~~**BP-1…BP-4**~~; opcional **BP-5** stress N=50.
4. ~~**UI-3 + UI-4**~~ — DataTable + progresso % com Celery (essencial feito).
5. ~~**SH-5**~~ (beat `nexus.beat_tick`); **SH-1…SH-4** + lógica no tick.
6. ~~**AM-1**~~ (colunas `products`); **AM-2…AM-5** (workers + oportunidades).
7. ~~**UI-1**~~ (Meli por tenant + modal); **UI-2** (enriquecer com AM-4…).
8. **IMG-1…IMG-3**.

---

## Legenda rápida

- **AM** = Auto-mining · **BP** = Bulk publish · **SH** = Self-healing · **UI** = Interface · **IMG** = Imagens · **AL** = Activity log · **SEC** = Segurança

Última atualização: **2026-04-03** — SH-1 `published_heal` (cache → DB + republish opt-in); Redis snapshot MarginGuard; SH-4 quote cache; AL-4; AM-2/AM-3 stub persist.
