# Plano: mineração com browser (Playwright) + LLM local (Ollama)

Autoridade para agentes sobre a evolução do radar **AM-3** e da fonte **AM-2** além do `httpx` actual (`src/Application/Services/marketplace_spy/http_spies.py`). O código ainda não inclui Playwright; este ficheiro define o alvo.

## Por que Playwright (e não Selenium)

- **Async / concorrência:** Playwright tem API async-first; adequado a workers com várias capturas em fila sem bloquear de forma grosseira. Selenium é mais síncrono por defeito.
- **SPAs e anti-bot:** Contextos de browser, viewport e rede ajudam onde `httpx` vê 403 ou HTML vazio (ex.: Shopee).
- **Isolamento:** Um `BrowserContext` por tarefa — cookies e sessão separados; um bloqueio não contamina o sistema inteiro.

**Regra:** o processo **FastAPI / uvicorn não deve** correr Playwright por pedido HTTP (timeouts, RAM). O sítio certo é **Celery worker**.

## Estado actual no repositório

- **AM-3:** `httpx` + JSON/HTML estático.
- **AM-2:** stub AliExpress.
- **AL-4:** `log_nexus_activity` em vários fluxos; ainda sem eventos tipo "robô a navegar na Shopee".

## Fluxo técnico alvo

### 1. Worker de captura (AM-3)

- Tarefa Celery (ou ramo de `run_marketplace_spy_tick` quando flag `NEXUS_SPY_PLAYWRIGHT_ENABLED` ou similar estiver ligada).
- Playwright **só na imagem/container do worker**.
- Abrir páginas de mais vendidos / tendência por marketplace BR (URLs configuráveis).
- Esperar estabilidade (load state / rede, com timeouts seguros).
- Extrair texto limpo ou HTML reduzido da zona útil.

### 2. Processamento com Ollama (local)

- Enviar texto ao Ollama (`http://ollama:11434` ou host configurável).
- Resposta estruturada (Pydantic): título, URL ou SKU, sinais alinhados aos 7 pecados e ao motor cognitivo existente.
- Limites de tokens e timeout obrigatórios.

### 3. Busca de fonte (AM-2)

- Segunda fase Playwright no AliExpress (ou agregador): pesquisa, ordenação, heurística de margem.
- Persistir `products` / `opportunities` com `source` e metadados.

## Docker

- Dependência `playwright` apenas no **Dockerfile do worker**.
- `playwright install` de Chromium (ou browser mínimo) no build.
- API permanece sem browsers.

## Transparência (extensão AL-4)

- Logs via `log_nexus_activity`: início de navegação por canal, fim de extração, falhas (sem HTML completo).
- O `ActivityFeed` já consome `activity_logs`; basta emitir eventos com mensagens claras.

## Testes

- CI default: sem Playwright.
- E2E opcionais, marcados e desligados em `make test-local`.

## Referências de código

- `src/Application/Services/marketplace_spy/service.py`
- `src/Application/Services/marketplace_spy/http_spies.py`
- `src/Application/Services/mining_persist.py`
- `src/Infrastructure/External/supabase_activity_log.py`

Manter `NEXUS_MARKETPLACE_SPY_MODE=stub` e o path httpx como fallback quando Playwright estiver desligado ou a falhar.
