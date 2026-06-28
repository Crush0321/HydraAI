#!/bin/bash
# HydraAI startup script

set -e

echo "🚀 Starting HydraAI..."

# Check .env
if [ ! -f .env ]; then
    echo "❌ .env not found. Copy .env.example to .env and fill in your values."
    exit 1
fi

# Activate venv
source .venv/bin/activate

# Install dependencies
echo "📦 Installing dependencies..."
pip install -r requirements.txt -q

# Ensure data directory
mkdir -p data

# Start FastAPI server
echo "🌐 Starting FastAPI server on port 8000..."
echo "   打开 http://localhost:8000 访问控制台"
uvicorn hydraai.main:app --host 0.0.0.0 --port 8000
