# TutorGPT - Enhanced Version

A comprehensive AI-powered tutoring application with enterprise-grade architecture, monitoring, and quality improvements.

## 🚀 New Features & Enhancements

### Architecture Improvements

#### 1. Dependency Injection Container (`dependency_container.py`)
- **Singleton and Transient Lifetimes**: Manage service lifecycles efficiently
- **Automatic Dependency Resolution**: Services automatically resolve their dependencies
- **Health Check Integration**: Built-in health monitoring for all registered services
- **Thread-Safe Operations**: Safe for concurrent access

```python
# Example usage
from dependency_container import ServiceContainer

container = ServiceContainer()
container.register_singleton('config', lambda: load_config())
container.register_transient('request_handler', RequestHandler)

# Services automatically get their dependencies injected
handler = container.resolve('request_handler')
```

#### 2. Enhanced Configuration Management (`enhanced_config.py`)
- **Environment-Specific Configurations**: Development, staging, production configs
- **Schema Validation**: Ensure configuration integrity
- **Hot Reloading**: Configuration changes without restart
- **Environment Variable Override**: Easy deployment configuration

```python
# Example configuration structure
configs/
├── base.yaml          # Common settings
├── development.yaml   # Dev-specific overrides
├── production.yaml    # Prod-specific overrides
└── schema.yaml        # Configuration validation schema
```

### Quality & Reliability

#### 3. Input Validation & Sanitization (`validation.py`)
- **JSON Schema Validation**: Comprehensive request validation
- **XSS Protection**: HTML sanitization and encoding
- **SQL Injection Prevention**: Input sanitization for database queries
- **Rate Limiting Integration**: Built-in request validation

```python
# Example validation decorator
@validate_request({
    'type': 'object',
    'properties': {
        'prompt': {'type': 'string', 'minLength': 1, 'maxLength': 10000},
        'mode': {'type': 'string', 'enum': ['text', 'video', 'audio']}
    },
    'required': ['prompt', 'mode']
})
def generate_content():
    # Your endpoint logic here
    pass
```

#### 4. Circuit Breaker Pattern (`circuit_breaker.py`)
- **Fault Tolerance**: Prevent cascade failures
- **Automatic Recovery**: Self-healing when services recover
- **Configurable Thresholds**: Customize failure detection
- **Multiple Service Support**: Different breakers for different services

```python
# Example usage
@circuit_breaker('llm_service')
def call_llm_api():
    # This call is protected by circuit breaker
    return llm_service.generate_text(prompt)
```

#### 5. Advanced Rate Limiting (`rate_limiter.py`)
- **Multiple Algorithms**: Token bucket, sliding window, fixed window
- **Tiered Limits**: Different limits for different user types
- **Distributed Support**: Redis-backed for multi-instance deployments
- **Flexible Configuration**: Per-endpoint and per-user limits

```python
# Example rate limiting
@rate_limit('api_generate', requests_per_minute=60)
def generate_endpoint():
    # Protected by rate limiting
    pass
```

### Feature Management

#### 6. Feature Flags System (`feature_flags.py`)
- **A/B Testing**: Percentage-based rollouts
- **User Targeting**: Whitelist/blacklist specific users
- **Gradual Rollouts**: Safe feature deployment
- **Runtime Control**: Enable/disable features without deployment

```python
# Example feature flag usage
if feature_flags.is_enabled('new_video_generation', user_id):
    # Use new video generation algorithm
    result = new_video_generator.generate(prompt)
else:
    # Use existing algorithm
    result = legacy_video_generator.generate(prompt)
```

### Monitoring & Observability

#### 7. Comprehensive Health Checks (`health_check.py`)
- **Multi-Level Checks**: Liveness, readiness, startup checks
- **System Resource Monitoring**: CPU, memory, disk usage
- **Dependency Health**: Monitor external service health
- **Historical Data**: Track health trends over time

```python
# Health check endpoints
GET /health           # Basic health status
GET /health/detailed  # Comprehensive health information
```

#### 8. Application Monitoring (`monitoring.py`)
- **Request Metrics**: Response times, status codes, throughput
- **Business Metrics**: Generation success rates, user activity
- **System Metrics**: Resource usage, error rates
- **Custom Metrics**: Track application-specific KPIs

