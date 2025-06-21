# Video Generator - Performance Optimized

A high-performance video generation service with advanced optimizations for production deployment. This system generates educational videos using Manim animations with AI-powered content generation.

## 🚀 Performance Optimizations

### Core Improvements
- **Redis-backed Rate Limiting**: Distributed rate limiting for scalability
- **Celery Task Queue**: Asynchronous video generation with Redis broker
- **Exponential Backoff**: Robust API retry logic for OpenRouter calls
- **Dynamic Quality Settings**: Configurable Manim rendering quality
- **Optimized FFmpeg**: Production-ready video/audio merging
- **Memory Management**: Automatic cleanup and resource monitoring
- **Health Monitoring**: Comprehensive system health checks

### Architecture
```
┌─────────────────┐    ┌─────────────────┐    ┌─────────────────┐
│   Flask Web     │    │   Redis Cache   │    │  Celery Workers │
│   Application   │◄──►│   & Broker      │◄──►│   (Video Gen)   │
└─────────────────┘    └─────────────────┘    └─────────────────┘
         │                       │                       │
         ▼                       ▼                       ▼
┌─────────────────┐    ┌─────────────────┐    ┌─────────────────┐
│   Rate Limiting │    │   Task Queue    │    │   File Cleanup  │
│   & Monitoring  │    │   Management    │    │   & Monitoring  │
└─────────────────┘    └─────────────────┘    └─────────────────┘
```

## 📋 Prerequisites

### System Requirements
- Python 3.11+
- Redis Server
- FFmpeg
- LaTeX (for mathematical expressions)
- 4GB+ RAM (recommended)
- 2+ CPU cores

### macOS Installation
```bash
# Install Homebrew dependencies
brew install redis ffmpeg
brew install --cask mactex  # For LaTeX support

# Start Redis
brew services start redis
```

### Ubuntu Installation
```bash
# Install system dependencies
sudo apt-get update
sudo apt-get install redis-server ffmpeg texlive-full

# Start Redis
sudo systemctl start redis
sudo systemctl enable redis
```

## 🛠️ Quick Start

### 1. Environment Setup
```bash
# Clone and navigate to project
cd project-directory

# Install Python dependencies
pip install -r requirements_video.txt

# Copy environment template
cp .env.example .env
```

### 2. Configuration
Edit `.env` file with your settings:
```env
# Required: OpenRouter API Key
OPENROUTER_API_KEY=your_api_key_here

# Redis Configuration
REDIS_URL=redis://localhost:6379/0

# Performance Settings
MANIM_QUALITY=medium          # low, medium, high, production
MANIM_TIMEOUT=180             # Manim rendering timeout (seconds)
FFMPEG_TIMEOUT=120            # FFmpeg processing timeout (seconds)

# Flask Configuration
FLASK_ENV=production
FLASK_DEBUG=False
```

### 3. Production Deployment
```bash
# Make scripts executable
chmod +x deploy.sh stop.sh

# Start all services
./deploy.sh
```

### 4. Manual Startup (Development)
```bash
# Terminal 1: Start Celery Worker
celery -A celery_worker worker --loglevel=info --concurrency=2

# Terminal 2: Start Celery Beat (optional)
celery -A celery_worker beat --loglevel=info

# Terminal 3: Start Flask App
python app.py
```

## 🐳 Docker Deployment

### Using Docker Compose
```bash
# Build and start all services
docker-compose up -d

# View logs
docker-compose logs -f

# Stop services
docker-compose down
```

### Services Included
- **Web Application**: Flask app on port 5000
- **Redis**: Cache and message broker on port 6379
- **Celery Worker**: Background video generation
- **Celery Beat**: Scheduled task management
- **Flower**: Task monitoring on port 5555

## 📊 Monitoring & Health Checks

### Health Check Endpoint
```bash
curl http://localhost:5000/api/health
```

Response includes:
- Redis connectivity
- Celery worker status
- System resources (CPU, memory, disk)
- Service uptime

### Flower Monitoring
Access Celery task monitoring at: `http://localhost:5555`

