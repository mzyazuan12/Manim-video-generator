# TutorGPT - Refactoring Guide

A comprehensive guide to the refactored educational AI platform with modular architecture, robust error handling, and optimized performance.

## 🏗️ Architecture Overview

The application has been completely refactored from a monolithic structure into a modular, maintainable architecture:

### Core Modules

1. **`config.py`** - Centralized configuration management
2. **`operation_modes.py`** - Operation mode handling and validation
3. **`llm_service.py`** - LLM interaction and response processing
4. **`cache_manager.py`** - Multi-tier caching system
5. **`manim_helper.py`** - Manim code generation and rendering
6. **`media_processor.py`** - Audio/video processing pipeline
7. **`performance_monitor.py`** - System monitoring and metrics
8. **`error_handler.py`** - Centralized error handling
9. **`utils.py`** - Common utilities and helpers
10. **`app_final.py`** - Main application with integrated modules

## 🚀 Key Improvements

### 1. Modular Architecture
- **Single Responsibility Principle**: Each module has a clear, focused purpose
- **Dependency Injection**: Components are loosely coupled through interfaces
- **Singleton Pattern**: Shared resources are managed efficiently
- **Factory Pattern**: Consistent object creation and configuration

### 2. Enhanced Error Handling
- **Structured Error Types**: Categorized errors with appropriate severity levels
- **Security-Conscious Messages**: User-friendly messages without exposing internals
- **Comprehensive Logging**: Detailed error tracking and analysis
- **Graceful Degradation**: System continues operating when non-critical components fail

### 3. Performance Optimization
- **Multi-Tier Caching**: LRU caches with TTL for different content types
- **Memory Management**: Automatic cleanup and memory monitoring
- **Background Processing**: Async task support with Celery
- **Resource Monitoring**: Real-time system metrics and alerts

### 4. Configuration Management
- **Environment-Specific Configs**: Development, staging, production settings
- **Validation**: Automatic configuration validation on startup
- **Hot Reloading**: Configuration changes without restart (where applicable)
- **Security**: Sensitive data handling with environment variables

### 5. Robust LLM Integration
- **Provider Abstraction**: Support for multiple LLM providers
- **Retry Logic**: Exponential backoff for failed requests
- **Model Fallbacks**: Automatic fallback to alternative models
- **Response Validation**: Structured validation of LLM outputs

## 📁 File Structure

```
project/
├── app.py                    # Original monolithic application
├── app_refactored.py        # Initial refactoring attempt
├── app_final.py             # Final modular application
├── config.py                # Configuration management
├── operation_modes.py       # Mode handling and validation
├── llm_service.py          # LLM interaction service
├── cache_manager.py        # Caching system
├── manim_helper.py         # Manim operations
├── media_processor.py      # Media processing pipeline
├── performance_monitor.py  # System monitoring
├── error_handler.py        # Error handling system
├── utils.py                # Common utilities
├── requirements.txt        # Python dependencies
└── REFACTORING_GUIDE.md    # This documentation
```

## 🛠️ Installation & Setup

### Prerequisites
- Python 3.8+
- Redis (for caching and Celery)
- FFmpeg (for media processing)
- Manim (for video generation)

### Installation

1. **Install Python dependencies:**
```bash
pip install -r requirements.txt
```

2. **Install system dependencies:**
```bash
# macOS
brew install redis ffmpeg

# Ubuntu/Debian
sudo apt-get install redis-server ffmpeg

# Install Manim
pip install manim
```

3. **Setup environment variables:**
```bash
export OPENROUTER_API_KEY="your_api_key_here"
export REDIS_URL="redis://localhost:6379/0"
export TUTORGPT_ENV="development"
```

4. **Start Redis:**
```bash
redis-server
```

5. **Start Celery worker (optional, for async processing):**
```bash
celery -A app_final.celery worker --loglevel=info
```

## 🚀 Running the Application

### Development Mode
```bash
python app_final.py --debug --port 5000
```

### Production Mode
```bash
python app_final.py --host 0.0.0.0 --port 8000
```

### With Custom Configuration
```bash
python app_final.py --config /path/to/config.json
```

## 📡 API Endpoints

### Content Generation

#### Synchronous Generation
```http
POST /api/generate
Content-Type: application/json

{
  "prompt": "Explain quantum mechanics",
  "mode": "video",
  "include_audio": true
}
```

#### Asynchronous Generation
```http
POST /api/generate-async
Content-Type: application/json

{
  "prompt": "Create flashcards for calculus",
  "mode": "flashcards",
  "num_cards": 15
}
```

