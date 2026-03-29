#!/bin/bash

# Nexus Drop Startup Script
echo "🚀 Starting Nexus Drop..."

# Check if .env file exists
if [ ! -f .env ]; then
    echo "⚠️  .env file not found. Creating from template..."
    cp .env.example .env
    echo "✅ Please edit .env file with your API keys and configurations"
    echo "   Required: GEMINI_API_KEY, DATABASE_URL, REDIS_URL"
fi

# Build and start Docker containers
echo "🐳 Building Docker containers..."
docker-compose build

echo "🔄 Starting services..."
docker-compose up -d

# Wait for database to be ready
echo "⏳ Waiting for database..."
sleep 10

# Run database migrations
echo "🗄️  Running database migrations..."
docker-compose exec api alembic upgrade head

# Initialize database
echo "🔧 Initializing database..."
docker-compose exec api python -c "
from src.Infrastructure.Persistence.database import init_db
init_db()
print('✅ Database initialized successfully!')
"

echo "🎉 Nexus Drop is ready!"
echo "📊 API Documentation: http://localhost:8000/docs"
echo "🔍 Health Check: http://localhost:8000/health"
echo "🏪 Marketplaces Status: http://localhost:8000/marketplaces/status"
echo ""
echo "📝 Next steps:"
echo "1. Configure your API keys in .env file"
echo "2. Test with: curl -X POST http://localhost:8000/campaign/generate \\"
echo "   -H 'Content-Type: application/json' \\"
echo "   -d '{\"name\":\"Smartwatch Premium\",\"cost_usd\":25.50,\"aliexpress_url\":\"https://example.com\"}'"
