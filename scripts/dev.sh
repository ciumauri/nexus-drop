#!/bin/bash

# Nexus Drop Development Environment
echo "🚀 Starting Nexus Drop Development Environment..."

# Check if .env file exists
if [ ! -f .env ]; then
    echo "⚠️  .env file not found. Creating from template..."
    cp .env.example .env
    echo "✅ Please edit .env file with your API keys"
fi

# Start development environment with the correct Dockerfile
echo "🐳 Starting development containers..."
docker-compose -f docker-compose.yml -f docker-compose.dev.yml up --build

# Show service URLs after startup
echo ""
echo "✅ Serviços iniciados em modo desenvolvimento"
echo "Web: http://localhost:3001"
echo "API: http://localhost:8001"
echo ""
echo "📊 Documentação: http://localhost:8001/docs"
echo "🔍 Health Check: http://localhost:8001/health"
echo "🛠️  Adminer (DB): http://localhost:8080"
echo "🔴 Redis Commander: http://localhost:8081"

# Alternative commands for specific profiles:
# Only API with hot reload: docker-compose -f docker-compose.yml -f docker-compose.dev.yml up api
# With worker: docker-compose -f docker-compose.yml -f docker-compose.dev.yml --profile worker up
# With tools: docker-compose -f docker-compose.yml -f docker-compose.dev.yml --profile tools up