#### Task Status Check
```http
GET /api/status/{task_id}
```

### System Management

#### Health Check
```http
GET /api/health
```

#### Performance Statistics
```http
GET /api/performance-stats
```

#### Cache Management
```http
POST /api/cache-clear
Content-Type: application/json

{
  "type": "all"  // or "video", "llm_response", "audio", etc.
}
```

#### Batch Processing
```http
POST /api/batch-process
Content-Type: application/json

{
  "requests": [
    {"prompt": "Topic 1", "mode": "flashcards"},
    {"prompt": "Topic 2", "mode": "practice_exam"}
  ]
}
```

## 🔧 Configuration

### Environment Variables

| Variable | Description | Default |
|----------|-------------|----------|
| `TUTORGPT_ENV` | Environment (development/production) | `development` |
| `OPENROUTER_API_KEY` | OpenRouter API key | Required |
| `REDIS_URL` | Redis connection URL | `redis://localhost:6379/0` |
| `CELERY_BROKER_URL` | Celery broker URL | Uses Redis URL |
| `MAX_CACHE_SIZE_MB` | Maximum cache size in MB | `500` |
| `DEBUG_MODE` | Enable debug logging | `false` |

### Configuration File

Create a JSON configuration file for advanced settings:

```json
{
  "app": {
    "name": "TutorGPT",
    "debug": false,
    "secret_key": "your-secret-key"
  },
  "llm": {
    "default_provider": "openrouter",
    "max_retries": 3,
    "timeout": 30,
    "models": {
      "text": "anthropic/claude-3-sonnet",
      "vision": "anthropic/claude-3-sonnet",
      "code": "anthropic/claude-3-sonnet"
    }
  },
  "cache": {
    "max_size_mb": 500,
    "default_ttl": 3600,
    "cleanup_interval": 300
  },
  "performance": {
    "monitoring_enabled": true,
    "metrics_retention_hours": 24,
    "alert_thresholds": {
      "cpu_percent": 80,
      "memory_percent": 85,
      "error_rate": 0.1
    }
  }
}
```

## 🔍 Monitoring & Debugging

### Performance Monitoring

The application includes comprehensive monitoring:

- **System Metrics**: CPU, memory, disk usage
- **Application Metrics**: Request counts, response times, error rates
- **Cache Metrics**: Hit rates, sizes, eviction counts
- **LLM Metrics**: Request counts, success rates, response times

### Logging

Logs are structured and include:
- Request IDs for tracing
- Performance timings
- Error details with context
- Cache hit/miss information

### Error Handling

Errors are categorized and handled appropriately:
- **Validation Errors**: 400 Bad Request
- **Authentication Errors**: 401 Unauthorized
- **Rate Limit Errors**: 429 Too Many Requests
- **External Service Errors**: 502 Bad Gateway
- **Internal Errors**: 500 Internal Server Error

## 🔄 Migration from Original App

### Key Changes
1. **VideoGenerator class** → Multiple specialized classes
2. **Global variables** → Centralized configuration
3. **Inline error handling** → Structured error system
4. **Manual caching** → Automated cache management
5. **Monolithic routes** → Modular request handling

### Backward Compatibility
- All original API endpoints are preserved
- Response formats remain the same
- Configuration can be migrated incrementally

## 🤝 Contributing

### Code Style
- Follow PEP 8 guidelines
- Use type hints for all functions
- Document all public methods
- Write unit tests for new features

### Adding New Features
1. Create appropriate module or extend existing one
2. Add configuration options if needed
3. Implement error handling
4. Add monitoring/metrics
5. Update documentation

## 📝 Refactoring Summary

### What Was Improved

1. **Code Organization**
   - Separated concerns into focused modules
   - Eliminated code duplication
   - Improved maintainability

2. **Error Handling**
   - Centralized error management
   - Structured error types
   - Security-conscious error messages

3. **Performance**
   - Multi-tier caching system
   - Memory management
   - Background processing
   - Resource monitoring

4. **Configuration**
   - Environment-specific settings
   - Validation and type safety
   - Centralized management

5. **Testing & Debugging**
   - Comprehensive logging
   - Performance metrics
   - Health monitoring

### Benefits Achieved

- **Maintainability**: Easier to understand, modify, and extend
- **Reliability**: Better error handling and recovery
- **Performance**: Optimized caching and resource usage
- **Scalability**: Modular architecture supports growth
- **Security**: Improved input validation and error handling
- **Monitoring**: Comprehensive observability

---

**Note**: This refactored version maintains all the functionality of the original application while providing better maintainability, performance, and reliability.