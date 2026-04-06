# Nexus Drop — roadmap de automação (vs. fluxo “um clique”)

Referência de mercado: plataformas como [WeDrop](https://wedrop.com.br/inscricao/) maximizam **volume** e **baixa fricção** (conta → loja → catálogo → venda). O Nexus Drop diferencia pelo **motor cognitivo** (7 pecados + `CognitiveArbitrageSelector` + PydanticAI). Stack: **Next.js + Supabase + FastAPI + Redis/Celery**.

**Caixas:** `[x]` = **feito neste repositório** (código + testes onde faz sentido). `[ ]` = **fora do critério “feito no repo”** — tipicamente **deploy** na tua instância (Supabase, buckets, RLS) ou trabalho futuro; não invalida os `[x]`. **Próximo:** = melhoria pós-MVP (não anula o `[x]`).

### Estado do roadmap (resumo)

| Âmbito | Situação |
|--------|----------|
| **Código no monorepo** (Fases 1–5: itens `[x]` neste doc — pipeline, UI, IMG, logs+Realtime na app, SEC core; **FE-1…10**) | **Fechado** para o MVP de automação descrito: entregas com `[x]` estão no Git. |
| **Operação** (aplicar SQL no Supabase + checklist SEC) | **Procedimento fechado no repo** — [`docs/supabase/README.md`](./supabase/README.md) (ordem, verificações, auditoria). A **execução** continua manual por ambiente (Studio / CI). |
| **Evolução** (itens **Próximo:** por linha — ingest real AM, stress real BP-5, lucros SEC-3, etc.) | **Backlog pós-MVP**, não faz parte do “fechamento” do roadmap de código. |

---

## Arquitetura de telas — contrato canónico (front-end)

Este bloco é a **autoridade de domínio** para o Cursor e para qualquer agente: **não normalizar** rotas para “padrão de mercado” (`/inventory`, `/integrations`, etc.) se isso **quebrar** o que o repositório já fixou. Nomes de ficheiro em `web/src/app/(dashboard)/…` e **URLs abaixo** são a fonte de verdade.

### Contrato de rotas e navegação

| Rota | Componente principal | Domínio |
|------|---------------------|---------|
| `/dashboard` | `DashboardOverview` | Monitorização (métricas, oportunidades, MarginGuard, `ActivityFeed` / workers). |
| `/produtos` | `ProductsPage` | **Mercado / mineração:** vitrine do que o sistema encontrou (AM-3 + mapeamento fornecedor AM-2). Ação típica: **adicionar ao atalho** (“Meus produtos”). |
| `/meus-produtos` | `MyProductsPage` | **Inventário privado / triagem:** favoritos do lojista, **bulk** “Gerar campanhas”, remoção de favoritos; produtos manuais (quando aplicável) tratam-se **aqui**, não em `/produtos`. |
| `/campaigns/new` | `CampaignNewPage` | **Laboratório:** copy, pecados, `MobilePreview`, `product_id` / `existing_product_id` na query. |
| `/campaigns` | Lista + `CampaignsDataTable` | **Gestão:** campanhas persistidas, estados, sincronização / self-healing conforme backend. |
| `/settings` | `SettingsPage` + `IntegrationChannelPanel` | **Integrações** (Meli, Shopee, Amazon). **Não** usar `/integrations` como rota canónica no menu. |
| `/inventory` | — | **Apenas** `redirect("/produtos")`. Sem lógica de página. |

Autenticação: `/login`, `/register`, `/forgot`. Detalhe: `/campaigns/[id]` para edição/visualização de uma campanha.

### Checklist de implementação (contrato FE)

**Legenda:** igual ao início deste doc — `[x]` = já está no repositório (comportamento verificável); `[ ]` = ainda falta ou está incompleto face ao contrato acima. Prefixo **FE-** = *front-end / navegação* (só esta secção).

- [x] **FE-1** — Rotas canónicas no `AppSidebar` (`/dashboard`, `/produtos`, `/meus-produtos`, `/campaigns`, `/settings` como “Integrações”).
- [x] **FE-2** — `/inventory` é só `redirect("/produtos")` (sem página de negócio).
- [x] **FE-3** — `CampaignNewPage` aceita `product_id` ou `existing_product_id` na query (laboratório a partir de produto existente).
- [x] **FE-4** — `/meus-produtos`: lista `shortlist_only`, checkboxes, bulk **Gerar campanhas** (fila/SSE), **Retirar** favorito, `InventoryDataTable`.
- [x] **FE-5** — `/dashboard`: `ActivityFeed` integrado no `DashboardOverview` (ver também **AL-7**).
- [x] **FE-6** — `/produtos`: **apenas** vitrine de mineração (`mined_only`); **sem** aba “Biblioteca manual”; **sem** CTA “Nova campanha”; legado `?tab=library` → `/meus-produtos`; `?tab=mining|mined` → `/produtos` limpo.
- [x] **FE-7** — `/meus-produtos`: CTA **Nova campanha**; coluna **Laboratório** → `/campaigns/new?existing_product_id=…` via `InventoryDataTable` (`showLaboratoryLink`).
- [x] **FE-8** — `/meus-produtos`: cartão **Manuais (ainda não favoritos)** (`manual_only` + filtro `!seller_shortlist_at`) com “Adicionar” + Laboratório.
- [x] **FE-9** — Links internos para `/produtos` **sem** `?tab=` (ex.: dashboard; cópia em Meus produtos).
- [x] **FE-10** — Toasts **Sonner** (`AppProviders`): favoritos em Produtos/Meus produtos; lote **Gerar campanhas**; lote **Publicar** em `/campaigns`. O `ActivityFeed` continua dependente de eventos **AL-*** no backend / Realtime.

### Mapa de fluxo e botões (contrato visual)

**Esteira:** mineração (mercado) → escolha (teu inventário) → campanha (laboratório + lista).

1. **`/produtos`** — Objetivo: ver o que o robô classificou como oportunidade. **Ação principal:** adicionar aos “Meus produtos” (shortlist com `user_id`). **Evitar:** gerar campanha em massa ou “Nova campanha” como fluxo principal desta vitrine (isso é `/meus-produtos` / laboratório).
2. **`/meus-produtos`** — Objetivo: decidir o que vira anúncio. **Ações individuais:** **Laboratório** → `/campaigns/new?existing_product_id=…` (ou `product_id` na query; ver `CampaignNewPage`). **Remover** = sair dos favoritos. **Bulk:** checkboxes + “Gerar campanhas” (Celery / filas já previstas no backend).
3. **`/campaigns/new`** — Objetivo: refino humano + IA. Tabs/pecados, “Gerar com IA”, pré-visualização; publicação nos canais conforme integrações em `/settings`.
4. **`/campaigns`** — Objetivo: frota na rua. Pausar/ativar, links para marketplaces, badges de estado (incl. alertas de margem / MarginGuard quando exposto na API).

### Regras críticas (anti-erro para agentes)

- **`/inventory`:** só redirect para `/produtos`; **não** implementar páginas ou pastas novas com lógica de negócio nessa URL.
- **Componentes:** reutilizar `web/src/components/nexus/*` (`InventoryDataTable`, `CampaignsDataTable`, `ActivityFeed`, etc.). **Não** duplicar tabelas ou badges com outro nome sem extração explícita.
- **Multi-tenancy:** ações de publicação, bulks e PATCH de inventário/shortlist devem continuar a transportar **`user_id` (Supabase)** / JWT alinhado ao FastAPI — não introduzir atalhos sem isolamento por tenant.
- **Fluxo negocial preferencial:** `/produtos` → `/meus-produtos` → `/campaigns` (ou `/campaigns/new`). Entradas diretas no laboratório (URL) são exceção para power users, não desculpa para misturar “mercado global” com “meu inventário” na mesma UI.
- **Feedback:** cliques pesados (“Gerar”, “Publicar”) devem ter feedback claro (toast e/ou progresso SSE); eventos relevantes devem alimentar **`ActivityFeed`** / logs quando o backend os emitir (**AL-*** / realtime).

### Norte do produto (resumo)

A estratégia é **mineração reversa:** o backend caça o que vende no BR; **`/produtos`** expõe a vitrine; **`/meus-produtos`** é onde o lojista **valida** o que é “seu”; **`/campaigns` + `/campaigns/new`** materializam copy de impacto e publicação. O diferencial cognitivo (pecados / selector) vive **no fluxo de campanha**, não em reinventar rotas.

---

## Objetivo estratégico

Transformar o Nexus num fluxo **quase autónomo**: o vendedor passa de “colar URL” para **aceitar oportunidades já classificadas**, **publicar em lote** e **confiar na reposição automática de preço**, com **transparência** (feed de atividade em tempo real).

---

## Fase 1 — Automação “elite” (backend + workers)

### A. Descoberta automática (auto-mining)

- [x] **AM-1** — Alembic `005` / colunas `source`, `external_url`, `mined_at`; modelo SQLAlchemy; `MinedProductDraft`.
- [x] **AM-3** — **Radar multi-marketplace (HTTP real nos 4 canais BR), primeiro na pipeline reversa:** `marketplace_spy` com **Mercado Livre** (API pública MLB), **Shopee BR**, **Amazon.com.br** (ASIN via resultados), **Magazine Luiza** (`__NEXT_DATA__`); modo `NEXUS_MARKETPLACE_SPY_MODE=stub` só para CI. Beat **horário** minuto 10 UTC (`nexus.mining_shopee_tick`). Persistência: `NEXUS_MINING_ASSIGN_USER_ID` ou stub persist; `NEXUS_MARKETPLACE_SPY_CHANNELS`, `NEXUS_MARKETPLACE_SPY_MAX_STUB_PERSISTS_PER_TICK`, queries `NEXUS_SPY_*_QUERY`, `NEXUS_MINING_BRL_USD_RATE`. **Próximo:** parcerias oficiais; **browser industrial** — Playwright **só no worker** + Ollama local para extrair SKU/categorização (ver [`docs/MINING_PLAYWRIGHT_PLAN.md`](./MINING_PLAYWRIGHT_PLAN.md)); encadear demanda → fonte com AM-2.
- [x] **AM-2** — `nexus.mining_aliexpress_tick` + stub, Beat **05:00 UTC** (a seguir ao AM-3), opt-in persistência demo (`NEXUS_MINING_STUB_*`). **Próximo:** ingest AliExpress real (API/scraper estável, catálogo).
- [x] **AM-4** — `products.cognitive_selection`, `POST /product/{id}/cognitive-score`, geração alinha payload (novo / `existing_product_id`), dashboard “Classificar”, activity log na classificação. **Próximo:** fila assíncrona para N grande + re-score no ingest minerador.
- [x] **AM-5** — `opportunities` (008), stub persist, `GET/PATCH /tenant/opportunities`, bulk-status, dashboard (lote, CTA gerar campanha), sync `cognitive_selection` em oportunidades. **Próximo:** fila de scoring em volume + ingest sem só stub.

### B. Publicação em lote (bulk push)

- [x] **BP-1** — Serviços bulk + FastAPI (`run_bulk_for_products`, `run_publish_bulk_for_user`); Celery + Redis; bulk async + `GET /tasks/{id}` + **SSE** `GET /tasks/{id}/events` (`text/event-stream`, `NEXUS_TASK_SSE_MAX_SEC`, `X-Accel-Buffering: no`, `is_disconnected` no loop); respostas 202 com `stream_path` + `poll_path`; idempotência; `bulk_idempotency.py`, `task_owner_store`. **Web:** `nexus-bulk-async.ts` — consumo SSE via `fetch` (Bearer), reconexão com backoff, **GET final** após evento `TIMEOUT` (evita falso “limbo” por race com o corte da sessão).
- [x] **BP-2** — `ThreadPoolExecutor` nos bulks; `NEXUS_BULK_CONCURRENCY`; um `NexusOrchestrator` por thread na geração.
- [x] **BP-3** — Adaptadores Meli / Amazon / Shopee em publish (`PublishCampaignUseCase`, `nexus_runtime`).
- [x] **BP-4** — `POST /campaign/bulk`, `/campaign/publish/bulk` + async, validação Pydantic, idempotência.
- [x] **BP-5** — Limites + Redis (`test_bulk_queue_limits`, `make test-integration`), stress N=50 mockado (`test_bulk_stress_optional`, `make test-stress`). **Próximo:** stress com API/IA real em staging.

### C. Sincronização de estoque e preço (self-healing)

- [x] **SH-1** — MarginGuard (`run_margin_guard_tick`, lock Redis, snapshots, `GET /tenant/margin-guard/last`), dashboard, activity logs opt-in; `published_heal` opt-in + republish. **Próximo:** preço live nos marketplaces + aprovações antes de republish.
- [x] **SH-2** — `sh_quote_refresh`, `sh_quote_http_fetch`, tick Celery + Beat opt-in, allowlist, `NEXUS_SH_QUOTE_ACTIVITY_LOG`. **Próximo:** taxa aceitável em JS-heavy, API oficial ou anti-bot robusto.
- [x] **SH-3** — `margin_policy` stub, `listing_prices`, `GET /tenant/publications/recent`, margem vs custo, `NEXUS_MARGIN_ALERT_PCT`. **Próximo:** preço live + update por listing + política por tenant.
- [x] **SH-4** — `try_acquire_sh_margin_tick_lock` + `sh_quote_cache` (TTL configurável). *Extensão:* locks por SKU, invalidação.
- [x] **SH-5** — Beat `nexus.beat_tick` (MarginGuard + locks; mineração AM-3→AM-2; `sh_quote_refresh` opt-in); `NEXUS_CELERY_BEAT_SCHEDULE_DISABLED`.

---

## Fase 2 — Interface “fricção zero” (Next.js + Shadcn)

- [x] **UI-1** — Integrações + overlay Supabase→env (Meli, Amazon SP-API, Shopee). **Próximo:** wizard multi-passo polido.
- [x] **UI-2** — Dashboard: MarginGuard, publicações recentes, oportunidades (classificar, lote, gerar campanha), inventário minerados, `GET /product/{id}` + nova campanha com `existing_product_id`. **Próximo:** stress scores / vitrine rica quando ingest AM real estiver activo.
- [x] **UI-3** — TanStack Table: filtro, ordenação, checkboxes, bulk (inventário + campanhas).
- [x] **UI-4** — Barra % Celery em bulks e **IMG async** (página campanha): SSE via `postCampaignImagesGenerateWithQueue` / bulks (`stream_path` → `/api/nexus/tasks/.../events`), `onProgress`; IMG mostra **percentagem** durante `nexus.campaign_images` (meta PROGRESS); entretanto preparação DB / storage pós-lote pode ainda ser curta sem fraccionamento. Diagnóstico: `GET /tasks/{id}`. `NEXT_PUBLIC_NEXUS_TASK_SSE_MAX_SEC` alinhado ao API.

---

## Fase 3 — Imagens com IA

- [x] **IMG-1** — `POST .../images/generate` síncrono + **`.../images/generate/async`** (Celery `nexus.campaign_images`); `campaign_images_job` + `OPENAI_API_KEY` / `NEXUS_DALLE_*`; 202 com `stream_path`; **idempotência** Redis (`Idempotency-Key` + fingerprint `campaign_images`, mesmos TTL que bulk); **UI** consome SSE + chave por clique; worker reporta **PROGRESS** por gatilho DALL·E.
- [x] **IMG-2** — `supabase_campaign_image_storage` + env `NEXUS_IMAGE_STORAGE_UPLOAD=1`; upload após DALL·E; DDL [`docs/supabase/storage_campaign_images.sql`](./supabase/storage_campaign_images.sql). **Próximo:** bucket privado + signed URLs / limpeza TTL.
- [x] **IMG-3** — UI: gerar DALL·E + pré-visualização; **`strategy_config.cover_image_sin`** + `PATCH /campaign/by-id/{id}`; publish (bulk/ORM) ordena imagens com capa. **Próximo:** crop + mais campos de media pack.

---

## Fase 4 — Transparência: log de atividade + Realtime

### Base de dados (Supabase) — execução na tua instância

*Entrega no repositório: DDL idempotente + [`docs/supabase/README.md`](./supabase/README.md). Aplica no **teu** projecto quando fores a produção.*

- [x] **AL-1** — Tabela e índices em [`docs/supabase/activity_logs.sql`](./supabase/activity_logs.sql); aplicar conforme [`docs/supabase/README.md`](./supabase/README.md).
- [x] **AL-2** — RLS `activity_logs` (select own; insert via service role documentado) + políticas `profiles` / `integrations` em [`docs/supabase/nexus_saas.sql`](./supabase/nexus_saas.sql); **checklist de auditoria** no README.
- [x] **AL-3** — Bloco `supabase_realtime` idempotente no mesmo SQL; queries de verificação no README.

### Backend

- [x] **AL-4** — `log_nexus_activity` em generate, publish, bulks, MarginGuard (opt-ins), oportunidades (PATCH + bulk), tick SH-2 (`NEXUS_SH_QUOTE_ACTIVITY_LOG`), classificação cognitiva, geração DALL·E (`NEXUS_IMAGE_GEN_ACTIVITY_LOG`). **Próximo:** eventos com preço live / republicação automática; **fases do radar** (Playwright / Ollama) visíveis no `ActivityFeed` — ver [`docs/MINING_PLAYWRIGHT_PLAN.md`](./MINING_PLAYWRIGHT_PLAN.md).

### Frontend

- [x] **AL-5** — `useNexusRealtime` (`web/src/hooks/use-nexus-realtime.ts`).
- [x] **AL-6** — `ActivityFeed` (`web/src/components/nexus/activity-feed.tsx`).
- [x] **AL-7** — `ActivityFeed` no `DashboardOverview`.

---

## Fase 5 — Segurança e produto

- [x] **SEC-1** — JWT Supabase no FastAPI; `POST /exchange/seed` com `ALLOW_EXCHANGE_SEED`.
- [x] **SEC-2** — Script [`docs/supabase/nexus_saas.sql`](./supabase/nexus_saas.sql) com RLS idempotente (`drop policy if exists`); trigger `handle_new_user`. **Pós-apply:** checklist em [`docs/supabase/README.md`](./supabase/README.md).
- [x] **SEC-3** — `GET /tenant/metrics/daily` + gráfico (criações/dia) no dashboard. **Próximo:** lucro/margem real via APIs de vendas.

---

## Pós-roadmap — operação e evolução

Ordenação sugerida **após** o fecho do código no repositório (não lista de entregas em falta no Git):

1. **Supabase:** seguir [`docs/supabase/README.md`](./supabase/README.md) (ordem **nexus_saas → activity_logs → storage**); validar **Realtime** + `ActivityFeed`.
2. **Auditoria:** checklist SEC/AL-2 no mesmo README antes de tráfego real.
3. **Edge / API:** Nginx (ou similar) — `proxy_buffering off` no *location* de `GET /tasks/*/events` se vires truncagem; o API envia `X-Accel-Buffering: no`.
4. **Produto:** BP-5 em staging com IA real se necessário; AM-2/3/5 e SH-2/3 com conectores reais quando saíres de stub; IMG-2 (bucket privado / signed URLs) se a política de dados exigir.
5. **Polish:** UI-2 vitrine rica; **Próximo:** das linhas AM/BP/SH/IMG/SEC conforme prioridade de negócio.

---

## Legenda dos prefixos

- **AM** = Auto-mining · **BP** = Bulk publish · **SH** = Self-healing · **UI** = Interface · **IMG** = Imagens · **AL** = Activity log · **SEC** = Segurança · **FE** = Contrato de telas / front-end · **AM-3** inclui registry `marketplace_spy` (N canais).

---

**Roadmap de automação (código + artefactos Supabase)** — **finalizado** em **2026-04-03**: itens **AL-1…AL-3** e **SEC-2** estão **entregues no repo** (SQL + README de apply/verificação); a **correr** os scripts no teu projecto Supabase é passo de **deploy**, não de desenvolvimento em falta. **FE-1…FE-10** fechados; **Pós-roadmap** guia *evolução* e mineração/publicação reais.
