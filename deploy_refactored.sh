#!/bin/bash

# Refactored Video Generation System Deployment Script
# This script helps set up and deploy the new asynchronous video generation system

set -e  # Exit on any error

# Colors for output
RED='\033[0;31m'
GREEN='\033[0;32m'
YELLOW='\033[1;33m'
BLUE='\033[0;34m'
NC='\033[0m' # No Color

# Logging functions
log_info() {
    echo -e "${BLUE}[INFO]${NC} $1"
}

log_success() {
    echo -e "${GREEN}[SUCCESS]${NC} $1"
}

log_warning() {
    echo -e "${YELLOW}[WARNING]${NC} $1"
}

log_error() {
    echo -e "${RED}[ERROR]${NC} $1"
}

# Check if running on macOS
check_macos() {
    if [[ "$OSTYPE" != "darwin"* ]]; then
        log_warning "This script is optimized for macOS. Some commands may need adjustment for other systems."
    fi
}

# Check if command exists
command_exists() {
    command -v "$1" >/dev/null 2>&1
}

# Install system dependencies
install_system_deps() {
    log_info "Installing system dependencies..."
    
    # Check for Homebrew
    if ! command_exists brew; then
        log_error "Homebrew not found. Please install Homebrew first: https://brew.sh/"
        exit 1
    fi
    
    # Install Redis
    if ! command_exists redis-server; then
        log_info "Installing Redis..."
        brew install redis
    else
        log_success "Redis already installed"
    fi
    
    # Install FFmpeg
    if ! command_exists ffmpeg; then
        log_info "Installing FFmpeg..."
        brew install ffmpeg
    else
        log_success "FFmpeg already installed"
    fi
    
    log_success "System dependencies installed"
}

# Check Python version
check_python() {
    log_info "Checking Python version..."
    
    if ! command_exists python3; then
        log_error "Python 3 not found. Please install Python 3.9 or later."
        exit 1
    fi
    
    python_version=$(python3 -c "import sys; print(f'{sys.version_info.major}.{sys.version_info.minor}')")
    required_version="3.9"
    
    if [ "$(printf '%s\n' "$required_version" "$python_version" | sort -V | head -n1)" != "$required_version" ]; then
        log_error "Python $python_version found, but Python $required_version or later is required."
        exit 1
    fi
    
    log_success "Python $python_version found"
}

# Install Python dependencies
install_python_deps() {
    log_info "Installing Python dependencies..."
    
    # Check if virtual environment should be used
    if [ "$USE_VENV" = "true" ]; then
        log_info "Creating virtual environment..."
        python3 -m venv venv
        source venv/bin/activate
        log_success "Virtual environment activated"
    fi
    
    # Upgrade pip
    python3 -m pip install --upgrade pip
    
    # Install requirements
    if [ -f "requirements_refactored.txt" ]; then
        python3 -m pip install -r requirements_refactored.txt
    else
        log_error "requirements_refactored.txt not found"
        exit 1
    fi
    
    # Install Manim
    log_info "Installing Manim..."
    python3 -m pip install manim
    
    log_success "Python dependencies installed"
}

# Start Redis service
start_redis() {
    log_info "Starting Redis service..."
    
    if brew services list | grep redis | grep started > /dev/null; then
        log_success "Redis is already running"
    else
        brew services start redis
        sleep 2
        
        # Test Redis connection
        if redis-cli ping > /dev/null 2>&1; then
            log_success "Redis started successfully"
        else
            log_error "Failed to start Redis"
            exit 1
        fi
    fi
}