### Log Files
- Application logs: `logs/app.log`
- Celery worker: `logs/celery_worker.log`
- Celery beat: `logs/celery_beat.log`
- Flower: `logs/flower.log`

## 🔧 API Endpoints

### Synchronous Video Generation
```bash
POST /api/generate
Content-Type: application/json

{
  "prompt": "Explain calculus derivatives",
  "mode": "video",
  "voice": "en",
  "style": "educational"
}
```

### Asynchronous Video Generation
```bash
# Start async generation
POST /api/generate-async
# Returns: {"task_id": "uuid-string"}

# Check task status
GET /api/task-status/{task_id}
# Returns: {"status": "PENDING|SUCCESS|FAILURE", "result": "..."}
```

### Voice Chat
```bash
POST /api/voice
Content-Type: application/json

{
  "message": "What is machine learning?",
  "voice": "en"
}
```

## ⚡ Performance Tuning

### Environment Variables
```env
# Manim Rendering
MANIM_QUALITY=low              # Faster rendering
MANIM_TIMEOUT=300              # Longer timeout for complex scenes

# FFmpeg Processing
FFMPEG_TIMEOUT=180             # Video merging timeout

# Celery Configuration
CELERY_WORKER_CONCURRENCY=4    # Number of worker processes
CELERY_TASK_TIME_LIMIT=1800    # Task timeout (30 minutes)

# Redis Configuration
REDIS_MAX_CONNECTIONS=20       # Connection pool size
```

### Quality Settings
- **low**: `-ql` - Fastest rendering, lower quality
- **medium**: `-qm` - Balanced quality/speed (default)
- **high**: `-qh` - High quality, slower rendering
- **production**: `-qk` - Highest quality, slowest

### Resource Optimization
- **CPU**: Celery workers use all available cores
- **Memory**: Workers restart after 50 tasks to prevent leaks
- **Storage**: Automatic cleanup of temporary files
- **Network**: Connection pooling and retry logic

## 🔒 Security Considerations

### API Rate Limiting
- Default: 100 requests per hour per IP
- Configurable via Redis-backed storage
- Distributed across multiple instances

### Environment Security
```bash
# Secure file permissions
chmod 600 .env

# Use environment-specific API keys
# Never commit secrets to version control
```

## 🐛 Troubleshooting

### Common Issues

#### Redis Connection Failed
```bash
# Check Redis status
redis-cli ping

# Restart Redis (macOS)
brew services restart redis

# Restart Redis (Ubuntu)
sudo systemctl restart redis
```

#### Manim Rendering Timeout
```bash
# Increase timeout in .env
MANIM_TIMEOUT=300

# Use lower quality for faster rendering
MANIM_QUALITY=low
```

#### FFmpeg Not Found
```bash
# Install FFmpeg (macOS)
brew install ffmpeg

# Install FFmpeg (Ubuntu)
sudo apt-get install ffmpeg
```

#### LaTeX Errors
```bash
# Install full LaTeX distribution (macOS)
brew install --cask mactex

# Install LaTeX (Ubuntu)
sudo apt-get install texlive-full
```

### Debug Mode
```bash
# Enable debug logging
export FLASK_DEBUG=True
export CELERY_LOG_LEVEL=DEBUG

# Run with verbose output
python app.py --debug
```

## 📈 Scaling

### Horizontal Scaling
```bash
# Add more Celery workers
celery -A celery_worker worker --concurrency=4 --hostname=worker2@%h

# Scale with Docker
docker-compose up --scale celery_worker=3
```

### Load Balancing
- Use nginx or HAProxy for web tier
- Redis Cluster for cache scaling
- Separate queues for different task types

## 🤝 Contributing

1. Fork the repository
2. Create feature branch: `git checkout -b feature/optimization`
3. Commit changes: `git commit -am 'Add performance optimization'`
4. Push to branch: `git push origin feature/optimization`
5. Submit pull request

## 📄 License

MIT License - see LICENSE file for details

## 🆘 Support

For issues and questions:
1. Check the troubleshooting section
2. Review logs in `logs/` directory
3. Open GitHub issue with:
   - System information
   - Error logs
   - Steps to reproduce

---

**Built with ❤️ for high-performance video generation**# project6
