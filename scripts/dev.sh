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

WEB_URL="${NEXUS_BANNER_WEB_URL:-http://localhost:3001}"
API_PORT="${API_HOST_PORT:-9000}"
API_URL="${NEXUS_BANNER_API_URL:-http://localhost:${API_PORT}}"

echo "🚀 Starting Nexus Drop Development Environment..."

if [ ! -f .env ]; then
  echo "⚠️  .env file not found. Creating from template..."
  cp .env.example .env
  echo "✅ Please edit .env file with your API keys"
fi

echo "🐳 Starting development containers..."
"${DC[@]}" -f docker-compose.yml -f docker-compose.dev.yml up --build -d

echo ""
echo "✅ Serviços iniciados em modo desenvolvimento"
echo "Web: ${WEB_URL}"
echo "API: ${API_URL}"
echo ""
echo "📊 Documentação: ${API_URL}/docs"
echo "🔍 Health Check: ${API_URL}/health"
echo "🛠️  Adminer (DB): http://localhost:9080  (compose --profile tools)"
echo "🔴 Redis Commander: http://localhost:9081  (compose --profile tools)"
echo ""
echo "Logs: ${DC[*]} -f docker-compose.yml -f docker-compose.dev.yml logs -f api"
