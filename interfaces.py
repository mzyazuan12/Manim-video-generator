#!/usr/bin/env python3
"""
Interface Definitions for TutorGPT

Defines abstract base classes and protocols for dependency injection
and loose coupling between components.
"""

from abc import ABC, abstractmethod
from typing import Dict, Any, Optional, List, Union, Protocol, runtime_checkable, Tuple
from dataclasses import dataclass
from enum import Enum

# Core interfaces

@runtime_checkable
class IConfigurable(Protocol):
    """Protocol for configurable components"""
    
    def configure(self, config: Dict[str, Any]) -> None:
        """Configure the component with given settings"""
        ...

@runtime_checkable
class IHealthCheckable(Protocol):
    """Protocol for components that support health checks"""
    
    def health_check(self) -> Dict[str, Any]:
        """Return health status information"""
        ...

@runtime_checkable
class IMetricsProvider(Protocol):
    """Protocol for components that provide metrics"""
    
    def get_metrics(self) -> Dict[str, Any]:
        """Return component metrics"""
        ...

class ILLMService(ABC):
    """Interface for LLM service implementations"""
    
    @abstractmethod
    def generate_content(self, prompt: str, mode: str, **kwargs) -> Dict[str, Any]:
        """Generate content using the LLM"""
        pass
    
    @abstractmethod
    def generate_structured_content(self, prompt: str, mode: str, **kwargs) -> Dict[str, Any]:
        """Generate structured content with validation"""
        pass
    
    @abstractmethod
    def health_check(self) -> Dict[str, Any]:
        """Check service health"""
        pass

class ICacheManager(ABC):
    """Interface for cache management"""
    
    @abstractmethod
    def get(self, key: str) -> Optional[Any]:
        """Get value from cache"""
        pass
    
    @abstractmethod
    def set(self, key: str, value: Any, ttl: Optional[int] = None) -> bool:
        """Set value in cache"""
        pass
    
    @abstractmethod
    def delete(self, key: str) -> bool:
        """Delete value from cache"""
        pass
    
    @abstractmethod
    def clear(self) -> bool:
        """Clear all cache entries"""
        pass

class IMediaProcessor(ABC):
    """Interface for media processing"""
    
    @abstractmethod
    def process_video(self, input_path: str, output_path: str, **kwargs) -> Dict[str, Any]:
        """Process video file"""
        pass
    
    @abstractmethod
    def generate_audio(self, text: str, output_path: str, **kwargs) -> Dict[str, Any]:
        """Generate audio from text"""
        pass
    
    @abstractmethod
    def merge_audio_video(self, video_path: str, audio_path: str, output_path: str) -> Dict[str, Any]:
        """Merge audio and video"""
        pass

class IManimRenderer(ABC):
    """Interface for Manim rendering"""
    
    @abstractmethod
    def render_scene(self, code: str, output_dir: str, **kwargs) -> Dict[str, Any]:
        """Render Manim scene"""
        pass
    
    @abstractmethod
    def validate_code(self, code: str) -> Dict[str, Any]:
        """Validate Manim code"""
        pass

class IPerformanceMonitor(ABC):
    """Interface for performance monitoring"""
    
    @abstractmethod
    def record_metric(self, name: str, value: float, tags: Optional[Dict[str, str]] = None) -> None:
        """Record a metric"""
        pass
    
    @abstractmethod
    def record_request(self, duration: float, success: bool = True) -> None:
        """Record request metrics"""
        pass
    
    @abstractmethod
    def get_stats(self) -> Dict[str, Any]:
        """Get performance statistics"""
        pass

class IErrorHandler(ABC):
    """Interface for error handling"""
    
    @abstractmethod
    def handle_error(self, error: Exception, context: Optional[Dict[str, Any]] = None) -> Dict[str, Any]:
        """Handle an error and return response"""
        pass
    
    @abstractmethod
    def log_error(self, error: Exception, context: Optional[Dict[str, Any]] = None) -> None:
        """Log an error"""
        pass

# Service locator pattern

class IServiceContainer(ABC):
    """Interface for dependency injection container"""
    
    @abstractmethod
    def register(self, interface: type, implementation: type, singleton: bool = True) -> None:
        """Register a service implementation"""
        pass
    
    @abstractmethod
    def register_instance(self, interface: type, instance: Any) -> None:
        """Register a service instance"""
        pass
    
    @abstractmethod
    def resolve(self, interface: type) -> Any:
        """Resolve a service instance"""
        pass
    
    @abstractmethod
    def is_registered(self, interface: type) -> bool:
        """Check if service is registered"""
        pass

