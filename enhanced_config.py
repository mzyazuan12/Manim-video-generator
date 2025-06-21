#!/usr/bin/env python3
"""
Enhanced Configuration Management for TutorGPT

Provides environment-specific configurations, validation,
and dynamic configuration management.
"""

import os
import json
import yaml
import logging
from typing import Dict, Any, Optional, List, Union, Type
from dataclasses import dataclass, field
from pathlib import Path
from enum import Enum
from datetime import datetime, timezone

from interfaces import IConfigurable
from validation import ValidationError, Validator

logger = logging.getLogger(__name__)

class Environment(Enum):
    """Application environments"""
    DEVELOPMENT = "development"
    TESTING = "testing"
    STAGING = "staging"
    PRODUCTION = "production"

class ConfigFormat(Enum):
    """Configuration file formats"""
    JSON = "json"
    YAML = "yaml"
    ENV = "env"

@dataclass
class ConfigSchema:
    """Configuration schema definition"""
    name: str
    type: Type
    required: bool = True
    default: Any = None
    description: str = ""
    validator: Optional[callable] = None
    environment_specific: bool = False
    sensitive: bool = False  # For secrets/passwords
    
    def validate(self, value: Any) -> Any:
        """Validate configuration value"""
        if value is None and self.required:
            raise ValidationError(f"Required configuration '{self.name}' is missing")
        
        if value is None:
            return self.default
        
        # Type validation
        if not isinstance(value, self.type):
            try:
                value = self.type(value)
            except (ValueError, TypeError) as e:
                raise ValidationError(f"Invalid type for '{self.name}': {e}")
        
        # Custom validation
        if self.validator and not self.validator(value):
            raise ValidationError(f"Validation failed for '{self.name}'")
        
        return value