```python
# Monitoring endpoints
GET /metrics          # Prometheus-compatible metrics
GET /admin/dashboard  # Human-readable metrics dashboard
```

### Testing Infrastructure

#### 9. Comprehensive Test Framework (`test_framework.py`)
- **Multiple Test Types**: Unit, integration, performance tests
- **Mock Services**: Pre-built mocks for all major components
- **Test Utilities**: Fixtures, assertions, test data generators
- **Performance Testing**: Built-in performance measurement tools

```python
# Example test structure
class TestMyComponent(BaseTestCase):
    def test_functionality(self):
        # Test implementation
        pass

class TestPerformance(PerformanceTestCase):
    def test_response_time(self):
        duration = self.measure_performance(my_function, iterations=1000)
        self.assertLess(duration, 1.0)  # Should complete in < 1 second
```

### Application Factory

#### 10. Enhanced Application Factory (`app_factory.py`)
- **Modular Initialization**: Clean separation of concerns
- **Middleware Integration**: Request/response processing pipeline
- **Error Handling**: Centralized error management
- **Background Services**: Automatic service startup/shutdown

## 🛠️ Installation & Setup

### Prerequisites

```bash
# Install Python dependencies
pip install -r requirements.txt

# Install optional dependencies for full functionality
pip install redis psutil

# For development
pip install pytest pytest-cov black flake8
```

### Configuration

1. **Create configuration files**:

```bash
mkdir configs
```

2. **Base configuration** (`configs/base.yaml`):

```yaml
api:
  default_model: "agentica-org/deepcoder-14b-preview:free"
  fallback_models:
    - "gpt-3.5-turbo"
    - "claude-3-haiku"
  timeout: 30
  max_retries: 3

redis:
  url: "redis://localhost:6379/0"
  max_connections: 10
  socket_timeout: 5

cache:
  default_ttl: 3600
  max_size: 1000

performance:
  max_concurrent_requests: 100
  request_timeout: 30
  enable_compression: true

monitoring:
  enable_metrics: true
  metrics_port: 9090
  health_check_interval: 30

security:
  enable_rate_limiting: true
  enable_input_validation: true
  max_request_size: 16777216  # 16MB
```

3. **Environment-specific overrides** (`configs/development.yaml`):

```yaml
debug: true
log_level: "DEBUG"

api:
  timeout: 60  # Longer timeout for development

monitoring:
  enable_detailed_logging: true
```

### Running the Application

#### Development Mode

```bash
# Using the enhanced application factory
python app_factory.py

# Or with specific environment
ENVIRONMENT=development python app_factory.py
```

#### Production Mode

```bash
# Using Gunicorn (recommended)
gunicorn -w 4 -b 0.0.0.0:5000 "app_factory:create_app(environment='production')"

# With environment variables
export ENVIRONMENT=production
export CONFIG_PATH=/path/to/production/config
gunicorn -w 4 -b 0.0.0.0:5000 app_factory:create_app
```

## 📊 Monitoring & Health Checks

### Health Check Endpoints

```bash
# Basic health check
curl http://localhost:5000/health

# Detailed health information
curl http://localhost:5000/health/detailed

# Application metrics
curl http://localhost:5000/metrics
```

### Example Health Check Response

```json
{
  "status": "healthy",
  "message": "4/4 checks passing",
  "timestamp": "2024-01-15T10:30:00Z",
  "checks": [
    {
      "name": "llm_service",
      "status": "healthy",
      "check_type": "dependency",
      "message": "LLM service responding normally",
      "duration": 0.045
    },
    {
      "name": "system_memory",
      "status": "healthy",
      "check_type": "resource",
      "message": "Memory usage normal: 45.2%",
      "duration": 0.002
    }
  ],
  "summary": {
    "total": 4,
    "healthy": 4,
    "degraded": 0,
    "unhealthy": 0
  }
}
```

## 🧪 Testing

### Running Tests

```bash
# Run all tests
python -m pytest tests/

# Run specific test categories
python tests/test_core_components.py

# Run with coverage
python -m pytest tests/ --cov=. --cov-report=html

# Run performance tests only
python -m pytest tests/ -k "Performance"
```

