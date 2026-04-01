# Nexus Drop — roadmap de automação (vs. fluxo “um clique”)

Referência de mercado: plataformas como [WeDrop](https://wedrop.com.br/inscricao/) maximizam **volume** e **baixa fricção** (conta → loja → catálogo → venda). O Nexus Drop diferencia pelo **motor cognitivo** (7 pecados + `CognitiveArbitrageSelector` + PydanticAI). Este documento alinha **o que falta** para fechar o ciclo **descoberta → geração → publicação → manutenção de margem**, usando a stack já adotada: **Next.js + Supabase + FastAPI + Redis/Celery**.

---

## Objetivo estratégico

Transformar o Nexus num fluxo **quase autónomo**: o vendedor passa de “colar URL” para **aceitar oportunidades já classificadas**, **publicar em lote** e **confiar na reposição automática de preço**, com **transparência** (feed de atividade em tempo real).

---

## Fase 1 — Automação “elite” (backend + workers)

### A. Descoberta automática (auto-mining)

| ID | Task | Notas |
|----|------|--------|
| AM-1 | Definir contrato de “produto minerado” (schema Pydantic + tabela ou reutilização de `products` com `source`, `external_url`, `mined_at`) | Alinhar com Alembic e `user_id` |
| AM-2 | Worker Celery: job periódico que varre listas “mais vendidos” **AliExpress** (API/scraper oficial conforme licença) | Rate limits, filas dedicadas |
| AM-3 | Worker Celery: idem **Shopee** (região alvo) | Mesma abstração que AM-2 |
| AM-4 | Pipeline: cada SKU passa pelo `CognitiveArbitrageSelector` **antes** de aparecer no dashboard | Persistir `cognitive_selection` / pecado alvo |
| AM-5 | Expor `GET` (ou fila → DB) para o front listar “oportunidades” filtradas por `user_id` / tenant | Hoje: listagens já existem; estender modelo |

### B. Publicação em lote (bulk push)

| ID | Task | Notas |
|----|------|--------|
| BP-1 | **`BulkPublishService`** (FastAPI): entrada = lista de IDs (produtos/campanhas) + `user_id` + marketplaces ativos | **Parcial:** Celery + Redis; `POST …/bulk/async` enfileira; worker executa `run_bulk_for_products` / `run_publish_bulk_for_user` (BP-2). **Idempotência:** cabeçalho `Idempotency-Key` (TTL `NEXUS_IDEMPOTENCY_TTL`) + dedup por fingerprint do corpo (`NEXUS_BULK_FINGERPRINT_TTL`, p.ex. 10 min). Resposta `reused: true` quando reutiliza `task_id`. |
| BP-2 | Para cada ID: invocar geração de copy (28 variações / fluxo atual) em **paralelo controlado** (semelhante, pool/async) | **`ThreadPoolExecutor`** em `bulk_campaign_service` / `bulk_publish_service`; `NEXUS_BULK_CONCURRENCY` (defeito 3, teto 8); um `NexusOrchestrator` por thread na geração em lote. |
| BP-3 | Disparar **adaptadores** Meli, Amazon, Shopee para todos os itens com credenciais válidas | Reutilizar camada `Infrastructure` existente |
| BP-4 | Endpoint `POST /campaign/bulk` (ou `/publish/bulk`) com payload validado + idempotência | **Em produção:** bulk síncrono + **async com idempotência** (`Idempotency-Key` + fingerprint). Falta: testes de carga (BP-5). |
| BP-5 | Testes de carga mínimos (N pequeno, N=50 alvo) e limites de fila | **Parcial:** `tests/test_bulk_queue_limits.py` — teto `BULK_MAX_ITEMS` (30), teto de workers (`NEXUS_BULK_CONCURRENCY` / cap 8), rejeição Pydantic >30 IDs. Carga N=50 real: usar `pytest` + mocks ou job manual contra staging. |

### C. Sincronização de estoque e preço (self-healing)

| ID | Task | Notas |
|----|------|--------|
| SH-1 | Serviço **`MarginGuard`** (ou `arbitrage_monitor`): campanhas/publicações “ativas” + último custo conhecido | Estado em DB; evitar só “em memória” |
| SH-2 | Integração **AliExpress** (preço atual por URL/SKU) | Tratar falhas e CAPTCHA/fornecedor |
| SH-3 | Regra: se custo subir > X% (ex. 2%), recalcular preços marketplace e chamar atualização nas APIs | Configurável por tenant |
| SH-4 | Usar **Redis** para locks, dedup de jobs e cache de cotações curtas | Já existe Redis no compose |
| SH-5 | Celery beat / task agendada `check_all_campaigns` (ou equivalente) | Logs + métricas |

---

## Fase 2 — Interface “fricção zero” (Next.js + Shadcn)

| ID | Task | Notas |
|----|------|--------|
| UI-1 | **Wizard de conexão** (modal Shadcn): após login Supabase, recolher chaves Meli/Amazon/Shopee (já alinhado a `integrations`) | Guardar via API segura; não expor service role no browser |
| UI-2 | **Vitrine de oportunidades** no dashboard: cards “Encontrámos N produtos de [PECADO] com ROI estimado …” | Dados de AM-* |
| UI-3 | **DataTable** (Shadcn) com checkboxes: seleção até ~50 linhas + CTA **“Nexus Flash Publish”** | **Parcial:** inventário e lista de campanhas com checkboxes + bulk gerar/publicar e publicação em lote; falta DataTable Shadcn (ordenar/filtrar) e progresso dedicado (UI-4). |
| UI-4 | **Progress** (Shadcn) durante bulk: polling ou SSE/WebSocket ou Realtime Supabase | **Parcial:** barra indeterminada + texto no inventário e na lista de campanhas durante o pedido; percentagem real exigiria SSE ou jobs (BP-1). Realtime `activity_logs` continua a complementar no dashboard. |

---

## Fase 3 — “Pulo do gato”: imagens com IA

| ID | Task | Notas |
|----|------|--------|
| IMG-1 | Pipeline: `image_prompts` já gerados → provedor **DALL·E 3** ou API compatível | Secrets só no backend |
| IMG-2 | Armazenar URLs/objetos (Supabase Storage ou S3) ligados a `campaign_id` / `product_id` | Políticas RLS se metadados no Postgres |
| IMG-3 | UI: pré-visualização e “substituir capa do anúncio” antes do publish em lote | Opcional na Fase B |

---

## Fase 4 — Transparência: log de atividade + Realtime

**Implementação baseline no repositório:** inserção via REST com `SUPABASE_SERVICE_ROLE_KEY` em `src/Infrastructure/External/supabase_activity_log.py` (eventos após `POST /campaign/generate`, publicação síncrona, **`campaign/bulk`** e **`campaign/publish/bulk`**); front com `useNexusRealtime`, `ActivityFeed` no dashboard. JWT no FastAPI (SEC-1) fechado no escopo tenant. Falta: políticas RLS/`insert` via anon; UI de progresso em lote (UI-4).

### Base de dados (Supabase)

| ID | Task | Notas |
|----|------|--------|
| AL-1 | Criar tabela `public.activity_logs` (`id`, `user_id` → `auth.users`, `level`, `message`, `metadata` jsonb, `created_at`) | DDL proposto: [`docs/supabase/activity_logs.sql`](./supabase/activity_logs.sql) (ajustar policies de `insert`) |
| AL-2 | RLS: `select` apenas onde `auth.uid() = user_id`; inserts via **service role** ou Edge Function | Backend FastAPI com service role **não** exposto ao cliente |
| AL-3 | Habilitar **Supabase Realtime** na tabela (publicação `INSERT`) | Config no dashboard |

### Backend

| ID | Task | Notas |
|----|------|--------|
| AL-4 | Função `log_nexus_activity(user_id, message, level, metadata)` chamada em orquestrador, `MarginGuard` e `BulkPublishService` | **`campaign/bulk`** e **`campaign/publish/bulk`:** evento resumo + metadata (falhas). `MarginGuard` ainda N/A. Falhas de log não devem derrubar o fluxo principal |

### Frontend

| ID | Task | Notas |
|----|------|--------|
| AL-5 | Hook **`useNexusRealtime`** (`web/src/hooks/use-nexus-realtime.ts`): fetch inicial + canal `postgres_changes` em `activity_logs` | Filtrar por `user_id` |
| AL-6 | Componente **`ActivityFeed`** (`web/src/components/nexus/activity-feed.tsx`): ScrollArea, badges por nível/pecado (Lucide) | Dark mode coerente |
| AL-7 | Integrar **ActivityFeed** no **DashboardOverview** | Substituir ou complementar mocks |

---

## Fase 5 — Fundações de segurança e produto (paralelo às fases acima)

| ID | Task | Notas |
|----|------|--------|
| SEC-1 | Validar **JWT Supabase** no FastAPI; derivar `user_id` do token, não só do query/body | **Concluído (escopo tenant):** Bearer obrigatório com secret HS256 **ou** URL do projeto (JWKS) em listagens, bulk, by-id, **generate** (incl. `persist: false`), **publish**, `GET /tenant/summary`; `user_id` opcional mas deve coincidir com o token. **Modo dev:** sem secret nem URL do projeto, só `user_id` no body/query. **`POST /exchange/seed`:** só com `ALLOW_EXCHANGE_SEED=1` (dev). Scripts/CI em prod: Bearer. |
| SEC-2 | Completar SQL `profiles` + `integrations` no Supabase e políticas RLS | [`nexus_saas.sql`](./supabase/nexus_saas.sql) |
| SEC-3 | Dashboard: gráfico de **lucro/margem real** (quando houver dados de vendas) | **Parcial:** `GET /tenant/metrics/daily` + gráfico no dashboard (campanhas/publicações criadas por dia); lucro real continua a depender de APIs de vendas. |

---

## Ordem sugerida de execução (Cursor / equipa)

1. **SEC-1 + AL-1…AL-4** — segurança + trilha de auditoria (destrava confiança no bulk).
2. **AL-5…AL-7** — visibilidade no dashboard.
3. **BP-1…BP-5** — `BulkPublishService` + endpoint + fila.
4. **UI-3 + UI-4** — DataTable + progress + CTA.
5. **SH-1…SH-5** — `MarginGuard` + Redis.
6. **AM-1…AM-5** — auto-mining.
7. **UI-1 + UI-2** — onboarding + vitrine.
8. **IMG-1…IMG-3** — capas IA.

---

## Legenda rápida

- **AM** = Auto-mining · **BP** = Bulk publish · **SH** = Self-healing · **UI** = Interface · **IMG** = Imagens · **AL** = Activity log · **SEC** = Segurança

Última atualização: alinhamento ao plano “mãos automáticas” + referência competitiva WeDrop; código de exemplo da conversa (Gemini) deve ser **adaptado** aos módulos reais do repositório (`NexusOrchestrator`, repositórios SQLAlchemy, cliente Supabase existente).