# Event system interfaces

class IEventPublisher(ABC):
    """Interface for event publishing"""
    
    @abstractmethod
    def publish(self, event_type: str, data: Dict[str, Any]) -> None:
        """Publish an event"""
        pass

class IEventSubscriber(ABC):
    """Interface for event subscription"""
    
    @abstractmethod
    def subscribe(self, event_type: str, handler: callable) -> None:
        """Subscribe to an event"""
        pass
    
    @abstractmethod
    def unsubscribe(self, event_type: str, handler: callable) -> None:
        """Unsubscribe from an event"""
        pass

# Circuit breaker interface

class ICircuitBreaker(ABC):
    """Interface for circuit breaker pattern"""
    
    @abstractmethod
    def call(self, func: callable, *args, **kwargs) -> Any:
        """Execute function with circuit breaker protection"""
        pass
    
    @abstractmethod
    def get_state(self) -> str:
        """Get current circuit breaker state"""
        pass
    
    @abstractmethod
    def reset(self) -> None:
        """Reset circuit breaker"""
        pass

# Rate limiter interface

class IRateLimiter(IConfigurable):
    """Interface for rate limiting functionality"""
    
    @abstractmethod
    def check_rate_limit(self, key: str, tier: str = 'default') -> Tuple[bool, Dict[str, Any]]:
        """Check if a request exceeds the rate limit
        
        Args:
            key: The identifier for rate limiting (e.g., IP address, user ID)
            tier: The rate limit tier to apply
            
        Returns:
            Tuple of (is_allowed, limit_info)
        """
        pass
    
    @abstractmethod
    def register_request(self, key: str, tier: str = 'default') -> None:
        """Register a request against the rate limit
        
        Args:
            key: The identifier for rate limiting
            tier: The rate limit tier to apply
        """
        pass


class IChatService(IConfigurable):
    """Interface for chat functionality"""
    
    @abstractmethod
    def create_session(self, user_id: Optional[str] = None) -> Any:
        """Create a new chat session
        
        Args:
            user_id: Optional user identifier
            
        Returns:
            Chat session object
        """
        pass
    
    @abstractmethod
    def get_session(self, session_id: str) -> Optional[Any]:
        """Get a chat session by ID
        
        Args:
            session_id: The session identifier
            
        Returns:
            Chat session object or None if not found
        """
        pass
    
    @abstractmethod
    def delete_session(self, session_id: str) -> bool:
        """Delete a chat session
        
        Args:
            session_id: The session identifier
            
        Returns:
            True if deleted, False if not found
        """
        pass
    
    @abstractmethod
    def send_message(self, session_id: str, content: str) -> Tuple[Optional[Any], Optional[str]]:
        """Send a user message and get AI response
        
        Args:
            session_id: The session identifier
            content: The message content
            
        Returns:
            Tuple of (message_object, error_message)
        """
        pass
    
    @abstractmethod
    def get_session_list(self, user_id: Optional[str] = None) -> List[Dict[str, Any]]:
        """Get list of sessions, optionally filtered by user ID
        
        Args:
            user_id: Optional user identifier to filter by
            
        Returns:
            List of session summaries
        """
        pass


class IValidator(IConfigurable):
    """Interface for input validation"""
    
    @abstractmethod
    def validate(self, data: Any, schema_name: str) -> Tuple[bool, Optional[str], Optional[Dict[str, Any]]]:
        """Validate input data against a schema
        
        Args:
            data: The data to validate
            schema_name: The name of the validation schema to use
            
        Returns:
            Tuple of (is_valid, error_message, validated_data)
        """
        pass
    
    @abstractmethod
    def sanitize(self, data: Any, sanitize_type: str) -> Any:
        """Sanitize input data
        
        Args:
            data: The data to sanitize
            sanitize_type: The type of sanitization to apply
            
        Returns:
            Sanitized data
        """
        pass


class IFeatureFlags(IConfigurable):
    """Interface for feature flag management"""
    
    @abstractmethod
    def is_enabled(self, flag_name: str, context: Dict[str, Any] = None) -> bool:
        """Check if a feature flag is enabled
        
        Args:
            flag_name: The name of the feature flag
            context: Additional context for flag evaluation
            
        Returns:
            True if the feature is enabled, False otherwise
        """
        pass
    
    @abstractmethod
    def get_variant(self, flag_name: str, context: Dict[str, Any] = None) -> str:
        """Get the active variant for a feature flag
        
        Args:
            flag_name: The name of the feature flag
            context: Additional context for flag evaluation
            
        Returns:
            The variant name
        """
        pass