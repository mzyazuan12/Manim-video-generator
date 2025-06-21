#!/usr/bin/env python3
"""
Configuration Management for TutorGPT

Centralized configuration handling with environment variable support,
validation, and different configuration profiles.
"""

import os
from dataclasses import dataclass, field
from typing import Dict, Optional
from enum import Enum

class Environment(Enum):
    """Environment types"""
    DEVELOPMENT = "development"
    PRODUCTION = "production"
    TESTING = "testing"

@dataclass
class APIConfig:
    """API-related configuration"""
    openrouter_api_key: str = field(default_factory=lambda: os.getenv('OPENROUTER_API_KEY', ''))
    openrouter_base_url: str = 'https://openrouter.ai/api/v1/chat/completions'
    request_timeout: int = 30
    max_retries: int = 3
    retry_delay: float = 1.0
    
    # Model configurations
    default_model: str = "agentica-org/deepcoder-14b-preview:free"
    fallback_models: list = field(default_factory=lambda: [
        "meta-llama/llama-3.1-8b-instruct:free",
        "microsoft/phi-3-mini-128k-instruct:free"
    ])
    
    def __post_init__(self):
        if not self.openrouter_api_key:
            raise ValueError("OpenRouter API key is required")

@dataclass
class RedisConfig:
    """Redis configuration"""
    url: str = field(default_factory=lambda: os.getenv('REDIS_URL', 'redis://localhost:6379/0'))
    max_connections: int = 20
    socket_timeout: float = 5.0
    socket_connect_timeout: float = 5.0
    retry_on_timeout: bool = True
    health_check_interval: int = 30

@dataclass
class CeleryConfig:
    """Celery configuration"""
    broker_url: str = field(default_factory=lambda: os.getenv('CELERY_BROKER_URL', 'redis://localhost:6379/0'))
    result_backend: str = field(default_factory=lambda: os.getenv('CELERY_RESULT_BACKEND', 'redis://localhost:6379/0'))
    task_serializer: str = 'json'
    accept_content: list = field(default_factory=lambda: ['json'])
    result_serializer: str = 'json'
    timezone: str = 'UTC'
    enable_utc: bool = True
    task_track_started: bool = True
    task_time_limit: int = 300  # 5 minutes
    task_soft_time_limit: int = 240  # 4 minutes
    worker_prefetch_multiplier: int = 1
    worker_max_tasks_per_child: int = 1000

@dataclass
class CacheConfig:
    """Cache configuration"""
    size_limit: int = 1000
    ttl_seconds: int = 3600  # 1 hour
    cleanup_interval: int = 300  # 5 minutes
    max_memory_mb: int = 512
    
    # Cache-specific limits
    main_cache_limit: int = 500
    decode_cache_limit: int = 200
    video_cache_limit: int = 100
    template_cache_limit: int = 200

@dataclass
class PerformanceConfig:
    """Performance-related configuration"""
    max_workers: int = 4
    thread_pool_size: int = 8
    process_pool_size: int = 2
    
    # Timeouts
    manim_timeout: int = 45
    ffmpeg_timeout: int = 30
    tts_timeout: int = 20
    
    # Memory management
    max_memory_usage_percent: float = 85.0
    gc_threshold: int = 100  # Requests before forcing GC
    
    # Monitoring
    monitoring_interval: int = 60  # seconds
    stats_retention_hours: int = 24

@dataclass
class AppConfig:
    """Application configuration"""
    name: str = 'tutorgpt'
    secret_key: str = field(default_factory=lambda: os.getenv('SECRET_KEY', 'dev-secret-key-change-in-production'))
    debug: bool = field(default_factory=lambda: os.getenv('DEBUG', 'False').lower() == 'true')
    host: str = field(default_factory=lambda: os.getenv('HOST', '0.0.0.0'))
    port: int = field(default_factory=lambda: int(os.getenv('PORT', '5000')))
    
    def __post_init__(self):
        if self.secret_key == 'dev-secret-key-change-in-production' and os.getenv('ENVIRONMENT', '').lower() == 'production':
            raise ValueError("Secret key must be set for production environment")

@dataclass
class SecurityConfig:
    """Security configuration"""
    # Rate limiting
    default_rate_limit: str = "100 per minute"
    generate_rate_limit: str = "10 per minute"
    async_rate_limit: str = "5 per minute"
    upload_rate_limit: str = "20 per minute"
    stream_rate_limit: str = "30 per minute"
    
    # File upload limits
    max_file_size_mb: int = 10
    max_upload_size: int = field(default_factory=lambda: 10 * 1024 * 1024)  # 10MB in bytes
    allowed_extensions: set = field(default_factory=lambda: {'.pdf', '.docx', '.png', '.jpeg', '.jpg'})
    allowed_origins: list = field(default_factory=lambda: ['*'])  # Restrict in production
    
    # Content filtering
    enable_content_filter: bool = True
    max_prompt_length: int = 10000
    
    # CORS settings
    cors_origins: list = field(default_factory=lambda: ['*'])  # Restrict in production
    cors_methods: list = field(default_factory=lambda: ['GET', 'POST', 'OPTIONS'])

