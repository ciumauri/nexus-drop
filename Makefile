.PHONY: help dev dev-down dev-tools dev-worker worker-local prod build clean test test-local test-bulk test-stress test-integration test-mining-live force-mining-tick ci logs health

# Default target
help:
	@echo "Nexus Drop - Sistema de Arbitragem Global"
	@echo ""
	@echo "Development Commands:"
	@echo "  dev        - Start development environment"
	@echo "  dev-down   - Stop development environment"
	@echo "  dev-worker - Dev compose com perfil worker (Celery isolado)"
	@echo "  worker-local - Celery no host (REDIS_URL no .env; ex. localhost:6380)"
	@echo "  dev-tools  - Start dev with tools (redis-commander)"
	@echo "  test       - Run tests (API em Docker dev)"
	@echo "  ci         - Gate local: pytest (sem integração) + tsc no web"
	@echo "  test-bulk  - Limites bulk / fila (BP-5, pytest local)"
	@echo "  test-integration - Redis + idempotência + /health (carrega .env se existir)"
	@echo "  test-mining-live - HTTP real: mineração admin (NEXUS_LIVE_*; API tem de estar a correr)"
	@echo "  force-mining-tick - Um tick AM-3 local (python; --playwright força browser mesmo com stub na DB)"
	@echo "  lint       - Run code linting"
	@echo "  format     - Format code with black"
	@echo ""
	@echo "Production Commands:"
	@echo "  prod       - Start production environment"
	@echo "  build      - Build production images"
	@echo "  deploy     - Deploy to production"
	@echo ""
	@echo "Utility Commands:"
	@echo "  logs       - Show logs"
	@echo "  health     - Health check"
	@echo "  clean      - Clean containers and volumes"
	@echo "  shell      - Access API shell"
	@echo "  db-shell   - Dica: SQL Editor no Supabase (ou psql com DATABASE_URL)"

# Development
dev:
	@echo "🚀 Starting development environment..."
	./scripts/dev.sh

dev-tools:
	@echo "🛠️  Starting development with tools..."
	docker-compose -f docker-compose.yml -f docker-compose.dev.yml --profile tools up

dev-down:
	@echo "🛑 Stopping development environment..."
	docker-compose -f docker-compose.yml -f docker-compose.dev.yml down

dev-worker:
	@echo "⚙️  Starting development with worker..."
	docker-compose -f docker-compose.yml -f docker-compose.dev.yml --profile worker up

# Celery no processo local (API pode estar em Docker ou outro terminal). Requer: pip install -r requirements.txt
worker-local:
	@echo "⚙️  Celery worker (concurrency=2). Ajuste REDIS_URL se Redis estiver na porta 6380 (compose)."
	celery -A src.Infrastructure.celery_app:app worker --loglevel=info --concurrency=2

# Production
prod:
	@echo "🚀 Starting production environment..."
	./scripts/prod.sh

prod-monitoring:
	@echo "📈 Starting production with monitoring..."
	./scripts/prod.sh --with-monitoring

prod-nginx:
	@echo "🌐 Starting production with nginx..."
	./scripts/prod.sh --with-nginx

build:
	@echo "🐳 Building production images..."
	docker-compose -f docker-compose.yml -f docker-compose.prod.yml build

deploy: build
	@echo "🚀 Deploying to production..."
	./scripts/prod.sh

# Testing
test:
	@echo "🧪 Running tests..."
	docker compose -f docker-compose.yml -f docker-compose.dev.yml exec api pytest tests/ -q --ignore=tests/test_integration_bulk.py

test-local:
	@pytest tests/ -q --ignore=tests/test_integration_bulk.py

ci: test-local
	@echo "📦 Typecheck web…"
	@cd web && npm ci --silent && npx tsc --noEmit
	@echo "✅ ci OK"

test-bulk:
	@pytest tests/test_bulk_queue_limits.py tests/test_bulk_idempotency.py -q

test-stress:
	@RUN_BULK_STRESS=1 pytest tests/test_bulk_stress_optional.py -q

test-integration:
	@bash -c 'set -a && [ -f .env ] && . ./.env; set +a; export RUN_INTEGRATION=1; pytest tests/test_integration_bulk.py -q'

test-mining-live:
	@bash -c 'set -a && [ -f .env ] && . ./.env; set +a; \
	  export NEXUS_LIVE_MINT_JWT=$${NEXUS_LIVE_MINT_JWT:-1}; \
	  python3 scripts/test_mining_live.py'

force-mining-tick:
	@bash -c 'set -a && [ -f .env ] && . ./.env; set +a; \
	  python3 scripts/force_mining_tick.py --playwright'

test-coverage:
	@echo "🧪 Running tests with coverage..."
	docker compose -f docker-compose.yml -f docker-compose.dev.yml exec api pytest tests/ --ignore=tests/test_integration_bulk.py --cov=src --cov-report=html

lint:
	@echo "🔍 Running linting..."
	docker-compose -f docker-compose.yml -f docker-compose.dev.yml exec api flake8 src/
	docker-compose -f docker-compose.yml -f docker-compose.dev.yml exec api mypy src/

format:
	@echo "📝 Formatting code..."
	docker-compose -f docker-compose.yml -f docker-compose.dev.yml exec api black src/
	docker-compose -f docker-compose.yml -f docker-compose.dev.yml exec api isort src/

# Database
migrate:
	@echo "🗄️  Running database migrations..."
	docker-compose -f docker-compose.yml -f docker-compose.dev.yml exec api alembic upgrade head

migrate-dev:
	@echo "🗄️  Running development migrations..."
	docker-compose -f docker-compose.yml -f docker-compose.dev.yml exec api alembic upgrade head

migration:
	@echo "🗄️  Creating new migration..."
	@read -p "Migration description: " desc; \
	docker-compose -f docker-compose.yml -f docker-compose.dev.yml exec api alembic revision --autogenerate -m "$$desc"

# Utility
logs:
	docker-compose logs -f

logs-api:
	docker-compose logs -f api

health:
	@echo "🔍 Health check..."
	@curl -f http://localhost:9000/health || echo "❌ API not responding"

shell:
	@echo "🐚 Accessing API shell..."
	docker-compose -f docker-compose.yml -f docker-compose.dev.yml exec api bash

db-shell:
	@echo "Banco: Supabase (SQL Editor) ou, com psql instalado:"
	@echo "  psql \"$$DATABASE_URL\""
	@test -n "$$DATABASE_URL" || (echo "Defina DATABASE_URL no .env" && exit 1)

# Cleanup
clean:
	@echo "🧹 Cleaning containers..."
	docker-compose down -v
	docker system prune -f

clean-all:
	@echo "🧹 Cleaning everything..."
	docker-compose -f docker-compose.yml -f docker-compose.prod.yml down -v
	docker-compose -f docker-compose.yml -f docker-compose.dev.yml down -v
	docker system prune -af
	docker volume prune -f

# Quick commands
quick-dev:
	@echo "⚡ Quick dev start..."
	docker-compose -f docker-compose.yml -f docker-compose.dev.yml up api -d

quick-prod:
	@echo "⚡ Quick prod start..."
	docker-compose -f docker-compose.yml -f docker-compose.prod.yml up -d

restart:
	@echo "🔄 Restarting services..."
	docker-compose restart

status:
	@echo "📊 Service status..."
	docker-compose ps
