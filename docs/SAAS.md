# Nexus Drop — blueprint SaaS (front + Supabase + FastAPI)

Este documento alinha o repositório ao plano **multi-tenant** (vários vendedores), **RLS no Supabase**, **Next.js (App Router) + Shadcn/UI + TanStack Query**, e **FastAPI** como motor de IA/arbitragem.

## Stack implementada no `web/`

| Camada | Escolha |
|--------|---------|
| Front | Next.js 16+ (App Router), React 19 |
| UI | Tailwind + **Shadcn/UI** (base-nova), dark mode **por defeito** (`layout` com `class="dark"`) |
| Dados remotos (tenant) | **Supabase** (Postgres + Auth + RLS) — cliente browser em `src/lib/supabase/client.ts` |
| Sync com API de arbitragem | **TanStack Query** (`src/components/providers/query-provider.tsx`) |
| Proxy CORS | Rotas Next `src/app/api/nexus/[...path]/route.ts` → FastAPI |

## Estrutura de pastas (front)

```
web/src/
├── app/
│   ├── (auth)/                 # Login, registo, recuperação
│   │   ├── login/page.tsx
│   │   ├── register/page.tsx
│   │   └── forgot/page.tsx
│   ├── (dashboard)/            # Layout com sidebar (retrátil)
│   │   ├── layout.tsx
│   │   ├── dashboard/page.tsx
│   │   ├── inventory/page.tsx
│   │   ├── campaigns/page.tsx
│   │   ├── campaigns/new/page.tsx
│   │   ├── campaigns/[id]/page.tsx
│   │   └── settings/page.tsx
│   ├── api/nexus/[...path]/    # Proxy para FastAPI
│   ├── layout.tsx
│   └── page.tsx                # Landing SaaS
├── components/
│   ├── ui/                     # Shadcn
│   ├── shared/                 # AppSidebar, UserButton, DashboardShell
│   └── nexus/                  # SinSelector, MobilePreview, CampaignNew, DashboardOverview
├── hooks/                      # use-campaign-generate.ts
└── lib/
    ├── api.ts                  # URLs pública vs interna (Docker)
    └── supabase/               # client (+ server stub)
```

## Mapa de ecrãs

1. **Dashboard** — `StatsCards` (mock), **AreaChart** (Recharts), lista **RecentCampaigns** (mock).
2. **Nova campanha** (`/campaigns/new`) — formulário vazio; URL AliExpress, **Skeleton** durante `POST`, **Tabs** por cada um dos 7 pecados (`LUXURIA` … `PREGUICA`), **SinSelector**, **MobilePreview**.
3. **Campanha existente** (`/campaigns/[id]`) — leitura da campanha persistida, com copies e prompts, sem misturar com o fluxo de criação.
4. **Definições** (`/settings`) — **Integrações** (Meli / Amazon / Shopee); para **`profiles.is_platform_admin`**, separadores **Mineração** (radar / execução manual) e **Configuração** (resto dos `NEXUS_*` na base, sem expor segredos no browser). Evolução do radar com browser: [`docs/MINING_PLAYWRIGHT_PLAN.md`](./MINING_PLAYWRIGHT_PLAN.md).

## Variáveis de ambiente

### Front (`web`, `.env.local` ou Compose)

| Variável | Uso |
|----------|-----|
| `NEXT_PUBLIC_API_URL` | URL que o **browser** usa para conceito de API (ex.: `http://localhost:9000`). |
| `NEXUS_API_INTERNAL_URL` | URL que o **servidor Next** usa no Docker para o proxy (`http://api:8000`). Sem isto, o route handler pode não alcançar o FastAPI dentro da rede Compose. |
| `NEXT_PUBLIC_SUPABASE_URL` | Projeto Supabase. |
| `NEXT_PUBLIC_SUPABASE_ANON_KEY` | Chave anon (RLS aplica no Postgres). |

Ver também `.env.example` na raiz do monorepo.

## Postgres: sempre Supabase (+ Alembic)

Dev e prod: **`DATABASE_URL`** é a URI do **Postgres do Supabase**. Não há Postgres no Docker deste repositório. Tabelas de negócio (`products`, `campaigns`, …) vêm do **Alembic** (`alembic upgrade head`).

## SQL Supabase (Auth + RLS auxiliar)

Depois das migrações, cole no **SQL Editor**:

- [`docs/supabase/nexus_saas.sql`](./supabase/nexus_saas.sql)

Cria `profiles`, `integrations`, políticas RLS e trigger em `auth.users`. **Não** define `campaigns`: essa tabela é a do Alembic.

A coluna **`profiles.is_platform_admin`** (boolean, defeito `false`) indica quem pode abrir **Definições → Administração do sistema** no front e chamar os endpoints `GET/PUT /tenant/admin/*` na API. A migração Alembic **`011_system_runtime_settings`** cria a tabela `system_runtime_settings` e adiciona `is_platform_admin` se `public.profiles` já existir; em bases novas, o script `nexus_saas.sql` já inclui a coluna na `CREATE TABLE`.

### Onde defines o utilizador admin

Não há ecrã de “promover admin” no produto: defines **uma vez** no Postgres (Supabase **SQL Editor** ou `psql` com `DATABASE_URL`):