class ConfigurationManager(IConfigurable):
    """Enhanced configuration manager"""
    
    def __init__(self, environment: Optional[Environment] = None,
                 config_dir: Optional[str] = None):
        self.environment = environment or self._detect_environment()
        self.config_dir = Path(config_dir or "config")
        self.config_data: Dict[str, Any] = {}
        self.schema: Dict[str, ConfigSchema] = {}
        self.watchers: List[callable] = []
        self.last_modified: Dict[str, datetime] = {}
        
        # Define configuration schema
        self._define_schema()
        
        # Load configurations
        self._load_configurations()
        
        logger.info(f"Configuration manager initialized for {self.environment.value} environment")
    
    def _detect_environment(self) -> Environment:
        """Detect current environment"""
        env_name = os.getenv("TUTORGPT_ENV", "development").lower()
        
        try:
            return Environment(env_name)
        except ValueError:
            logger.warning(f"Unknown environment '{env_name}', defaulting to development")
            return Environment.DEVELOPMENT
    
    def _define_schema(self) -> None:
        """Define configuration schema"""
        # API Configuration
        self.schema.update({
            "api.host": ConfigSchema(
                name="api.host",
                type=str,
                default="127.0.0.1",
                description="API server host"
            ),
            "api.port": ConfigSchema(
                name="api.port",
                type=int,
                default=5000,
                description="API server port",
                validator=lambda x: 1 <= x <= 65535
            ),
            "api.debug": ConfigSchema(
                name="api.debug",
                type=bool,
                default=False,
                description="Enable debug mode",
                environment_specific=True
            ),
            "api.secret_key": ConfigSchema(
                name="api.secret_key",
                type=str,
                required=True,
                description="Flask secret key",
                sensitive=True
            ),
            
            # LLM Configuration
            "llm.default_model": ConfigSchema(
                name="llm.default_model",
                type=str,
                default="agentica-org/deepcoder-14b-preview:free",
                description="Default LLM model"
            ),
            "llm.fallback_models": ConfigSchema(
                name="llm.fallback_models",
                type=list,
                default=["openai/gpt-3.5-turbo"],
                description="Fallback LLM models"
            ),
            "llm.timeout": ConfigSchema(
                name="llm.timeout",
                type=int,
                default=30,
                description="LLM request timeout in seconds",
                validator=lambda x: x > 0
            ),
            "llm.max_retries": ConfigSchema(
                name="llm.max_retries",
                type=int,
                default=3,
                description="Maximum retry attempts",
                validator=lambda x: x >= 0
            ),
            "llm.api_key": ConfigSchema(
                name="llm.api_key",
                type=str,
                required=False,
                description="LLM API key",
                sensitive=True
            ),
            
            # Redis Configuration
            "redis.host": ConfigSchema(
                name="redis.host",
                type=str,
                default="localhost",
                description="Redis server host"
            ),
            "redis.port": ConfigSchema(
                name="redis.port",
                type=int,
                default=6379,
                description="Redis server port",
                validator=lambda x: 1 <= x <= 65535
            ),
            "redis.db": ConfigSchema(
                name="redis.db",
                type=int,
                default=0,
                description="Redis database number",
                environment_specific=True
            ),
            "redis.password": ConfigSchema(
                name="redis.password",
                type=str,
                required=False,
                description="Redis password",
                sensitive=True
            ),
            
            # Cache Configuration
            "cache.default_ttl": ConfigSchema(
                name="cache.default_ttl",
                type=int,
                default=3600,
                description="Default cache TTL in seconds",
                validator=lambda x: x > 0
            ),
            "cache.max_size": ConfigSchema(
                name="cache.max_size",
                type=int,
                default=1000,
                description="Maximum cache size",
                validator=lambda x: x > 0
            ),
            
            # Performance Configuration
            "performance.max_workers": ConfigSchema(
                name="performance.max_workers",
                type=int,
                default=4,
                description="Maximum worker threads",
                validator=lambda x: x > 0
            ),
            "performance.request_timeout": ConfigSchema(
                name="performance.request_timeout",
                type=int,
                default=300,
                description="Request timeout in seconds",
                validator=lambda x: x > 0
            ),
            
            # Monitoring Configuration
            "monitoring.enabled": ConfigSchema(
                name="monitoring.enabled",
                type=bool,
                default=True,
                description="Enable monitoring"
            ),
            "monitoring.metrics_interval": ConfigSchema(
                name="monitoring.metrics_interval",
                type=int,
                default=30,
                description="Metrics collection interval in seconds",
                validator=lambda x: x > 0
            ),
            
            # Security Configuration
            "security.rate_limit_per_minute": ConfigSchema(
                name="security.rate_limit_per_minute",
                type=int,
                default=60,
                description="Rate limit per minute",
                validator=lambda x: x > 0
            ),
            "security.max_request_size": ConfigSchema(
                name="security.max_request_size",
                type=int,
                default=16 * 1024 * 1024,  # 16MB
                description="Maximum request size in bytes",
                validator=lambda x: x > 0
            ),
            
            # Feature Flags
            "features.video_generation": ConfigSchema(
                name="features.video_generation",
                type=bool,
                default=True,
                description="Enable video generation feature"
            ),
            "features.audio_generation": ConfigSchema(
                name="features.audio_generation",
                type=bool,
                default=True,
                description="Enable audio generation feature"
            ),
            "features.async_processing": ConfigSchema(
                name="features.async_processing",
                type=bool,
                default=True,
                description="Enable async processing"
            )
        })
    
    def _load_configurations(self) -> None:
        """Load configurations from multiple sources"""
        # Load base configuration
        self._load_config_file("base")
        
        # Load environment-specific configuration
        self._load_config_file(self.environment.value)
        
        # Load local overrides (not in version control)
        self._load_config_file("local", required=False)
        
        # Load from environment variables
        self._load_from_environment()
        
        # Validate all configurations
        self._validate_configurations()
    
    def _load_config_file(self, name: str, required: bool = True) -> None:
        """Load configuration from file"""
        for format_type in [ConfigFormat.YAML, ConfigFormat.JSON]:
            file_path = self.config_dir / f"{name}.{format_type.value}"
            
            if file_path.exists():
                try:
                    with open(file_path, 'r') as f:
                        if format_type == ConfigFormat.YAML:
                            data = yaml.safe_load(f)
                        else:
                            data = json.load(f)
                    
                    self._merge_config(data)
                    self.last_modified[str(file_path)] = datetime.fromtimestamp(
                        file_path.stat().st_mtime, tz=timezone.utc
                    )
                    
                    logger.debug(f"Loaded configuration from {file_path}")
                    return
                    
                except Exception as e:
                    logger.error(f"Error loading config file {file_path}: {e}")
                    if required:
                        raise
        
        if required:
            logger.warning(f"No configuration file found for '{name}'")
    
    def _load_from_environment(self) -> None:
        """Load configuration from environment variables"""
        prefix = "TUTORGPT_"
        
        for key, value in os.environ.items():
            if key.startswith(prefix):
                config_key = key[len(prefix):].lower().replace("_", ".")
                
                # Try to parse as JSON first, then as string
                try:
                    parsed_value = json.loads(value)
                except json.JSONDecodeError:
                    parsed_value = value
                
                self._set_nested_value(self.config_data, config_key, parsed_value)
                logger.debug(f"Loaded config from environment: {config_key}")
    
    def _merge_config(self, new_config: Dict[str, Any]) -> None:
        """Merge new configuration with existing"""
        def merge_dict(target: Dict[str, Any], source: Dict[str, Any]) -> None:
            for key, value in source.items():
                if key in target and isinstance(target[key], dict) and isinstance(value, dict):
                    merge_dict(target[key], value)
                else:
                    target[key] = value
        
        merge_dict(self.config_data, new_config)
    
    def _set_nested_value(self, data: Dict[str, Any], key: str, value: Any) -> None:
        """Set nested dictionary value using dot notation"""
        keys = key.split(".")
        current = data
        
        for k in keys[:-1]:
            if k not in current:
                current[k] = {}
            current = current[k]
        
        current[keys[-1]] = value
    
    def _get_nested_value(self, data: Dict[str, Any], key: str, default: Any = None) -> Any:
        """Get nested dictionary value using dot notation"""
        keys = key.split(".")
        current = data
        
        try:
            for k in keys:
                current = current[k]
            return current
        except (KeyError, TypeError):
            return default
    
    def _validate_configurations(self) -> None:
        """Validate all configurations against schema"""
        errors = []
        
        for key, schema in self.schema.items():
            try:
                value = self._get_nested_value(self.config_data, key)
                validated_value = schema.validate(value)
                self._set_nested_value(self.config_data, key, validated_value)
            except ValidationError as e:
                errors.append(str(e))
        
        if errors:
            raise ValidationError(f"Configuration validation failed: {'; '.join(errors)}")
    
    # IConfigurable implementation
    def get(self, key: str, default: Any = None) -> Any:
        """Get configuration value"""
        return self._get_nested_value(self.config_data, key, default)
    
    def set(self, key: str, value: Any) -> None:
        """Set configuration value"""
        # Validate against schema if exists
        if key in self.schema:
            value = self.schema[key].validate(value)
        
        self._set_nested_value(self.config_data, key, value)
        
        # Notify watchers
        for watcher in self.watchers:
            try:
                watcher(key, value)
            except Exception as e:
                logger.error(f"Error in config watcher: {e}")
    
    def has(self, key: str) -> bool:
        """Check if configuration key exists"""
        return self._get_nested_value(self.config_data, key) is not None
    
    def get_all(self) -> Dict[str, Any]:
        """Get all configuration values"""
        return self.config_data.copy()
    
    def reload(self) -> None:
        """Reload configuration from sources"""
        logger.info("Reloading configuration")
        self.config_data.clear()
        self._load_configurations()
    
    def add_watcher(self, watcher: callable) -> None:
        """Add configuration change watcher"""
        self.watchers.append(watcher)
    
    def remove_watcher(self, watcher: callable) -> None:
        """Remove configuration change watcher"""
        if watcher in self.watchers:
            self.watchers.remove(watcher)
    
    # Additional methods
    def get_environment(self) -> Environment:
        """Get current environment"""
        return self.environment
    
    def is_development(self) -> bool:
        """Check if running in development environment"""
        return self.environment == Environment.DEVELOPMENT
    
    def is_production(self) -> bool:
        """Check if running in production environment"""
        return self.environment == Environment.PRODUCTION
    
    def get_sensitive_keys(self) -> List[str]:
        """Get list of sensitive configuration keys"""
        return [key for key, schema in self.schema.items() if schema.sensitive]
    
    def export_config(self, include_sensitive: bool = False, 
                     format_type: ConfigFormat = ConfigFormat.JSON) -> str:
        """Export configuration to string"""
        config_copy = self.config_data.copy()
        
        if not include_sensitive:
            sensitive_keys = self.get_sensitive_keys()
            for key in sensitive_keys:
                self._set_nested_value(config_copy, key, "[REDACTED]")
        
        if format_type == ConfigFormat.JSON:
            return json.dumps(config_copy, indent=2, default=str)
        elif format_type == ConfigFormat.YAML:
            return yaml.dump(config_copy, default_flow_style=False)
        else:
            raise ValueError(f"Unsupported format: {format_type}")
    
    def save_config(self, file_path: str, include_sensitive: bool = False,
                   format_type: Optional[ConfigFormat] = None) -> None:
        """Save configuration to file"""
        if format_type is None:
            # Detect format from file extension
            ext = Path(file_path).suffix.lower()
            if ext == ".json":
                format_type = ConfigFormat.JSON
            elif ext in [".yaml", ".yml"]:
                format_type = ConfigFormat.YAML
            else:
                format_type = ConfigFormat.JSON
        
        config_str = self.export_config(include_sensitive, format_type)
        
        with open(file_path, 'w') as f:
            f.write(config_str)
        
        logger.info(f"Configuration saved to {file_path}")
    
    def validate_schema(self) -> Dict[str, Any]:
        """Validate configuration schema"""
        validation_results = {
            "valid": True,
            "errors": [],
            "warnings": []
        }
        
        for key, schema in self.schema.items():
            try:
                value = self._get_nested_value(self.config_data, key)
                schema.validate(value)
            except ValidationError as e:
                validation_results["valid"] = False
                validation_results["errors"].append({
                    "key": key,
                    "error": str(e)
                })
        
        # Check for unknown configuration keys
        def check_unknown_keys(data: Dict[str, Any], prefix: str = "") -> None:
            for key, value in data.items():
                full_key = f"{prefix}.{key}" if prefix else key
                
                if isinstance(value, dict):
                    check_unknown_keys(value, full_key)
                elif full_key not in self.schema:
                    validation_results["warnings"].append({
                        "key": full_key,
                        "warning": "Unknown configuration key"
                    })
        
        check_unknown_keys(self.config_data)
        
        return validation_results
    
    def health_check(self) -> Dict[str, Any]:
        """Get configuration health status"""
        validation_results = self.validate_schema()
        
        return {
            "environment": self.environment.value,
            "config_files_loaded": len(self.last_modified),
            "total_configurations": len(self.schema),
            "validation": validation_results,
            "watchers": len(self.watchers),
            "last_reload": datetime.now(timezone.utc).isoformat()
        }

