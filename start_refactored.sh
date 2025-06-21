#!/bin/bash

# Start the refactored video generation system

set -e

# Colors
GREEN='\033[0;32m'
BLUE='\033[0;34m'
NC='\033[0m'

log_info() {
    echo -e "${BLUE}[INFO]${NC} $1"
}

log_success() {
    echo -e "${GREEN}[SUCCESS]${NC} $1"
}

# Check if Redis is running
if ! redis-cli ping > /dev/null 2>&1; then
    log_info "Starting Redis..."
    brew services start redis
    sleep 2
fi

# Load environment variables if .env file exists
if [ -f ".env" ]; then
    export $(cat .env | xargs)
fi

# Check required environment variables
if [ -z "$OPENROUTER_API_KEY" ]; then
    echo "Error: OPENROUTER_API_KEY environment variable is required"
    exit 1
fi

log_info "Starting Celery worker in background..."
nohup celery -A celery_worker_refactored worker --loglevel=info > celery.log 2>&1 &
echo $! > celery.pid

sleep 3

log_info "Starting Flask application..."
python3 app_refactored.py