@dataclass
class LoggingConfig:
    """Logging configuration"""
    level: str = field(default_factory=lambda: os.getenv('LOG_LEVEL', 'INFO'))
    format: str = '%(asctime)s - %(name)s - %(levelname)s - %(message)s'
    file_path: str = 'app.log'
    max_file_size_mb: int = 100
    backup_count: int = 5
    
    # Rich console logging
    enable_rich_logging: bool = True
    rich_tracebacks: bool = True
    
    # Structured logging
    enable_json_logging: bool = False
    log_requests: bool = True
    log_responses: bool = False  # Set to True for debugging

@dataclass
class MediaConfig:
    """Media processing configuration"""
    # Directory settings
    upload_dir: str = 'uploads'
    output_dir: str = 'output'
    temp_dir: str = 'temp'
    cache_dir: str = 'cache'
    
    # Audio settings
    audio_format: str = 'mp3'
    audio_bitrate: str = '128k'
    audio_sample_rate: int = 44100
    
    # Video settings
    video_format: str = 'mp4'
    video_quality: str = 'low'  # low, medium, high
    video_fps: int = 30
    video_resolution: str = '1280x720'
    
    # Subtitle settings
    subtitle_format: str = 'srt'
    subtitle_encoding: str = 'utf-8'
    
    # Language support
    supported_languages: dict = field(default_factory=lambda: {
        'en': 'English',
        'es': 'Spanish',
        'fr': 'French',
        'de': 'German',
        'it': 'Italian',
        'pt': 'Portuguese',
        'ru': 'Russian',
        'ja': 'Japanese',
        'ko': 'Korean',
        'zh': 'Chinese',
        'ar': 'Arabic',
        'hi': 'Hindi'
    })
    
    # TTS settings
    tts_speed: float = 1.0
    tts_voice_quality: str = 'standard'

@dataclass
class ManimConfig:
    """Manim-specific configuration"""
    quality: str = 'low_quality'  # low_quality, medium_quality, high_quality
    format: str = 'mp4'
    frame_rate: int = 30
    resolution: str = '1280x720'
    output_dir: str = 'media/videos'
    
    # Rendering options
    preview: bool = False
    show_progress_bar: bool = False
    verbosity: str = 'ERROR'  # DEBUG, INFO, WARNING, ERROR
    
    # Performance optimizations
    disable_caching: bool = False
    write_to_movie: bool = True
    save_last_frame: bool = False
    
    # Common fixes
    enable_auto_fix: bool = True
    fix_latex_errors: bool = True
    fix_syntax_errors: bool = True
    
    # Fallback settings
    use_fallback_on_error: bool = True
    max_fix_attempts: int = 3

