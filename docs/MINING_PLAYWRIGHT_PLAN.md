# Plano: mineração com browser (Playwright) + LLM local (Ollama)

Autoridade para agentes sobre a evolução do radar **AM-3** e da fonte **AM-2**. A coleta AM-3 usa **Playwright** (`playwright_spies.py`) e parsers em `mining_page_parse.py`; este ficheiro cobre a fase seguinte (Ollama, transparência AL-4, Docker fino).

## Por que Playwright (e não Selenium)

- **Async / concorrência:** Playwright tem API async-first; adequado a workers com várias capturas em fila sem bloquear de forma grosseira. Selenium é mais síncrono por defeito.
- **SPAs e anti-bot:** Contextos de browser, viewport e rede ajudam onde `httpx` vê 403 ou HTML vazio (ex.: Shopee).
- **Isolamento:** Um `BrowserContext` por tarefa — cookies e sessão separados; um bloqueio não contamina o sistema inteiro.

**Regra:** o processo **FastAPI / uvicorn não deve** correr Playwright por pedido HTTP (timeouts, RAM). O sítio certo é **Celery worker**.

## Estado actual no repositório

- **AM-3:** Playwright (Chromium) + HTML/JSON parseado nos 4 canais BR.
- **AM-2:** stub AliExpress.
- **AL-4:** `log_nexus_activity` em vários fluxos; ainda sem eventos tipo "robô a navegar na Shopee".

## Fluxo técnico alvo

### 1. Worker de captura (AM-3)

- `run_marketplace_spy_tick` com `NEXUS_MARKETPLACE_SPY_MODE` ≠ `stub` usa Playwright (ver `playwright_spies.py`).
- Playwright na imagem **worker** (e na API se usares `execute-sync` ou tick in-process).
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

- `playwright` em `requirements.txt`; imagens **bookworm** + dependências APT explícitas para Chromium e `playwright install chromium` (evita `install --with-deps`, que em Debian recente cai em pacotes Ubuntu inexistentes). API e worker partilham imagem em compose prod.
- Para reduzir superfície, podes no futuro separar imagem só-worker com browser.

## Transparência (extensão AL-4)

- Logs via `log_nexus_activity`: início de navegação por canal, fim de extração, falhas (sem HTML completo).
- O `ActivityFeed` já consome `activity_logs`; basta emitir eventos com mensagens claras.

## Testes

- CI default: sem Playwright.
- E2E opcionais, marcados e desligados em `make test-local`.

## Referências de código

- `src/Application/Services/marketplace_spy/service.py`
- `src/Application/Services/marketplace_spy/playwright_spies.py`
- `src/Application/Services/marketplace_spy/mining_page_parse.py`
- `src/Application/Services/mining_persist.py`
- `src/Infrastructure/External/supabase_activity_log.py`

Manter `NEXUS_MARKETPLACE_SPY_MODE=stub` em CI; em produção usar `playwright` (por defeito nas runtime settings) quando quiseres coleta real.
