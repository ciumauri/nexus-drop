# Nexus Drop — roadmap de automação (vs. fluxo “um clique”)

Referência de mercado: plataformas como [WeDrop](https://wedrop.com.br/inscricao/) maximizam **volume** e **baixa fricção** (conta → loja → catálogo → venda). O Nexus Drop diferencia pelo **motor cognitivo** (7 pecados + `CognitiveArbitrageSelector` + PydanticAI). Stack: **Next.js + Supabase + FastAPI + Redis/Celery**.

**Caixas:** `[x]` = **feito neste repositório** (código + testes onde faz sentido). `[ ]` = **ainda por fechar** no teu processo (ex.: DDL/RLS no Supabase, IMG-*). **Próximo:** = melhoria pós-MVP (não anula o `[x]`).

---

## Objetivo estratégico

Transformar o Nexus num fluxo **quase autónomo**: o vendedor passa de “colar URL” para **aceitar oportunidades já classificadas**, **publicar em lote** e **confiar na reposição automática de preço**, com **transparência** (feed de atividade em tempo real).

---

## Fase 1 — Automação “elite” (backend + workers)

### A. Descoberta automática (auto-mining)

- [x] **AM-1** — Alembic `005` / colunas `source`, `external_url`, `mined_at`; modelo SQLAlchemy; `MinedProductDraft`.
- [x] **AM-2** — `nexus.mining_aliexpress_tick` + stub, Beat 04:00 UTC, opt-in persistência demo (`NEXUS_MINING_STUB_*`). **Próximo:** ingest AliExpress real (API/scraper estável, catálogo).
- [x] **AM-3** — `nexus.mining_shopee_tick` + stub, Beat 05:00 UTC, mesmo opt-in de persistência stub. **Próximo:** Shopee Open Platform / ingest real.
- [x] **AM-4** — `products.cognitive_selection`, `POST /product/{id}/cognitive-score`, geração alinha payload (novo / `existing_product_id`), dashboard “Classificar”, activity log na classificação. **Próximo:** fila assíncrona para N grande + re-score no ingest minerador.
- [x] **AM-5** — `opportunities` (008), stub persist, `GET/PATCH /tenant/opportunities`, bulk-status, dashboard (lote, CTA gerar campanha), sync `cognitive_selection` em oportunidades. **Próximo:** fila de scoring em volume + ingest sem só stub.

### B. Publicação em lote (bulk push)

- [x] **BP-1** — Serviços bulk + FastAPI (`run_bulk_for_products`, `run_publish_bulk_for_user`); Celery + Redis; bulk async + `GET /tasks/{id}`; idempotência; `bulk_idempotency.py`, `task_owner_store`.
- [x] **BP-2** — `ThreadPoolExecutor` nos bulks; `NEXUS_BULK_CONCURRENCY`; um `NexusOrchestrator` por thread na geração.
- [x] **BP-3** — Adaptadores Meli / Amazon / Shopee em publish (`PublishCampaignUseCase`, `nexus_runtime`).
- [x] **BP-4** — `POST /campaign/bulk`, `/campaign/publish/bulk` + async, validação Pydantic, idempotência.
- [x] **BP-5** — Limites + Redis (`test_bulk_queue_limits`, `make test-integration`), stress N=50 mockado (`test_bulk_stress_optional`, `make test-stress`). **Próximo:** stress com API/IA real em staging.

### C. Sincronização de estoque e preço (self-healing)

- [x] **SH-1** — MarginGuard (`run_margin_guard_tick`, lock Redis, snapshots, `GET /tenant/margin-guard/last`), dashboard, activity logs opt-in; `published_heal` opt-in + republish. **Próximo:** preço live nos marketplaces + aprovações antes de republish.
- [x] **SH-2** — `sh_quote_refresh`, `sh_quote_http_fetch`, tick Celery + Beat opt-in, allowlist, `NEXUS_SH_QUOTE_ACTIVITY_LOG`. **Próximo:** taxa aceitável em JS-heavy, API oficial ou anti-bot robusto.
- [x] **SH-3** — `margin_policy` stub, `listing_prices`, `GET /tenant/publications/recent`, margem vs custo, `NEXUS_MARGIN_ALERT_PCT`. **Próximo:** preço live + update por listing + política por tenant.
- [x] **SH-4** — `try_acquire_sh_margin_tick_lock` + `sh_quote_cache` (TTL configurável). *Extensão:* locks por SKU, invalidação.
- [x] **SH-5** — Beat `nexus.beat_tick` (MarginGuard + locks; mining AM-2/AM-3; `sh_quote_refresh` opt-in); `NEXUS_CELERY_BEAT_SCHEDULE_DISABLED`.

---

## Fase 2 — Interface “fricção zero” (Next.js + Shadcn)

- [x] **UI-1** — Integrações + overlay Supabase→env (Meli, Amazon SP-API, Shopee). **Próximo:** wizard multi-passo polido.
- [x] **UI-2** — Dashboard: MarginGuard, publicações recentes, oportunidades (classificar, lote, gerar campanha), inventário minerados, `GET /product/{id}` + nova campanha com `existing_product_id`. **Próximo:** stress scores / vitrine rica quando ingest AM real estiver activo.
- [x] **UI-3** — TanStack Table: filtro, ordenação, checkboxes, bulk (inventário + campanhas).
- [x] **UI-4** — Barra % Celery (`GET /tasks/{id}` + `onProgress`). *Opcional:* SSE.

---

## Fase 3 — Imagens com IA

- [x] **IMG-1** — `POST .../images/generate` síncrono + **`.../images/generate/async`** (Celery `nexus.campaign_images`); `campaign_images_job` + `OPENAI_API_KEY` / `NEXUS_DALLE_*`. **Próximo:** idempotência / barra UI no detalhe da campanha.
- [x] **IMG-2** — `supabase_campaign_image_storage` + env `NEXUS_IMAGE_STORAGE_UPLOAD=1`; upload após DALL·E; DDL [`docs/supabase/storage_campaign_images.sql`](./supabase/storage_campaign_images.sql). **Próximo:** bucket privado + signed URLs / limpeza TTL.
- [x] **IMG-3** — UI: gerar DALL·E + pré-visualização; **`strategy_config.cover_image_sin`** + `PATCH /campaign/by-id/{id}`; publish (bulk/ORM) ordena imagens com capa. **Próximo:** crop + mais campos de media pack.

---

## Fase 4 — Transparência: log de atividade + Realtime

### Base de dados (Supabase) — execução na tua instância

- [ ] **AL-1** — Aplicar no projecto [`docs/supabase/activity_logs.sql`](./supabase/activity_logs.sql) (DDL versionado no repo).
- [ ] **AL-2** — Rever RLS em produção: `activity_logs` (select own; insert via service role ou policy opcional no SQL) + [`docs/supabase/nexus_saas.sql`](./supabase/nexus_saas.sql) (profiles / integrations).
- [ ] **AL-3** — Confirmar Realtime a funcionar após o script (`pg_publication_tables` / mesmo ficheiro inclui bloco idempotente).

### Backend

- [x] **AL-4** — `log_nexus_activity` em generate, publish, bulks, MarginGuard (opt-ins), oportunidades (PATCH + bulk), tick SH-2 (`NEXUS_SH_QUOTE_ACTIVITY_LOG`), classificação cognitiva, geração DALL·E (`NEXUS_IMAGE_GEN_ACTIVITY_LOG`). **Próximo:** eventos com preço live / republicação automática.

### Frontend

- [x] **AL-5** — `useNexusRealtime` (`web/src/hooks/use-nexus-realtime.ts`).
- [x] **AL-6** — `ActivityFeed` (`web/src/components/nexus/activity-feed.tsx`).
- [x] **AL-7** — `ActivityFeed` no `DashboardOverview`.

---

## Fase 5 — Segurança e produto

- [x] **SEC-1** — JWT Supabase no FastAPI; `POST /exchange/seed` com `ALLOW_EXCHANGE_SEED`.
- [ ] **SEC-2** — Validar/completar [`docs/supabase/nexus_saas.sql`](./supabase/nexus_saas.sql) (profiles, integrations, RLS) no teu projeto.
- [x] **SEC-3** — `GET /tenant/metrics/daily` + gráfico (criações/dia) no dashboard. **Próximo:** lucro/margem real via APIs de vendas.

---

## Ordem sugerida (equipa / Cursor)

1. AL-1 → AL-3 no Supabase; depois fechar AL-4 segundo o teu critério de eventos.
2. BP-5 se quiseres hardening antes de escala.
3. SH-2 / SH-3 produção; AM-2 / AM-3 / AM-5 produção.
4. UI-2 polish; reforçar IMG-2 (signed URLs / bucket privado) se necessário.
5. SEC-2 / SEC-3.

---

## Legenda dos prefixos

- **AM** = Auto-mining · **BP** = Bulk publish · **SH** = Self-healing · **UI** = Interface · **IMG** = Imagens · **AL** = Activity log · **SEC** = Segurança

Última atualização: **2026-04-03** — `[x]` alinhado ao código no repo; `[ ]` = deploy Supabase (AL-1…3, SEC-2, bucket IMG-2); **Próximo:** = hardening/produção sem apagar o que já foi entregue.