# Check environment variables
check_env_vars() {
    log_info "Checking environment variables..."
    
    if [ -z "$OPENROUTER_API_KEY" ]; then
        log_warning "OPENROUTER_API_KEY not set. Please set it before running the application:"
        echo "export OPENROUTER_API_KEY='your_api_key_here'"
        
        read -p "Do you want to set it now? (y/n): " -n 1 -r
        echo
        if [[ $REPLY =~ ^[Yy]$ ]]; then
            read -p "Enter your OpenRouter API key: " api_key
            export OPENROUTER_API_KEY="$api_key"
            echo "export OPENROUTER_API_KEY='$api_key'" >> ~/.bashrc
            echo "export OPENROUTER_API_KEY='$api_key'" >> ~/.zshrc
            log_success "API key set and added to shell profiles"
        else
            log_error "API key is required to run the application"
            exit 1
        fi
    else
        log_success "OPENROUTER_API_KEY is set"
    fi
    
    # Set default values for other environment variables
    export REDIS_URL="${REDIS_URL:-redis://localhost:6379/0}"
    export CELERY_BROKER_URL="${CELERY_BROKER_URL:-$REDIS_URL}"
    export CELERY_RESULT_BACKEND="${CELERY_RESULT_BACKEND:-$REDIS_URL}"
    export SECRET_KEY="${SECRET_KEY:-$(python3 -c 'import secrets; print(secrets.token_hex(16))')}"
    
    log_success "Environment variables configured"
}

# Test the installation
test_installation() {
    log_info "Testing installation..."
    
    # Test Python imports
    python3 -c "import flask, celery, redis, requests, gtts; print('All Python packages imported successfully')" || {
        log_error "Python package import test failed"
        exit 1
    }
    
    # Test Manim
    if command_exists manim; then
        log_success "Manim installation verified"
    else
        log_error "Manim not found in PATH"
        exit 1
    fi
    
    # Test Redis connection
    if redis-cli ping > /dev/null 2>&1; then
        log_success "Redis connection test passed"
    else
        log_error "Redis connection test failed"
        exit 1
    fi
    
    log_success "Installation test completed successfully"
}

# Create startup scripts
create_startup_scripts() {
    log_info "Creating startup scripts..."
    
    # Create start script
    cat > start_refactored.sh << 'EOF'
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
EOF

    # Create stop script
    cat > stop_refactored.sh << 'EOF'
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
EOF

    # Make scripts executable
    chmod +x start_refactored.sh stop_refactored.sh
    
    log_success "Startup scripts created"
}

# Create environment file template
create_env_template() {
    log_info "Creating environment file template..."
    
    cat > .env.template << EOF
# Refactored Video Generation System Environment Variables

# Required: OpenRouter API Key
OPENROUTER_API_KEY=your_api_key_here

# Optional: Redis Configuration
REDIS_URL=redis://localhost:6379/0
CELERY_BROKER_URL=redis://localhost:6379/0
CELERY_RESULT_BACKEND=redis://localhost:6379/0

# Optional: Flask Configuration
SECRET_KEY=your_secret_key_here
FLASK_ENV=development

# Optional: Logging
LOG_LEVEL=INFO
EOF

    log_success "Environment template created (.env.template)"
    log_info "Copy .env.template to .env and fill in your values"
}

# Main deployment function
main() {
    echo "🚀 Refactored Video Generation System Deployment"
    echo "================================================"
    echo
    
    # Parse command line arguments
    USE_VENV="false"
    SKIP_DEPS="false"
    
    while [[ $# -gt 0 ]]; do
        case $1 in
            --venv)
                USE_VENV="true"
                shift
                ;;
            --skip-deps)
                SKIP_DEPS="true"
                shift
                ;;
            --help)
                echo "Usage: $0 [options]"
                echo "Options:"
                echo "  --venv      Use Python virtual environment"
                echo "  --skip-deps Skip system dependency installation"
                echo "  --help      Show this help message"
                exit 0
                ;;
            *)
                log_error "Unknown option: $1"
                exit 1
                ;;
        esac
    done
    
    # Run deployment steps
    check_macos
    check_python
    
    if [ "$SKIP_DEPS" != "true" ]; then
        install_system_deps
    fi
    
    install_python_deps
    start_redis
    check_env_vars
    test_installation
    create_startup_scripts
    create_env_template
    
    echo
    echo "🎉 Deployment completed successfully!"
    echo
    echo "Next steps:"
    echo "1. Copy .env.template to .env and configure your API key"
    echo "2. Run: ./start_refactored.sh"
    echo "3. Open: http://localhost:5001"
    echo
    echo "To stop the system: ./stop_refactored.sh"
    echo
    log_success "Ready to generate videos at lightning speed! ⚡"
}

# Run main function
main "$@"