# Global configuration manager
_config_manager: Optional[ConfigurationManager] = None

def get_config(environment: Optional[Environment] = None,
              config_dir: Optional[str] = None) -> ConfigurationManager:
    """Get the global configuration manager"""
    global _config_manager
    
    if _config_manager is None:
        _config_manager = ConfigurationManager(environment, config_dir)
    
    return _config_manager

# Convenience functions
def get_config_value(key: str, default: Any = None) -> Any:
    """Get configuration value"""
    return get_config().get(key, default)

def set_config_value(key: str, value: Any) -> None:
    """Set configuration value"""
    get_config().set(key, value)

def is_feature_enabled(feature_name: str) -> bool:
    """Check if feature is enabled"""
    return get_config().get(f"features.{feature_name}", False)

def get_environment() -> Environment:
    """Get current environment"""
    return get_config().get_environment()

# Configuration decorators
def require_config(config_key: str, default: Any = None):
    """Decorator to ensure configuration is available"""
    def decorator(func):
        def wrapper(*args, **kwargs):
            config_value = get_config_value(config_key, default)
            if config_value is None:
                raise ValueError(f"Required configuration '{config_key}' is not set")
            return func(*args, **kwargs)
        return wrapper
    return decorator

def config_dependent(config_key: str, enabled_value: Any = True):
    """Decorator to make function dependent on configuration"""
    def decorator(func):
        def wrapper(*args, **kwargs):
            config_value = get_config_value(config_key)
            if config_value != enabled_value:
                raise ValueError(f"Function requires '{config_key}' to be '{enabled_value}'")
            return func(*args, **kwargs)
        return wrapper
    return decorator