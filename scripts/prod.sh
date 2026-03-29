#!/bin/bash

# Nexus Drop Production Environment
echo "🚀 Starting Nexus Drop Production Environment..."

# Check required environment variables
if [ ! -f .env ]; then
    echo "❌ .env file is required for production"
    exit 1
fi

# Validate required variables
source .env
required_vars=("DB_USER" "DB_PASSWORD" "DB_NAME" "GEMINI_API_KEY")

for var in "${required_vars[@]}"; do
    if [ -z "${!var}" ]; then
        echo "❌ Missing required environment variable: $var"
        exit 1
    fi
done

echo "✅ Environment variables validated"

# Build and start production containers
echo "🐳 Building production containers..."
docker-compose -f docker-compose.yml -f docker-compose.prod.yml build

echo "🔄 Starting production services..."
docker-compose -f docker-compose.yml -f docker-compose.prod.yml up -d

# Wait for services to be ready
echo "⏳ Waiting for services to be ready..."
sleep 30

# Run database migrations
echo "🗄️  Running database migrations..."
docker-compose -f docker-compose.yml -f docker-compose.prod.yml exec -T api alembic upgrade head

# Health check
echo "🔍 Running health check..."
sleep 10
if curl -f http://localhost:8000/health > /dev/null 2>&1; then
    echo "✅ Nexus Drop is running in production mode!"
    echo "📊 API: http://localhost:8000"
    echo "📚 Docs: http://localhost:8000/docs"
else
    echo "❌ Health check failed"
    echo "📋 Check logs: docker-compose -f docker-compose.yml -f docker-compose.prod.yml logs"
fi

# Optional: Start with monitoring
if [ "$1" = "--with-monitoring" ]; then
    echo "📈 Starting monitoring stack..."
    docker-compose -f docker-compose.yml -f docker-compose.prod.yml --profile monitoring up -d
    echo "📊 Prometheus: http://localhost:9090"
    echo "📈 Grafana: http://localhost:3000 (admin/admin)"
fi

# Optional: Start with nginx
if [ "$1" = "--with-nginx" ]; then
    echo "🌐 Starting with nginx reverse proxy..."
    docker-compose -f docker-compose.yml -f docker-compose.prod.yml --profile nginx up -d
    echo "🌐 App available at: http://localhost"
fi
