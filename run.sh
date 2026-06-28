#!/bin/bash
# HydraAI startup script

set -e

echo "🚀 Starting HydraAI..."

# Check .env
if [ ! -f .env ]; then
    echo "❌ .env not found. Copy .env.example to .env and fill in your values."
    exit 1
fi

# Install dependencies
echo "📦 Installing dependencies..."
pip install -r requirements.txt
playwright install chromium

# Start Redis (if not running)
if ! pgrep -x redis-server > /dev/null; then
    echo "🔴 Starting Redis..."
    redis-server --daemonize yes
fi

# Initialize database
echo "🗄️ Initializing database..."
python -c "from hydraai.database import init_db; init_db()"

# Start Celery worker in background
echo "⚙️ Starting Celery worker..."
celery -A hydraai.celery_app worker --loglevel=info --detach --logfile=celery_worker.log

# Start Celery beat (scheduler)
echo "⏰ Starting Celery beat..."
celery -A hydraai.celery_app beat --loglevel=info --detach --logfile=celery_beat.log

# Start FastAPI server
echo "🌐 Starting FastAPI server on port 8000..."
uvicorn hydraai.main:app --host 0.0.0.0 --port 8000