### Test Structure

```
tests/
├── __init__.py
├── test_core_components.py     # Core functionality tests
├── test_integration.py         # Integration tests
├── test_performance.py         # Performance benchmarks
└── test_api_endpoints.py       # API endpoint tests
```

## 🔧 Configuration Reference

### Environment Variables

| Variable | Description | Default |
|----------|-------------|----------|
| `ENVIRONMENT` | Application environment | `development` |
| `CONFIG_PATH` | Path to configuration file | `configs/` |
| `LOG_LEVEL` | Logging level | `INFO` |
| `REDIS_URL` | Redis connection URL | `redis://localhost:6379/0` |
| `SECRET_KEY` | Flask secret key | Auto-generated |
| `DEBUG` | Enable debug mode | `false` |

### Feature Flags

```python
# Available feature flags
FEATURE_FLAGS = {
    'new_video_generation': {
        'enabled': True,
        'rollout_percentage': 50,  # 50% of users
        'description': 'New video generation algorithm'
    },
    'enhanced_caching': {
        'enabled': True,
        'user_whitelist': ['premium_user_1', 'premium_user_2'],
        'description': 'Enhanced caching for premium users'
    },
    'experimental_features': {
        'enabled': False,
        'description': 'Experimental features for testing'
    }
}
```

### Rate Limiting Configuration

```python
# Rate limiting tiers
RATE_LIMITS = {
    'free': {
        'requests_per_minute': 10,
        'requests_per_hour': 100,
        'burst_size': 5
    },
    'premium': {
        'requests_per_minute': 60,
        'requests_per_hour': 1000,
        'burst_size': 20
    },
    'enterprise': {
        'requests_per_minute': 300,
        'requests_per_hour': 10000,
        'burst_size': 100
    }
}
```

## 🚀 Deployment

### Docker Deployment

```dockerfile
# Dockerfile
FROM python:3.9-slim

WORKDIR /app
COPY requirements.txt .
RUN pip install -r requirements.txt

COPY . .

EXPOSE 5000
CMD ["gunicorn", "-w", "4", "-b", "0.0.0.0:5000", "app_factory:create_app()"]
```

```yaml
# docker-compose.yml
version: '3.8'
services:
  tutorgpt:
    build: .
    ports:
      - "5000:5000"
    environment:
      - ENVIRONMENT=production
      - REDIS_URL=redis://redis:6379/0
    depends_on:
      - redis
    volumes:
      - ./configs:/app/configs
  
  redis:
    image: redis:7-alpine
    ports:
      - "6379:6379"
    volumes:
      - redis_data:/data

volumes:
  redis_data:
```

### Kubernetes Deployment

```yaml
# k8s-deployment.yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: tutorgpt
spec:
  replicas: 3
  selector:
    matchLabels:
      app: tutorgpt
  template:
    metadata:
      labels:
        app: tutorgpt
    spec:
      containers:
      - name: tutorgpt
        image: tutorgpt:latest
        ports:
        - containerPort: 5000
        env:
        - name: ENVIRONMENT
          value: "production"
        - name: REDIS_URL
          value: "redis://redis-service:6379/0"
        livenessProbe:
          httpGet:
            path: /health
            port: 5000
          initialDelaySeconds: 30
          periodSeconds: 10
        readinessProbe:
          httpGet:
            path: /health
            port: 5000
          initialDelaySeconds: 5
          periodSeconds: 5
```

## 📈 Performance Optimization

### Caching Strategy

1. **Multi-Level Caching**:
   - In-memory cache for frequently accessed data
   - Redis cache for shared data across instances
   - CDN caching for static assets

2. **Cache Invalidation**:
   - TTL-based expiration
   - Event-driven invalidation
   - Manual cache clearing for critical updates

### Database Optimization

1. **Connection Pooling**:
   - Reuse database connections
   - Configure appropriate pool sizes
   - Monitor connection usage

2. **Query Optimization**:
   - Use prepared statements
   - Implement query result caching
   - Monitor slow queries

### Async Processing

