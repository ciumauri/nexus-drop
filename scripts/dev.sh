#!/usr/bin/env bash
set -euo pipefail

if docker compose version &>/dev/null; then
  DC=(docker compose)
elif command -v docker-compose &>/dev/null; then
  DC=(docker-compose)
else
  echo "Instale Docker Compose (docker compose ou docker-compose)."
  exit 1
fi

if [ -f .env ]; then
  set -a
  # shellcheck source=/dev/null
  source .env
  set +a
fi

WEB_PORT="${WEB_HOST_PORT:-3010}"
API_PORT="${API_HOST_PORT:-9000}"
WEB_URL="${NEXUS_BANNER_WEB_URL:-http://localhost:${WEB_PORT}}"
API_URL="${NEXUS_BANNER_API_URL:-http://localhost:${API_PORT}}"

echo "🚀 Starting Nexus Drop Development Environment (stack em Docker: API, web, Redis, worker, beat)…"

if [ ! -f .env ]; then
  echo "⚠️  .env file not found. Creating from template..."
  cp .env.example .env
  echo "✅ Please edit .env file with your API keys"
fi

echo "🐳 Starting development containers..."
"${DC[@]}" -f docker-compose.yml -f docker-compose.dev.yml up --build -d

echo ""
echo "✅ Serviços iniciados em modo desenvolvimento"
echo "Web (Next): ${WEB_URL}"
echo "API: ${API_URL}"
echo "API secundária (opcional, perfil dev — segunda instância): http://localhost:9001"
echo ""
echo "📊 Documentação: ${API_URL}/docs"
echo "🔍 Health Check: ${API_URL}/health"
echo "🗄️  Postgres: Supabase — runtime pooler transação 6543; migrações: DATABASE_DIRECT_URL (pooler sessão 5432 ou direct se IPv6 OK)"
echo "🔴 Redis Commander: http://localhost:9081  (idem)"
echo ""
echo "⚙️  Celery: worker + beat (SH-1 horário; AM-3 radar 4 marketplaces BR de hora em hora HTTP; AM-2 diário). Vitrine minerada: pública por defeito (UI admin / Configuração)."
echo "   Logs: ${DC[*]} -f docker-compose.yml -f docker-compose.dev.yml logs -f worker beat"
echo "   Sem Docker: make worker-local; beat requer Redis + celery beat no host."
echo "📜 Logs API:  ${DC[*]} -f docker-compose.yml -f docker-compose.dev.yml logs -f api"
echo "📜 Logs Web:  ${DC[*]} -f docker-compose.yml -f docker-compose.dev.yml logs -f web"
