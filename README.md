# Nexus Drop - Sistema de Arbitragem Global

Sistema de dropshipping automatizado focado em geração de desejo inconsciente e conversão por impulso no celular (93% mobile).

## 🏗️ Arquitetura

- **Domain**: Entidades de negócio e frameworks de marketing (10 passos de impulso + 7 gatilhos emocionais em `EmotionalSins`)
- **Application**: Casos de uso e orquestração de IA
- **Infrastructure**: APIs, marketplaces, persistência e cache
- **IA (copy)**: [Pydantic AI](https://ai.pydantic.dev/) com saída estruturada (`MobileCopyOutput`), provedores **Google Gemini** (AI Studio) e **Groq**, instruções dinâmicas por pecado via `CopyGenDeps`
- **IA (decisão)**: agente **Arbitragem Cognitiva** (`CognitiveArbitrageSelector`) classifica o SKU num dos 7 pecados, define `temperatura_copy` e alimenta a ordem de geração; decisão persistida em `campaigns.cognitive_selection`

### Frontend SaaS (`web/`)

- **Next.js** (App Router) + **Tailwind** + **Shadcn/UI** + **TanStack Query**; **dark mode** por defeito.
- Rotas agrupadas: `(auth)` (login, registo, recuperação), `(dashboard)` com **sidebar** retrátil (Dashboard, Meus produtos, Campanhas, Integrações).
- Campanhas: **`/campaigns/new`** cria nova campanha; **`/campaigns/[id]`** abre campanha existente.
- **Proxy** `/api/nexus/*` → FastAPI (evita CORS); no Docker definir `NEXUS_API_INTERNAL_URL=http://api:8000`.
- **Supabase** (Auth + Postgres + RLS): SQL em [`docs/supabase/nexus_saas.sql`](docs/supabase/nexus_saas.sql) e blueprint em [**`docs/SAAS.md`**](docs/SAAS.md) (inclui **admin da plataforma** e painel de configuração operacional).
- **Roadmap** (auto-mining, bulk publish, self-healing, feed Realtime): [**`docs/ROADMAP_AUTOMATION.md`**](docs/ROADMAP_AUTOMATION.md).

## 🚀 Setup Rápido

### 1. Configurar Ambiente

```bash
# Copiar arquivo de ambiente
cp .env.example .env

# Editar com suas chaves
nano .env
```

### Administrador da plataforma (primeira vez)

Quem pode ver **Definições → Administração do sistema** (`/settings`) e alterar toggles `NEXUS_*` na base é quem tem **`profiles.is_platform_admin = true`** no Supabase. Não se define no `.env`: corre no **SQL Editor** (ou `psql`), depois de existir o utilizador e a linha em `profiles` (registo + trigger `handle_new_user`):

```sql
UPDATE public.profiles SET is_platform_admin = true WHERE email = 'teu@email.com';
```

Detalhes e lista de chaves editáveis: [**`docs/SAAS.md`**](docs/SAAS.md) (secção sobre `is_platform_admin` e `system_runtime_settings`). Migração: `alembic upgrade head` (revisão `011_system_runtime_settings`).

### 2. Escolher o Ambiente

#### Desenvolvimento (com hot reload)

```bash
# Usar Makefile (recomendado)
make dev

# Parar ambiente de desenvolvimento
make dev-down

# Ou manualmente
./scripts/dev.sh

# Com ferramentas de desenvolvimento
make dev-tools
```

#### Produção

```bash
# Usar Makefile (recomendado)
make prod

# Ou manualmente
./scripts/prod.sh

# Com monitoramento
make prod-monitoring

# Com nginx reverse proxy
make prod-nginx
```

### 3. Verificar Status

```bash
# Health check
curl http://localhost:9000/health

# Ver logs
make logs

# Status dos serviços
make status
```

**Serviços (porta padrão da API no host: 9000; altere com `API_HOST_PORT` no `.env` se necessário):**

- **API principal** (`make dev` / `docker compose … up`): http://localhost:9000
- **Documentação (Swagger)**: http://localhost:9000/docs
- **Segunda instância da API** (porta 8001 *dentro* do container, 9001 no host): exige perfil `dev` — `docker compose -f docker-compose.yml -f docker-compose.dev.yml --profile dev up`
- **App Next.js (dev, Compose)**: http://localhost:3010 por padrão (`WEB_HOST_PORT`; 3001 costuma estar ocupada por outros serviços)
- **Redis Commander**: com perfil `tools` — `make dev-tools` ou `--profile tools` (9081). Postgres: **SQL Editor do Supabase**.

**Redis no host:** o compose publica Redis em **6380** por padrão (`REDIS_HOST_PORT`) para evitar conflito com Redis local na 6379. Dentro da rede Docker a API usa `redis://redis:6379/0`.

**Healthchecks (compose base / prod):** Redis (`redis-cli ping`), API (`GET /health` via curl no container), worker Celery (`celery inspect ping`). A API e o worker esperam Redis **healthy** antes de arrancar.

**Celery (filas):** o `docker-compose.yml` inclui o serviço **`worker`** (além de `api` e `redis`). Broker e backend de resultados = `REDIS_URL`. Tarefas: geração em lote (`nexus.campaign_bulk`) e publicação em lote (`nexus.publish_bulk`). A API expõe `POST /campaign/bulk/async` e `POST /campaign/publish/bulk/async` (**202** + `task_id`) e `GET /tasks/{task_id}` (estado `PENDING` / `STARTED` / `SUCCESS` / `FAILURE`). Sem Redis ou sem worker, esses endpoints devolvem **503** e o front faz fallback para os endpoints síncronos. **`GET /health`** inclui `redis_ping` e `celery_broker` (`reachable` / `unreachable` / `missing`). Worker fora do Docker: `make worker-local` (alinhado com `REDIS_URL`, p.ex. `redis://localhost:6380/0` se usar o Redis do compose). Dentro de cada bulk, itens processam em paralelo até `NEXUS_BULK_CONCURRENCY` (defeito 3, máx. 8; `1` = sequencial). Nos endpoints `…/bulk/async`, envie **`Idempotency-Key`** (alfanumérico, `-`, `_`, ≤128) para reutilizar o mesmo `task_id` em reenvios; sem cabeçalho, o mesmo corpo deduplica durante `NEXUS_BULK_FINGERPRINT_TTL` (defeito 10 min). A resposta **202** pode incluir **`reused: true`**. Worker: **prefetch 1** (defeito), **acks late** e **reject on worker lost** — adequado a tarefas longas; `CELERY_WORKER_PREFETCH_MULTIPLIER` no `.env` se precisares de mais pré-busca. Tarefas têm **limites de tempo** (defeito: geração em lote ~1 h soft / 65 min hard; publicação em lote ~20 min / 25 min), configuráveis com `NEXUS_CELERY_*` no `.env.example`.

## 📊 Endpoints da API

### Gerar Campanha

```bash
curl -X POST http://localhost:9000/campaign/generate \
  -H "Content-Type: application/json" \
  -d '{
    "name": "Smartwatch Premium",
    "cost_usd": 25.50,
    "aliexpress_url": "https://example.com/item/12345",
    "aliexpress_description": "Texto da página (opcional; melhora o agente de arbitragem cognitiva).",
    "target_markets": ["MELI", "AMAZON_USA"],
    "persist": true,
    "user_id": "uuid-do-supabase-auth-user"
  }'
```

Com **validação JWT ativa** na API (`SUPABASE_JWT_SECRET` e/ou URL do projeto para JWKS), **`Authorization: Bearer <access_token>` é obrigatório** em `POST /campaign/generate`, **incluindo** pedidos só de pré-visualização com `"persist": false` (evita abuso não autenticado do motor de IA).

### Gerar em lote (vários produtos já persistidos)

Até 30 `product_ids` por pedido. Gera **uma campanha nova** por produto (reutiliza a linha em `products`).  
Se **`SUPABASE_JWT_SECRET`** estiver definido na API, envie o access token do Supabase:

```bash
curl -X POST http://localhost:9000/campaign/bulk \
  -H "Content-Type: application/json" \
  -H "Authorization: Bearer SEU_ACCESS_TOKEN_SUPABASE" \
  -d '{"product_ids":[1,2,3],"target_markets":["MELI"],"publish":false}'
```

Sem JWT no servidor (só desenvolvimento): inclua `"user_id":"uuid-do-supabase-auth-user"` no JSON.

### Publicar em lote (campanhas já persistidas)

Até 30 `campaign_ids` por pedido. Reutiliza `copies` e produto ligado; requer adaptadores (ex. Meli) configurados na API.

```bash
curl -X POST http://localhost:9000/campaign/publish/bulk \
  -H "Content-Type: application/json" \
  -H "Authorization: Bearer SEU_ACCESS_TOKEN_SUPABASE" \
  -d '{"campaign_ids":[10,11],"target_markets":["MELI"]}'
```

### Listar / carregar campanhas e produtos (por utilizador)

Com validação JWT ativa — **`SUPABASE_JWT_SECRET`** (HS256) e/ou **`SUPABASE_URL`** / **`NEXT_PUBLIC_SUPABASE_URL`** (JWKS com JWT Signing Keys) — envie **`Authorization: Bearer <access_token>`**. O query **`user_id`** é opcional mas, se enviado, deve coincidir com o `sub` do token.

```bash
# Resumo do tenant (contagens campanhas / produtos / publicações)
curl -H "Authorization: Bearer SEU_ACCESS_TOKEN" \
  "http://localhost:9000/tenant/summary?user_id=UUID"

# Série diária (campanhas e publicações criadas por dia; days=1..90, defeito 14)
curl -H "Authorization: Bearer SEU_ACCESS_TOKEN" \
  "http://localhost:9000/tenant/metrics/daily?user_id=UUID&days=14"

# Campanhas do utilizador
curl -H "Authorization: Bearer SEU_ACCESS_TOKEN" \
  "http://localhost:9000/campaign/list?user_id=UUID&limit=50"

# Campanha específica (evita conflito com /campaign/list)
curl -H "Authorization: Bearer SEU_ACCESS_TOKEN" \
  "http://localhost:9000/campaign/by-id/123?user_id=UUID"

# Produtos do utilizador
curl -H "Authorization: Bearer SEU_ACCESS_TOKEN" \
  "http://localhost:9000/product/list?user_id=UUID&limit=100"

# Publicações do utilizador
curl -H "Authorization: Bearer SEU_ACCESS_TOKEN" \
  "http://localhost:9000/publication/list?user_id=UUID&limit=100"
```

### Framework de Marketing

```bash
# Ver passos e gatilhos
curl http://localhost:9000/framework/steps
```

### Outros endpoints úteis

```bash
curl http://localhost:9000/
curl http://localhost:9000/marketplaces/status
curl http://localhost:9000/ai/status
```

`POST /exchange/seed` só é aceite com **`ALLOW_EXCHANGE_SEED=1`** (ou `true`/`yes`) na API; caso contrário devolve **403**.

## 🎯 Estratégia de Conversão

### 10 Passos de Impulso

1. **TARGET_IDENTITY** - Desejo de ser/parecer
2. **SCROLL_STOPPER** - Quebra de padrão visual
3. **PAIN_REVEAL** - Amplificação da falta
4. **TRUST_BUILDER** - Autoridade instantânea
5. **DREAM_PROJECTION** - Estilo de vida Nexus
6. **UNIQUE_MECHANISM** - Por que este Nexus é diferente
7. **AUTHORITY_CHECK** - Prova social de elite
8. **ANCHOR_EFFECT** - Valor percebido vs Preço
9. **IRON_GUARANTEE** - Risco zero
10. **PULSE_CLOSE** - Escassez e gatilho de impulso

### Gatilhos emocionais (`EmotionalSins`)

Sete pecados geram cópias e prompts (até 28 textos: 7 gatilhos × passos 1, 3, 6 e 10). O orquestrador prioriza gatilhos por heurística no nome/URL (ex.: automação → **PREGUICA**, segurança → **IRA**, kits/comida → **GULA**).

- **LUXURIA**, **INVEJA**, **SOBERBA**, **AVAREZA**, **IRA**, **GULA**, **PREGUICA** — ver descrições em `src/Domain/Marketing/frameworks.py`

## 🏪 Marketplaces Suportados

### Mercado Livre Brasil

- ✅ Listagem automática de produtos
- ✅ Cálculo de preço com taxas ML
- ✅ Otimização de título e descrição

### Amazon (EUA/Europa)

- ✅ SP-API integration
- ✅ Feed system para produtos/preços
- ✅ Multi-marketplace support

### Shopee Brasil

- ✅ Open Platform API
- ✅ Upload de imagens
- ✅ Gestão de estoque

## 💡 Exemplo de Uso

### Input:

```json
{
  "name": "Smartwatch Premium",
  "cost_usd": 25.5,
  "aliexpress_url": "https://aliexpress.com/item/12345"
}
```

### Output:

```json
{
  "product": {
    "name": "Smartwatch Premium",
    "cost_usd": 25.5,
    "prices": {
      "USD": 67.5,
      "BRL": 349.9,
      "EUR": 62.3
    }
  },
  "copies": {
    "INVEJA_6": {
      "headline_mobile": "Acesso Exclusivo",
      "body_text": "Enquanto eles seguem as regras...",
      "cta_text": "Garantir Agora"
    }
  },
  "image_prompts": {
    "INVEJA": "Cinematic low-light luxury watch..."
  },
  "strategy": {
    "framework": "ImpulseFramework",
    "target_mobile": true,
    "emotional_triggers": ["LUXURIA", "INVEJA", "SOBERBA", "AVAREZA"]
  }
}
```

## 🔧 Configuração de APIs

Copie `.env.example` para `.env` e preencha. Nomes das variáveis seguem o que `src/main.py` e o Docker Compose esperam.

### Obrigatório para gerar campanha com IA

- **`GEMINI_API_KEY`**: sem ela, a geração de campanha falha em runtime.

### Core (banco e cache)

- **`DATABASE_URL`**: **obrigatória** — connection string do **Postgres do Supabase** (dev e prod). O Compose repassa ao container `api`. Não há serviço Postgres neste repositório.
- **`REDIS_URL`**: local `localhost` na API no host; dentro do Compose use `redis://redis:6379/0` (já definido no YAML).
- Opcional: **`GROQ_API_KEY`** — segundo provedor de IA no `AdGeneratorService`.

### Marketplaces (ativam adaptadores quando preenchidos)

- **Mercado Livre**: `MELI_CLIENT_ID`, `MELI_CLIENT_SECRET`, `MELI_ACCESS_TOKEN`
- **Amazon**: `AMAZON_REFRESH_TOKEN`, `AMAZON_LWA_APP_ID`, `AMAZON_LWA_CLIENT_SECRET`; para SP-API com STS, também `AMAZON_AWS_ACCESS_KEY`, `AMAZON_AWS_SECRET_KEY`, `AMAZON_ROLE_ARN`
- **Shopee**: `SHOPEE_PARTNER_ID`, `SHOPEE_PARTNER_KEY`

### Docker Compose (opcional)

- **`API_HOST_PORT`**, **`WEB_HOST_PORT`**, **`REDIS_HOST_PORT`**, **`NEXT_PUBLIC_API_URL`**: portas e URL pública da API. `NEXUS_BANNER_*` são opcionais (defecto derivado destas). URL do projeto Supabase: só **`NEXT_PUBLIC_SUPABASE_URL`** (o Compose repete para a API como `SUPABASE_URL`). Detalhe em `.env.example`.

Persistência: **SQLAlchemy + Alembic** com `DATABASE_URL` (Supabase recomendado). Rode `alembic upgrade head` antes da API em ambiente novo.

## 📈 Métricas e documentação da API

KPIs agregados (views, cliques, conversões, receita, CTR etc.) estão na **visão de produto**; **ainda não há endpoints ou dashboard** no repositório para esse monitoramento.

Para explorar a API em desenvolvimento, use o Swagger na mesma porta publicada da API, por exemplo **http://localhost:9000/docs** (ou a porta definida em `API_HOST_PORT`).

## 🔄 Fluxo de trabalho

1. **Input**: URL, custo e descrição opcional (`POST /campaign/generate`)
2. **IA decisão**: agente classifica o pecado primário e `temperatura_copy`; em seguida gera cópias e prompts
3. **Cálculo**: Preços em USD / BRL / EUR (câmbio com cache em Redis quando `REDIS_URL` está acessível)
4. **Publicação**: `POST /campaign/publish` com adaptadores configurados
5. **Monitoramento / otimização**: planejados na estratégia de produto; **não implementados** neste repositório

## 🛠️ Desenvolvimento

### Estrutura de Pastas

```
nexus-drop/
├── src/
│   ├── Domain/           # Regras de negócio
│   ├── Application/      # Casos de uso
│   └── Infrastructure/   # APIs e persistência
├── alembic/             # Migrations
├── docker/              # Config Docker produção
├── scripts/             # Scripts utilitários
└── Makefile            # Comandos automatizados
```

### Comandos Úteis (Makefile)

```bash
# Desenvolvimento
make dev              # Iniciar ambiente dev
make dev-down          # Parar ambiente dev
make dev-tools        # Com Redis-Commander (+ tools)
make test             # Rodar testes (no container)
make test-local       # Rodar pytest na máquina: pytest tests/
make test-bulk        # Limites bulk/fila + fingerprints (BP-5)
make test-integration # Carrega .env; Redis + idempotência + GET /health
make lint             # Linting do código
make format           # Formatar código

# Produção
make prod             # Iniciar produção
make build            # Buildar imagens
make deploy           # Deploy completo

# Banco de dados
make migrate          # Rodar migrations
make migration        # Criar nova migration
make db-shell         # Lembrete: Supabase SQL Editor / psql $$DATABASE_URL

# Utilitários
make logs             # Ver logs
make shell            # Shell do container
make health           # Health check (curl /health; vê redis_ping / celery_broker)
make worker-local     # Celery no host (REDIS_URL no .env)
make clean            # Limpar containers
make status           # Status dos serviços
```

### Perfis Docker

```bash
# Apenas API com hot reload
docker-compose -f docker-compose.yml -f docker-compose.dev.yml up api

# Com worker assíncrono
docker-compose -f docker-compose.yml -f docker-compose.dev.yml --profile worker up

# Com ferramentas de debug
docker-compose -f docker-compose.yml -f docker-compose.dev.yml --profile tools up

# Produção com monitoramento
docker-compose -f docker-compose.yml -f docker-compose.prod.yml --profile monitoring up

# Produção com nginx
docker-compose -f docker-compose.yml -f docker-compose.prod.yml --profile nginx up
```

## 📝 Licença

Este projeto é proprietário e confidencial. Todos os direitos reservados.

---

**Nexus Drop** - Arbitragem Global por Impulso 🚀