```python
# Example async task processing
from celery import Celery

celery_app = Celery('tutorgpt')

@celery_app.task
def generate_video_async(prompt, options):
    """Async video generation task"""
    result = video_generator.generate(prompt, **options)
    return result

# Usage
task = generate_video_async.delay(prompt, options)
result = task.get(timeout=300)  # 5 minute timeout
```

## 🔒 Security Best Practices

### Input Validation

- All user inputs are validated against JSON schemas
- HTML content is sanitized to prevent XSS
- SQL injection protection through parameterized queries
- File upload validation and scanning

### Authentication & Authorization

```python
# Example JWT authentication
from functools import wraps
from flask_jwt_extended import verify_jwt_in_request, get_jwt_identity

def require_auth(f):
    @wraps(f)
    def decorated_function(*args, **kwargs):
        verify_jwt_in_request()
        return f(*args, **kwargs)
    return decorated_function

@app.route('/api/protected')
@require_auth
def protected_endpoint():
    user_id = get_jwt_identity()
    return jsonify({'user_id': user_id})
```

### Security Headers

- Content Security Policy (CSP)
- HTTP Strict Transport Security (HSTS)
- X-Frame-Options
- X-Content-Type-Options
- X-XSS-Protection

## 📚 API Documentation

### Core Endpoints

#### Generate Content

```http
POST /api/generate
Content-Type: application/json

{
  "prompt": "Explain quantum physics",
  "mode": "video",
  "options": {
    "duration": 60,
    "style": "educational"
  }
}
```

**Response:**

```json
{
  "success": true,
  "result": {
    "content": "Generated content...",
    "media_url": "https://example.com/video.mp4",
    "metadata": {
      "duration": 58.5,
      "format": "mp4",
      "resolution": "1920x1080"
    }
  },
  "mode": "video",
  "duration": 12.3
}
```

#### Chat Interface

```http
POST /api/chat
Content-Type: application/json

{
  "message": "What is machine learning?",
  "context": [
    {"role": "user", "content": "Previous message"},
    {"role": "assistant", "content": "Previous response"}
  ],
  "options": {
    "temperature": 0.7,
    "max_tokens": 500
  }
}
```

## 🤝 Contributing

### Development Setup

1. **Clone the repository**:

```bash
git clone https://github.com/your-org/tutorgpt.git
cd tutorgpt
```

2. **Create virtual environment**:

```bash
python -m venv venv
source venv/bin/activate  # On Windows: venv\Scripts\activate
```

3. **Install dependencies**:

```bash
pip install -r requirements.txt
pip install -r requirements-dev.txt
```

4. **Set up pre-commit hooks**:

```bash
pre-commit install
```

### Code Quality Standards

- **Code Formatting**: Use `black` for Python code formatting
- **Linting**: Use `flake8` for code linting
- **Type Hints**: Use type hints for all function signatures
- **Documentation**: Document all public APIs and complex logic
- **Testing**: Maintain >90% test coverage

### Pull Request Process

1. Create a feature branch from `main`
2. Implement your changes with tests
3. Ensure all tests pass and coverage is maintained
4. Update documentation as needed
5. Submit a pull request with a clear description

## 📄 License

This project is licensed under the MIT License - see the [LICENSE](LICENSE) file for details.

## 🆘 Support

- **Documentation**: [Wiki](https://github.com/your-org/tutorgpt/wiki)
- **Issues**: [GitHub Issues](https://github.com/your-org/tutorgpt/issues)
- **Discussions**: [GitHub Discussions](https://github.com/your-org/tutorgpt/discussions)
- **Email**: support@tutorgpt.com

## 🗺️ Roadmap

### Version 2.1 (Current)
- ✅ Enhanced architecture with dependency injection
- ✅ Comprehensive monitoring and health checks
- ✅ Advanced rate limiting and circuit breakers
- ✅ Feature flags system
- ✅ Input validation and security improvements

### Version 2.2 (Planned)
- 🔄 GraphQL API support
- 🔄 Advanced caching strategies
- 🔄 Machine learning model versioning
- 🔄 Real-time collaboration features

### Version 3.0 (Future)
- 📋 Microservices architecture
- 📋 Kubernetes-native deployment
- 📋 Advanced analytics and insights
- 📋 Multi-tenant support

---

**Built with ❤️ by the TutorGPT Team**