# Nexus Drop - Sistema de Arbitragem Global

Sistema de dropshipping automatizado focado em geração de desejo inconsciente e conversão por impulso no celular (93% mobile).

## 🏗️ Arquitetura

- **Domain**: Entidades de negócio e frameworks de marketing (10 passos + 7 pecados)
- **Application**: Casos de uso e orquestração de IA
- **Infrastructure**: APIs, marketplaces, persistência e cache

## 🚀 Setup Rápido

### 1. Configurar Ambiente

```bash
# Copiar arquivo de ambiente
cp .env.example .env

# Editar com suas chaves
nano .env
```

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

**Serviços disponíveis:**

- **API Principal**: http://localhost:9000
- **API Dev**: http://localhost:9001
- **Documentação**: http://localhost:9000/docs
- **Adminer (DB)**: http://localhost:9080
- **Redis Commander**: http://localhost:9081

## 📊 Endpoints da API

### Gerar Campanha

```bash
curl -X POST http://localhost:9000/campaign/generate \
  -H "Content-Type: application/json" \
  -d '{
    "name": "Smartwatch Premium",
    "cost_usd": 25.50,
    "aliexpress_url": "https://example.com/item/12345",
    "target_markets": ["MELI", "AMAZON_USA"]
  }'
```

### Framework de Marketing

```bash
# Ver passos e gatilhos
curl http://localhost:9000/framework/steps
```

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

### 7 Pecados Capitais

- **LUXURIA**: Estética, prazer visual e sensorial
- **INVEJA**: Status social e exclusividade
- **SOBERBA**: Pertencer a uma elite, superioridade
- **AVAREZA**: Ganho rápido, economia de elite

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

### Variáveis de Ambiente Obrigatórias

```bash
# Core
GEMINI_API_KEY=your_gemini_key
DATABASE_URL=postgresql://user:pass@localhost:5432/nexus_global
REDIS_URL=redis://localhost:6379/0

# Mercado Livre
MELI_CLIENT_ID=your_meli_client_id
MELI_CLIENT_SECRET=your_meli_client_secret
MELI_ACCESS_TOKEN=your_meli_access_token

# Amazon
AMAZON_REFRESH_TOKEN=your_refresh_token
AMAZON_LWA_APP_ID=your_lwa_app_id
AMAZON_LWA_CLIENT_SECRET=your_lwa_secret

# Shopee
SHOPEE_PARTNER_ID=your_partner_id
SHOPEE_PARTNER_KEY=your_partner_key
```

## 📈 Métricas e Monitoramento

### KPIs Rastreados

- **Views**: Visualizações dos anúncios
- **Clicks**: Cliques nos produtos
- **Conversions**: Vendas realizadas
- **Revenue**: Faturamento total
- **CTR**: Taxa de cliques
- **Conversion Rate**: Taxa de conversão

### Dashboard

Acesse `http://localhost:8000/docs` para Swagger UI com todos os endpoints.

## 🔄 Fluxo de Trabalho

1. **Input**: URL do produto + custo
2. **IA**: Gera copies e prompts de imagem
3. **Cálculo**: Define preços por marketplace
4. **Publicação**: Posta automaticamente
5. **Monitoramento**: Rastreia métricas
6. **Otimização**: Ajusta estratégias baseadas em performance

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
make dev-tools        # Com Adminer/Redis-Commander
make test             # Rodar testes
make lint             # Linting do código
make format           # Formatar código

# Produção
make prod             # Iniciar produção
make build            # Buildar imagens
make deploy           # Deploy completo

# Banco de dados
make migrate          # Rodar migrations
make migration        # Criar nova migration
make db-shell         # Acessar PostgreSQL

# Utilitários
make logs             # Ver logs
make shell            # Shell do container
make health           # Health check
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