```sql
-- Por email (o utilizador tem de já ter registo / linha em profiles)
UPDATE public.profiles
SET is_platform_admin = true
WHERE email = 'teu-email@exemplo.com';

-- Ou por id (uuid de auth.users / profiles.id)
UPDATE public.profiles
SET is_platform_admin = true
WHERE id = '00000000-0000-0000-0000-000000000000'::uuid;
```

Confirmação:

```sql
SELECT id, email, is_platform_admin FROM public.profiles WHERE is_platform_admin = true;
```

Depois de iniciares sessão com esse utilizador, em **`/settings`** aparece o separador **Administração do sistema**, onde podes editar toggles e limiares operacionais (`NEXUS_*` gravados em `system_runtime_settings`). A página usa **`GET /tenant/admin/session`** (admin + lista de settings num só pedido, em paralelo com integrações) para reduzir latência. **Segredos** (chaves API, URLs de infra) continuam no `.env`; vê [`.env.example`](../.env.example) na raiz.

Para **validar a API em execução** (HTTP real, `execute-sync` com os dados que o servidor devolve, incluindo Playwright quando `NEXUS_MARKETPLACE_SPY_MODE=playwright`): com a API de pé, corre **`make test-mining-live`** (por defeito gera JWT com `NEXUS_LIVE_MINT_JWT=1` a partir de `DATABASE_URL` + `SUPABASE_JWT_SECRET` + admin em `profiles`) ou vê `python scripts/test_mining_live.py --help` e `.env.example`.

**Checklist “tudo a funcionar” (mineração):** (1) `alembic upgrade head` e `profiles.is_platform_admin` para a tua conta; (2) imagem Docker com Chromium (`playwright install` já no Dockerfile); (3) `NEXUS_MARKETPLACE_SPY_MODE=playwright` na UI admin ou env; (4) **Shopee** costuma devolver **0 candidatos** a partir de IP de datacenter — podes usar **`ENABLE_PROXY=true`** + **`CUSTOM_PROXIES`** (lista `http://user:pass@host:port`, só no `.env` local, nunca no `.env.example`); (5) **Gravar vitrine:** em **Definições → Mineração → Executar agora** (e o radar no beat/worker) os produtos entram na **vitrine pública** (`products.user_id` NULL), visível a todos os utilizadores para escolher e gerar campanhas. Modo legado num só tenant: `NEXUS_MINING_PRIVATE_ASSIGN_ONLY=true` + `NEXUS_MINING_ASSIGN_USER_ID`; testes: `NEXUS_MINING_STUB_*`.

### `system_runtime_settings` sem linhas — é normal

A tabela **pode ficar vazia para sempre** se nunca gravares pela UI: a API e os workers usam a mesma ordem de precedência — **valor na linha da tabela** (se existir) → **variável no `.env`** com o mesmo nome → **defeito no código**. O painel de admin mostra sempre o valor *efectivo* e a origem (`default`, `environment` ou `database`).

Só aparecem linhas depois de **Guardar tudo** (ou de um `INSERT` manual). Para confirmar que a tabela existe:

```sql
SELECT * FROM public.system_runtime_settings LIMIT 5;
```

Se o `SELECT` der erro “relation does not exist”, corre **`alembic upgrade head`** no ambiente que usa essa `DATABASE_URL`.

## Roadmap de automação (produto)

Plano phased para **descoberta automática**, **publicação em lote**, **sincronização de preço (self-healing)**, onboarding, imagens via IA e **feed de atividade em tempo real**: ver [**`docs/ROADMAP_AUTOMATION.md`**](./ROADMAP_AUTOMATION.md) (tasks com IDs `AM-*`, `BP-*`, `SH-*`, etc.).

## Próximos passos (backend / produto)

1. **Supabase Auth no front** — fluxo email/password ou OAuth; trocar botões desativados em `(auth)/*` por `signIn` / `signUp`.
2. **`@supabase/ssr`** — sessão em cookies para Server Components e route handlers seguros.
3. **Ownership no FastAPI** — com **`SUPABASE_JWT_SECRET`**, rotas sensíveis exigem **Bearer** e alinham `user_id` ao `sub` do token: listagens (`/campaign/list`, `/product/list`, …), **`/campaign/by-id`**, **`POST /campaign/generate`** (se `persist` ou `user_id` no body), **`POST /campaign/publish`** (se `user_id` no body), **`POST /campaign/bulk`**. Sem secret, mantém-se o modo dev só com `user_id` na query/body.
4. Cliente **`supabase-py`** ou REST só onde precisar de service role (evitar expor no browser).
5. **Automação ponta a ponta** — `BulkPublishService`, workers Celery, `MarginGuard`, vitrine de oportunidades e `activity_logs` + Realtime: ver roadmap acima.

## Referência dos 7 pecados (domínio)

Espelhados em `web/src/components/nexus/sins.ts` e no Python `EmotionalSins.GATILHOS` em `frameworks.py`.

## Comando útil

```bash
cd web && npm run dev
# ou, com API + proxy Docker:
# make dev  (define NEXUS_API_INTERNAL_URL no serviço web)
```

Chamadas à API a partir do browser devem preferir **`/api/nexus/...`** para evitar CORS; o hook `useCampaignGenerate` já usa `/api/nexus/campaign/generate`.