class Config:
    """Main configuration class that combines all config sections"""
    
    def __init__(self, environment: Environment = None):
        self.environment = environment or self._detect_environment()
        
        # Initialize all configuration sections
        self.app = AppConfig()
        self.api = APIConfig()
        self.redis = RedisConfig()
        self.celery = CeleryConfig()
        self.cache = CacheConfig()
        self.performance = PerformanceConfig()
        self.security = SecurityConfig()
        self.logging = LoggingConfig()
        self.media = MediaConfig()
        self.manim = ManimConfig()
        
        # Apply environment-specific overrides
        self._apply_environment_overrides()
        
        # Validate configuration
        self._validate_config()
    
    def _detect_environment(self) -> Environment:
        """Detect environment from environment variables"""
        env_name = os.getenv('ENVIRONMENT', os.getenv('FLASK_ENV', 'development')).lower()
        
        if env_name in ['prod', 'production']:
            return Environment.PRODUCTION
        elif env_name in ['test', 'testing']:
            return Environment.TESTING
        else:
            return Environment.DEVELOPMENT
    
    def _apply_environment_overrides(self):
        """Apply environment-specific configuration overrides"""
        if self.environment == Environment.PRODUCTION:
            # Production overrides
            self.app.debug = False
            self.logging.level = 'WARNING'
            self.logging.log_responses = False
            allowed_origins = os.getenv('ALLOWED_ORIGINS', '')
            if allowed_origins:
                self.security.cors_origins = allowed_origins.split(',')
                self.security.allowed_origins = allowed_origins.split(',')
            self.cache.size_limit = 2000
            self.performance.max_workers = 8
            self.manim.quality = 'medium_quality'
            
        elif self.environment == Environment.TESTING:
            # Testing overrides
            self.app.debug = True
            self.logging.level = 'DEBUG'
            self.cache.size_limit = 100
            self.performance.max_workers = 2
            self.api.request_timeout = 10
            self.manim.timeout = 20
            
        else:  # Development
            # Development overrides
            self.app.debug = True
            self.logging.level = 'DEBUG'
            self.logging.log_responses = True
            self.security.enable_content_filter = False
            self.performance.monitoring_interval = 30
    
    def _validate_config(self):
        """Validate configuration values"""
        # Validate API configuration
        if not self.api.openrouter_api_key and self.environment != Environment.TESTING:
            raise ValueError("OpenRouter API key is required for non-testing environments")
        
        # Validate performance settings
        if self.performance.max_workers < 1:
            raise ValueError("max_workers must be at least 1")
        
        if self.cache.size_limit < 10:
            raise ValueError("cache size_limit must be at least 10")
        
        # Validate timeouts
        if self.performance.manim_timeout < 10:
            raise ValueError("manim_timeout must be at least 10 seconds")
    
    def get_temp_dir(self) -> str:
        """Get temporary directory path"""
        import tempfile
        return tempfile.mkdtemp(prefix=f"tutorgpt_{self.environment.value}_")
    
    def get_redis_config(self) -> Dict:
        """Get Redis configuration as dictionary"""
        return {
            'url': self.redis.url,
            'max_connections': self.redis.max_connections,
            'socket_timeout': self.redis.socket_timeout,
            'socket_connect_timeout': self.redis.socket_connect_timeout,
            'retry_on_timeout': self.redis.retry_on_timeout,
            'health_check_interval': self.redis.health_check_interval
        }
    
    def get_celery_config(self) -> Dict:
        """Get Celery configuration as dictionary"""
        return {
            'broker_url': self.celery.broker_url,
            'result_backend': self.celery.result_backend,
            'task_serializer': self.celery.task_serializer,
            'accept_content': self.celery.accept_content,
            'result_serializer': self.celery.result_serializer,
            'timezone': self.celery.timezone,
            'enable_utc': self.celery.enable_utc,
            'task_track_started': self.celery.task_track_started,
            'task_time_limit': self.celery.task_time_limit,
            'task_soft_time_limit': self.celery.task_soft_time_limit,
            'worker_prefetch_multiplier': self.celery.worker_prefetch_multiplier,
            'worker_max_tasks_per_child': self.celery.worker_max_tasks_per_child
        }
    
    def get_manim_command_args(self) -> list:
        """Get Manim command line arguments"""
        args = [
            '--format', self.manim.format,
            '--verbosity', self.manim.verbosity
        ]
        
        if self.manim.quality == 'low_quality':
            args.append('-ql')
        elif self.manim.quality == 'medium_quality':
            args.append('-qm')
        elif self.manim.quality == 'high_quality':
            args.append('-qh')
        
        if not self.manim.show_progress_bar:
            args.extend(['--progress_bar', 'none'])
        
        if self.manim.preview:
            args.append('-p')
        
        return args
    
    def is_development(self) -> bool:
        """Check if running in development environment"""
        return self.environment == Environment.DEVELOPMENT
    
    def is_production(self) -> bool:
        """Check if running in production environment"""
        return self.environment == Environment.PRODUCTION
    
    def is_testing(self) -> bool:
        """Check if running in testing environment"""
        return self.environment == Environment.TESTING
    
    def __repr__(self) -> str:
        return f"Config(environment={self.environment.value})"

# Global configuration instance
_config_instance = None

def get_config() -> Config:
    """Get global configuration instance (singleton pattern)"""
    global _config_instance
    if _config_instance is None:
        _config_instance = Config()
    return _config_instance

def reload_config() -> Config:
    """Reload configuration (useful for testing)"""
    global _config_instance
    _config_instance = None
    return get_config()

# Environment-specific configuration loading
def load_config_from_file(file_path: str) -> Config:
    """Load configuration from a file (JSON or YAML)"""
    import json
    from pathlib import Path
    
    config_file = Path(file_path)
    if not config_file.exists():
        raise FileNotFoundError(f"Configuration file not found: {file_path}")
    
    with open(config_file, 'r') as f:
        if file_path.endswith('.json'):
            config_data = json.load(f)
        elif file_path.endswith(('.yml', '.yaml')):
            try:
                import yaml
                config_data = yaml.safe_load(f)
            except ImportError:
                raise ImportError("PyYAML is required to load YAML configuration files")
        else:
            raise ValueError("Configuration file must be JSON or YAML")
    
    # Apply configuration data to environment variables
    for key, value in config_data.items():
        if isinstance(value, dict):
            for sub_key, sub_value in value.items():
                env_key = f"{key.upper()}_{sub_key.upper()}"
                os.environ[env_key] = str(sub_value)
        else:
            os.environ[key.upper()] = str(value)
    
    return Config()

if __name__ == '__main__':
    # Example usage and validation
    config = get_config()
    print(f"Configuration loaded for {config.environment.value} environment")
    print(f"API Key configured: {'Yes' if config.api.openrouter_api_key else 'No'}")
    print(f"Redis URL: {config.redis.url}")
    print(f"Cache size limit: {config.cache.size_limit}")
    print(f"Max workers: {config.performance.max_workers}")
    print(f"Manim quality: {config.manim.quality}")