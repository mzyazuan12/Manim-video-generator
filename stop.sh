#!/bin/bash

# Video Generator Service Stop Script
# This script gracefully stops all running services

set -e

echo "🛑 Stopping Video Generator Services..."

# Colors for output
RED='\033[0;31m'
GREEN='\033[0;32m'
YELLOW='\033[1;33m'
BLUE='\033[0;34m'
NC='\033[0m' # No Color

print_status() {
    echo -e "${BLUE}[INFO]${NC} $1"
}

print_success() {
    echo -e "${GREEN}[SUCCESS]${NC} $1"
}

print_warning() {
    echo -e "${YELLOW}[WARNING]${NC} $1"
}

print_error() {
    echo -e "${RED}[ERROR]${NC} $1"
}

# Function to stop process by PID file
stop_service() {
    local service_name=$1
    local pid_file=$2
    
    if [ -f "$pid_file" ]; then
        local pid=$(cat "$pid_file")
        if kill -0 "$pid" 2>/dev/null; then
            print_status "Stopping $service_name (PID: $pid)..."
            kill -TERM "$pid"
            
            # Wait for graceful shutdown
            local count=0
            while kill -0 "$pid" 2>/dev/null && [ $count -lt 30 ]; do
                sleep 1
                count=$((count + 1))
            done
            
            # Force kill if still running
            if kill -0 "$pid" 2>/dev/null; then
                print_warning "Force killing $service_name..."
                kill -KILL "$pid" 2>/dev/null || true
            fi
            
            print_success "$service_name stopped"
        else
            print_warning "$service_name was not running"
        fi
        rm -f "$pid_file"
    else
        print_warning "$service_name PID file not found"
    fi
}

# Stop Flower monitoring
stop_service "Flower" "flower.pid"

# Stop Celery beat scheduler
stop_service "Celery Beat" "celery_beat.pid"

# Stop Celery worker
stop_service "Celery Worker" "celery_worker.pid"

# Stop any remaining Celery processes
print_status "Checking for remaining Celery processes..."
if pgrep -f "celery" > /dev/null; then
    print_status "Stopping remaining Celery processes..."
    pkill -f "celery" || true
    sleep 2
fi

# Stop Flask app if running
print_status "Checking for Flask processes..."
if pgrep -f "app.py" > /dev/null; then
    print_status "Stopping Flask application..."
    pkill -f "app.py" || true
fi

# Clean up temporary files
print_status "Cleaning up temporary files..."
find temp -name "*.mp4" -mtime +1 -delete 2>/dev/null || true
find temp -name "*.wav" -mtime +1 -delete 2>/dev/null || true
find temp -name "*.py" -mtime +1 -delete 2>/dev/null || true

# Optional: Stop Redis (uncomment if you want to stop Redis too)
# print_status "Stopping Redis..."
# if command -v brew > /dev/null 2>&1; then
#     brew services stop redis
# elif command -v systemctl > /dev/null 2>&1; then
#     sudo systemctl stop redis
# fi

print_success "🎉 All Video Generator services stopped successfully!"
print_status "Logs are preserved in the logs/ directory"