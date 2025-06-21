#!/bin/bash

# Video Generator Production Deployment Script
# This script sets up and starts the video generation service with all optimizations

set -e  # Exit on any error

echo "🚀 Starting Video Generator Production Deployment..."

# Colors for output
RED='\033[0;31m'
GREEN='\033[0;32m'
YELLOW='\033[1;33m'
BLUE='\033[0;34m'
NC='\033[0m' # No Color

# Function to print colored output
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

# Check if .env file exists
if [ ! -f ".env" ]; then
    print_warning ".env file not found. Creating template..."
    cat > .env << EOF
# OpenRouter API Configuration
OPENROUTER_API_KEY=your_api_key_here

# Redis Configuration
REDIS_URL=redis://localhost:6379/0

# Performance Settings
MANIM_QUALITY=medium
MANIM_TIMEOUT=1800
FFMPEG_TIMEOUT=120

# Flask Configuration
FLASK_ENV=production
FLASK_DEBUG=False

# Rate Limiting
RATE_LIMIT_STORAGE_URL=redis://localhost:6379/1
EOF
    print_warning "Please edit .env file with your API keys before continuing."
    exit 1
fi

# Load environment variables
source .env

# Check if OpenRouter API key is set
if [ "$OPENROUTER_API_KEY" = "your_api_key_here" ] || [ -z "$OPENROUTER_API_KEY" ]; then
    print_error "Please set your OPENROUTER_API_KEY in the .env file"
    exit 1
fi

# Create necessary directories
print_status "Creating necessary directories..."
mkdir -p temp logs static/videos

# Check if Redis is running
print_status "Checking Redis connection..."
if ! redis-cli ping > /dev/null 2>&1; then
    print_warning "Redis is not running. Starting Redis..."
    if command -v brew > /dev/null 2>&1; then
        # macOS with Homebrew
        brew services start redis
    elif command -v systemctl > /dev/null 2>&1; then
        # Linux with systemd
        sudo systemctl start redis
    else
        print_error "Please start Redis manually"
        exit 1
    fi
    sleep 2
fi

# Test Redis connection
if redis-cli ping > /dev/null 2>&1; then
    print_success "Redis is running"
else
    print_error "Failed to connect to Redis"
    exit 1
fi

# Install Python dependencies
print_status "Installing Python dependencies..."
pip install -r requirements_video.txt

# Check if LaTeX is installed
print_status "Checking LaTeX installation..."
if ! command -v pdflatex > /dev/null 2>&1; then
    print_warning "LaTeX not found. Please install LaTeX for full functionality."
    print_warning "macOS: brew install --cask mactex"
    print_warning "Ubuntu: sudo apt-get install texlive-full"
else
    print_success "LaTeX is installed"
fi

# Check if FFmpeg is installed
print_status "Checking FFmpeg installation..."
if ! command -v ffmpeg > /dev/null 2>&1; then
    print_error "FFmpeg not found. Please install FFmpeg."
    print_error "macOS: brew install ffmpeg"
    print_error "Ubuntu: sudo apt-get install ffmpeg"
    exit 1
else
    print_success "FFmpeg is installed"
fi

# Start Celery worker in background
print_status "Starting Celery worker..."
celery -A celery_worker worker --loglevel=info --concurrency=2 --detach --pidfile=celery_worker.pid --logfile=logs/celery_worker.log

# Start Celery beat scheduler in background
print_status "Starting Celery beat scheduler..."
celery -A celery_worker beat --loglevel=info --detach --pidfile=celery_beat.pid --logfile=logs/celery_beat.log

# Optional: Start Flower monitoring (comment out if not needed)
print_status "Starting Flower monitoring (optional)..."
celery -A celery_worker flower --port=5555 --detach --pidfile=flower.pid --logfile=logs/flower.log

# Start the Flask application
print_status "Starting Flask application..."
print_success "🎉 Video Generator is starting up!"
print_success "📊 Flower monitoring: http://localhost:5555"
print_success "🌐 Web interface: http://localhost:5000"
print_success "🔧 Health check: http://localhost:5000/api/health"

echo ""
print_status "To stop all services, run: ./stop.sh"
echo ""

# Start Flask app (this will run in foreground)
python app.py