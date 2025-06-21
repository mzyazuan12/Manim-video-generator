#!/bin/bash

# Stop the refactored video generation system

set -e

# Colors
RED='\033[0;31m'
GREEN='\033[0;32m'
NC='\033[0m'

log_info() {
    echo -e "${GREEN}[INFO]${NC} $1"
}

log_error() {
    echo -e "${RED}[ERROR]${NC} $1"
}

# Stop Celery worker
if [ -f "celery.pid" ]; then
    celery_pid=$(cat celery.pid)
    if kill -0 $celery_pid 2>/dev/null; then
        log_info "Stopping Celery worker (PID: $celery_pid)..."
        kill $celery_pid
        rm celery.pid
    else
        log_error "Celery worker not running"
        rm -f celery.pid
    fi
else
    log_info "No Celery PID file found"
fi

# Stop any remaining Celery processes
pkill -f "celery.*worker" || true

log_info "System stopped"
