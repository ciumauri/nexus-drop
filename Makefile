.PHONY: help dev dev-down prod build clean test logs health

# Default target
help:
	@echo "Nexus Drop - Sistema de Arbitragem Global"
	@echo ""
	@echo "Development Commands:"
	@echo "  dev        - Start development environment"
	@echo "  dev-down   - Stop development environment"
	@echo "  dev-tools  - Start dev with tools (adminer, redis-commander)"
	@echo "  test       - Run tests"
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
	@echo "  db-shell   - Access database shell"

# Development
dev:
	@echo "🚀 Starting development environment..."
	./scripts/dev.sh
	@echo ""
	@echo "✅ Serviços iniciados em modo desenvolvimento"
	@echo "API Principal: http://localhost:9000"
	@echo "API Dev: http://localhost:9001"
	@echo ""
	@echo "📊 Documentação: http://localhost:9000/docs"
	@echo "🔍 Health Check: http://localhost:9000/health"
	@echo "🛠️  Adminer (DB): http://localhost:9080"
	@echo "🔴 Redis Commander: http://localhost:9081"

dev-tools:
	@echo "🛠️  Starting development with tools..."
	docker-compose -f docker-compose.yml -f docker-compose.dev.yml --profile tools up

dev-down:
	@echo "🛑 Stopping development environment..."
	docker-compose -f docker-compose.yml -f docker-compose.dev.yml down

dev-worker:
	@echo "⚙️  Starting development with worker..."
	docker-compose -f docker-compose.yml -f docker-compose.dev.yml --profile worker up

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
	docker compose -f docker-compose.yml -f docker-compose.dev.yml exec api pytest tests/ -q

test-local:
	@pytest tests/ -q

test-coverage:
	@echo "🧪 Running tests with coverage..."
	docker compose -f docker-compose.yml -f docker-compose.dev.yml exec api pytest tests/ --cov=src --cov-report=html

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

logs-db:
	docker-compose logs -f db

health:
	@echo "🔍 Health check..."
	@curl -f http://localhost:9000/health || echo "❌ API not responding"

shell:
	@echo "🐚 Accessing API shell..."
	docker-compose -f docker-compose.yml -f docker-compose.dev.yml exec api bash

db-shell:
	@echo "🐚 Accessing database shell..."
	docker-compose -f docker-compose.yml -f docker-compose.dev.yml exec db psql -U nexus_admin -d nexus_global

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
