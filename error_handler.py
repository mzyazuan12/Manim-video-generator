#!/usr/bin/env python3
"""
Error Handler for TutorGPT

Centralized error handling, logging, and response formatting
with security-conscious error messages and comprehensive logging.
"""

import os
import sys
import traceback
import logging
import json
from typing import Dict, Any, Optional, List, Tuple, Union, Type
from dataclasses import dataclass
from enum import Enum
from datetime import datetime
from functools import wraps

from config import get_config
from performance_monitor import get_performance_monitor, MetricType

logger = logging.getLogger(__name__)

class ErrorCategory(Enum):
    """Categories of errors"""
    VALIDATION = "validation"
    AUTHENTICATION = "authentication"
    AUTHORIZATION = "authorization"
    NOT_FOUND = "not_found"
    RATE_LIMIT = "rate_limit"
    EXTERNAL_SERVICE = "external_service"
    INTERNAL_SERVER = "internal_server"
    MANIM_ERROR = "manim_error"
    MEDIA_PROCESSING = "media_processing"
    LLM_ERROR = "llm_error"
    CACHE_ERROR = "cache_error"
    CONFIGURATION = "configuration"
    NETWORK = "network"
    TIMEOUT = "timeout"
    RESOURCE_EXHAUSTED = "resource_exhausted"

class ErrorSeverity(Enum):
    """Error severity levels"""
    LOW = "low"
    MEDIUM = "medium"
    HIGH = "high"
    CRITICAL = "critical"

@dataclass
class ErrorContext:
    """Context information for errors"""
    user_id: Optional[str] = None
    request_id: Optional[str] = None
    endpoint: Optional[str] = None
    method: Optional[str] = None
    user_agent: Optional[str] = None
    ip_address: Optional[str] = None
    timestamp: Optional[datetime] = None
    additional_data: Optional[Dict[str, Any]] = None

@dataclass
class ErrorDetails:
    """Detailed error information"""
    category: ErrorCategory
    severity: ErrorSeverity
    code: str
    message: str
    user_message: str
    technical_details: Optional[str] = None
    suggestions: Optional[List[str]] = None
    context: Optional[ErrorContext] = None
    timestamp: datetime = None
    
    def __post_init__(self):
        if self.timestamp is None:
            self.timestamp = datetime.utcnow()

class TutorGPTError(Exception):
    """Base exception for TutorGPT application"""
    
    def __init__(self, message: str, category: ErrorCategory = ErrorCategory.INTERNAL_SERVER,
                 severity: ErrorSeverity = ErrorSeverity.MEDIUM, code: Optional[str] = None,
                 user_message: Optional[str] = None, technical_details: Optional[str] = None,
                 suggestions: Optional[List[str]] = None, context: Optional[ErrorContext] = None):
        super().__init__(message)
        self.category = category
        self.severity = severity
        self.code = code or f"{category.value}_error"
        self.user_message = user_message or self._get_default_user_message()
        self.technical_details = technical_details
        self.suggestions = suggestions or []
        self.context = context
        self.timestamp = datetime.utcnow()
    
    def _get_default_user_message(self) -> str:
        """Get default user-friendly message based on category"""
        default_messages = {
            ErrorCategory.VALIDATION: "Please check your input and try again.",
            ErrorCategory.AUTHENTICATION: "Authentication failed. Please check your credentials.",
            ErrorCategory.AUTHORIZATION: "You don't have permission to perform this action.",
            ErrorCategory.NOT_FOUND: "The requested resource was not found.",
            ErrorCategory.RATE_LIMIT: "Too many requests. Please try again later.",
            ErrorCategory.EXTERNAL_SERVICE: "External service is temporarily unavailable. Please try again later.",
            ErrorCategory.INTERNAL_SERVER: "An internal error occurred. Please try again later.",
            ErrorCategory.MANIM_ERROR: "Video generation failed. Please try with simpler content.",
            ErrorCategory.MEDIA_PROCESSING: "Media processing failed. Please try again.",
            ErrorCategory.LLM_ERROR: "AI service is temporarily unavailable. Please try again later.",
            ErrorCategory.CACHE_ERROR: "Cache service error. The request will proceed without caching.",
            ErrorCategory.CONFIGURATION: "Service configuration error. Please contact support.",
            ErrorCategory.NETWORK: "Network error occurred. Please check your connection.",
            ErrorCategory.TIMEOUT: "Request timed out. Please try again.",
            ErrorCategory.RESOURCE_EXHAUSTED: "System resources are temporarily unavailable. Please try again later."
        }
        return default_messages.get(self.category, "An error occurred. Please try again.")
    
    def to_dict(self) -> Dict[str, Any]:
        """Convert error to dictionary"""
        return {
            "category": self.category.value,
            "severity": self.severity.value,
            "code": self.code,
            "message": str(self),
            "user_message": self.user_message,
            "technical_details": self.technical_details,
            "suggestions": self.suggestions,
            "timestamp": self.timestamp.isoformat(),
            "context": self.context.__dict__ if self.context else None
        }

# Specific error classes
class ValidationError(TutorGPTError):
    """Validation error"""
    def __init__(self, message: str, field: Optional[str] = None, **kwargs):
        super().__init__(message, ErrorCategory.VALIDATION, ErrorSeverity.LOW, **kwargs)
        self.field = field

class AuthenticationError(TutorGPTError):
    """Authentication error"""
    def __init__(self, message: str, **kwargs):
        super().__init__(message, ErrorCategory.AUTHENTICATION, ErrorSeverity.MEDIUM, **kwargs)

class AuthorizationError(TutorGPTError):
    """Authorization error"""
    def __init__(self, message: str, **kwargs):
        super().__init__(message, ErrorCategory.AUTHORIZATION, ErrorSeverity.MEDIUM, **kwargs)

class NotFoundError(TutorGPTError):
    """Resource not found error"""
    def __init__(self, message: str, resource_type: Optional[str] = None, **kwargs):
        super().__init__(message, ErrorCategory.NOT_FOUND, ErrorSeverity.LOW, **kwargs)
        self.resource_type = resource_type

class RateLimitError(TutorGPTError):
    """Rate limit exceeded error"""
    def __init__(self, message: str, retry_after: Optional[int] = None, **kwargs):
        super().__init__(message, ErrorCategory.RATE_LIMIT, ErrorSeverity.MEDIUM, **kwargs)
        self.retry_after = retry_after

class ExternalServiceError(TutorGPTError):
    """External service error"""
    def __init__(self, message: str, service_name: Optional[str] = None, **kwargs):
        super().__init__(message, ErrorCategory.EXTERNAL_SERVICE, ErrorSeverity.HIGH, **kwargs)
        self.service_name = service_name

class ManimError(TutorGPTError):
    """Manim-specific error"""
    def __init__(self, message: str, manim_error_type: Optional[str] = None, **kwargs):
        super().__init__(message, ErrorCategory.MANIM_ERROR, ErrorSeverity.MEDIUM, **kwargs)
        self.manim_error_type = manim_error_type

class MediaProcessingError(TutorGPTError):
    """Media processing error"""
    def __init__(self, message: str, media_type: Optional[str] = None, **kwargs):
        super().__init__(message, ErrorCategory.MEDIA_PROCESSING, ErrorSeverity.MEDIUM, **kwargs)
        self.media_type = media_type

class LLMError(TutorGPTError):
    """LLM service error"""
    def __init__(self, message: str, provider: Optional[str] = None, **kwargs):
        super().__init__(message, ErrorCategory.LLM_ERROR, ErrorSeverity.HIGH, **kwargs)
        self.provider = provider

class CacheError(TutorGPTError):
    """Cache service error"""
    def __init__(self, message: str, cache_type: Optional[str] = None, **kwargs):
        super().__init__(message, ErrorCategory.CACHE_ERROR, ErrorSeverity.LOW, **kwargs)
        self.cache_type = cache_type

class ConfigurationError(TutorGPTError):
    """Configuration error"""
    def __init__(self, message: str, config_key: Optional[str] = None, **kwargs):
        super().__init__(message, ErrorCategory.CONFIGURATION, ErrorSeverity.CRITICAL, **kwargs)
        self.config_key = config_key

class TimeoutError(TutorGPTError):
    """Timeout error"""
    def __init__(self, message: str, timeout_duration: Optional[float] = None, **kwargs):
        super().__init__(message, ErrorCategory.TIMEOUT, ErrorSeverity.MEDIUM, **kwargs)
        self.timeout_duration = timeout_duration

class ResourceExhaustedError(TutorGPTError):
    """Resource exhausted error"""
    def __init__(self, message: str, resource_type: Optional[str] = None, **kwargs):
        super().__init__(message, ErrorCategory.RESOURCE_EXHAUSTED, ErrorSeverity.HIGH, **kwargs)
        self.resource_type = resource_type

class ErrorHandler:
    """Centralized error handling system"""
    
    def __init__(self):
        self.config = get_config()
        self.performance_monitor = get_performance_monitor()
        self.error_log = []
        self.max_error_log_size = 1000
    
    def handle_error(self, error: Exception, context: Optional[ErrorContext] = None) -> ErrorDetails:
        """Handle any error and return structured error details"""
        try:
            # Convert to TutorGPTError if needed
            if isinstance(error, TutorGPTError):
                tutorgpt_error = error
            else:
                tutorgpt_error = self._convert_to_tutorgpt_error(error)
            
            # Add context if provided
            if context:
                tutorgpt_error.context = context
            
            # Create error details
            error_details = ErrorDetails(
                category=tutorgpt_error.category,
                severity=tutorgpt_error.severity,
                code=tutorgpt_error.code,
                message=str(tutorgpt_error),
                user_message=tutorgpt_error.user_message,
                technical_details=tutorgpt_error.technical_details,
                suggestions=tutorgpt_error.suggestions,
                context=tutorgpt_error.context
            )
            
            # Log the error
            self._log_error(error_details, error)
            
            # Record metrics
            self.performance_monitor.record_request(0, success=False)
            
            # Store in error log
            self._store_error(error_details)
            
            return error_details
            
        except Exception as e:
            # Fallback error handling
            logger.critical(f"Error in error handler: {str(e)}")
            return self._create_fallback_error_details(error)
    
    def _convert_to_tutorgpt_error(self, error: Exception) -> TutorGPTError:
        """Convert standard exceptions to TutorGPTError"""
        error_type = type(error).__name__
        error_message = str(error)
        
        # Map common exceptions
        if isinstance(error, ValueError):
            return ValidationError(error_message, technical_details=error_type)
        elif isinstance(error, KeyError):
            return NotFoundError(error_message, technical_details=error_type)
        elif isinstance(error, PermissionError):
            return AuthorizationError(error_message, technical_details=error_type)
        elif isinstance(error, FileNotFoundError):
            return NotFoundError(error_message, technical_details=error_type)
        elif isinstance(error, ConnectionError):
            return ExternalServiceError(error_message, technical_details=error_type)
        elif isinstance(error, TimeoutError):
            return TimeoutError(error_message, technical_details=error_type)
        elif isinstance(error, MemoryError):
            return ResourceExhaustedError(error_message, resource_type="memory", technical_details=error_type)
        else:
            # Generic internal server error
            return TutorGPTError(
                error_message,
                category=ErrorCategory.INTERNAL_SERVER,
                severity=ErrorSeverity.HIGH,
                technical_details=error_type
            )
    
    def _log_error(self, error_details: ErrorDetails, original_error: Exception):
        """Log error with appropriate level"""
        log_level = {
            ErrorSeverity.LOW: logging.WARNING,
            ErrorSeverity.MEDIUM: logging.ERROR,
            ErrorSeverity.HIGH: logging.ERROR,
            ErrorSeverity.CRITICAL: logging.CRITICAL
        }.get(error_details.severity, logging.ERROR)
        
        # Prepare log message
        log_data = {
            "error_code": error_details.code,
            "category": error_details.category.value,
            "severity": error_details.severity.value,
            "message": error_details.message,
            "timestamp": error_details.timestamp.isoformat()
        }
        
        if error_details.context:
            log_data["context"] = {
                "request_id": error_details.context.request_id,
                "endpoint": error_details.context.endpoint,
                "method": error_details.context.method,
                "user_id": error_details.context.user_id
            }
        
        # Log with stack trace for high severity errors
        if error_details.severity in [ErrorSeverity.HIGH, ErrorSeverity.CRITICAL]:
            logger.log(log_level, f"Error occurred: {json.dumps(log_data, indent=2)}", 
                      exc_info=original_error)
        else:
            logger.log(log_level, f"Error occurred: {json.dumps(log_data)}")
    
    def _store_error(self, error_details: ErrorDetails):
        """Store error in memory for analysis"""
        self.error_log.append(error_details)
        
        # Trim log if too large
        if len(self.error_log) > self.max_error_log_size:
            self.error_log = self.error_log[-self.max_error_log_size:]
    
    def _create_fallback_error_details(self, error: Exception) -> ErrorDetails:
        """Create fallback error details when error handling fails"""
        return ErrorDetails(
            category=ErrorCategory.INTERNAL_SERVER,
            severity=ErrorSeverity.CRITICAL,
            code="error_handler_failure",
            message="An unexpected error occurred in the error handling system",
            user_message="An internal error occurred. Please try again later.",
            technical_details=str(error)
        )
    
    def format_error_response(self, error_details: ErrorDetails, 
                            include_technical_details: bool = False) -> Dict[str, Any]:
        """Format error for API response"""
        response = {
            "success": False,
            "error": {
                "code": error_details.code,
                "message": error_details.user_message,
                "category": error_details.category.value,
                "timestamp": error_details.timestamp.isoformat()
            }
        }
        
        # Add suggestions if available
        if error_details.suggestions:
            response["error"]["suggestions"] = error_details.suggestions
        
        # Add technical details in development mode or if explicitly requested
        if include_technical_details and self.config.app.debug:
            response["error"]["technical_details"] = error_details.technical_details
            response["error"]["internal_message"] = error_details.message
        
        # Add context information (sanitized)
        if error_details.context:
            response["error"]["request_id"] = error_details.context.request_id
        
        return response
    
    def get_error_statistics(self) -> Dict[str, Any]:
        """Get error statistics"""
        if not self.error_log:
            return {"total_errors": 0}
        
        # Count by category
        by_category = {}
        for error in self.error_log:
            category = error.category.value
            by_category[category] = by_category.get(category, 0) + 1
        
        # Count by severity
        by_severity = {}
        for error in self.error_log:
            severity = error.severity.value
            by_severity[severity] = by_severity.get(severity, 0) + 1
        
        # Recent errors (last hour)
        recent_cutoff = datetime.utcnow().timestamp() - 3600
        recent_errors = [
            error for error in self.error_log 
            if error.timestamp.timestamp() >= recent_cutoff
        ]
        
        return {
            "total_errors": len(self.error_log),
            "recent_errors_1h": len(recent_errors),
            "by_category": by_category,
            "by_severity": by_severity,
            "error_rate": len(recent_errors) / 60 if recent_errors else 0  # errors per minute
        }
    
    def clear_error_log(self):
        """Clear the error log"""
        self.error_log.clear()
        logger.info("Error log cleared")

# Global error handler instance
_error_handler_instance = None

def get_error_handler() -> ErrorHandler:
    """Get global error handler instance (singleton pattern)"""
    global _error_handler_instance
    if _error_handler_instance is None:
        _error_handler_instance = ErrorHandler()
    return _error_handler_instance

def reload_error_handler() -> ErrorHandler:
    """Reload error handler (useful for testing)"""
    global _error_handler_instance
    _error_handler_instance = None
    return get_error_handler()

# Decorator for automatic error handling
def handle_errors(include_technical_details: bool = False):
    """Decorator for automatic error handling in Flask routes"""
    def error_decorator(func):
        @wraps(func)
        def wrapper(*args, **kwargs):
            try:
                return func(*args, **kwargs)
            except Exception as e:
                error_handler = get_error_handler()
                
                # Extract context from Flask request if available
                context = None
                try:
                    from flask import request, g
                    context = ErrorContext(
                        request_id=getattr(g, 'request_id', None),
                        endpoint=request.endpoint,
                        method=request.method,
                        user_agent=request.headers.get('User-Agent'),
                        ip_address=request.remote_addr
                    )
                except ImportError:
                    pass  # Flask not available
                except Exception:
                    pass  # Request context not available
                
                error_details = error_handler.handle_error(e, context)
                response = error_handler.format_error_response(
                    error_details, include_technical_details
                )
                
                # Return appropriate HTTP status code
                status_code = {
                    ErrorCategory.VALIDATION: 400,
                    ErrorCategory.AUTHENTICATION: 401,
                    ErrorCategory.AUTHORIZATION: 403,
                    ErrorCategory.NOT_FOUND: 404,
                    ErrorCategory.RATE_LIMIT: 429,
                    ErrorCategory.TIMEOUT: 408,
                    ErrorCategory.EXTERNAL_SERVICE: 502,
                    ErrorCategory.RESOURCE_EXHAUSTED: 503
                }.get(error_details.category, 500)
                
                try:
                    from flask import jsonify
                    return jsonify(response), status_code
                except ImportError:
                    return response, status_code
        
        return wrapper
    return error_decorator

# Context manager for error handling
class ErrorContext:
    """Context manager for error handling"""
    
    def __init__(self, operation_name: str, context: Optional[ErrorContext] = None):
        self.operation_name = operation_name
        self.context = context
        self.error_handler = get_error_handler()
    
    def __enter__(self):
        return self
    
    def __exit__(self, exc_type, exc_val, exc_tb):
        if exc_type is not None:
            error_details = self.error_handler.handle_error(exc_val, self.context)
            logger.error(f"Error in operation '{self.operation_name}': {error_details.message}")
            # Don't suppress the exception
            return False
        return True

# Utility functions
def create_error_response(message: str, category: ErrorCategory = ErrorCategory.INTERNAL_SERVER,
                         code: Optional[str] = None, suggestions: Optional[List[str]] = None) -> Dict[str, Any]:
    """Create a standardized error response"""
    error = TutorGPTError(message, category=category, code=code, suggestions=suggestions)
    error_handler = get_error_handler()
    error_details = error_handler.handle_error(error)
    return error_handler.format_error_response(error_details)

def log_error(error: Exception, context: Optional[ErrorContext] = None):
    """Log an error without handling it"""
    error_handler = get_error_handler()
    error_handler.handle_error(error, context)

if __name__ == '__main__':
    # Example usage and testing
    import logging
    logging.basicConfig(level=logging.INFO)
    
    # Test error handler
    error_handler = get_error_handler()
    
    # Test different error types
    try:
        raise ValueError("Test validation error")
    except Exception as e:
        error_details = error_handler.handle_error(e)
        print(f"Handled error: {error_details.code} - {error_details.user_message}")
    
    # Test custom error
    try:
        raise ManimError("Manim rendering failed", manim_error_type="latex")
    except Exception as e:
        error_details = error_handler.handle_error(e)
        response = error_handler.format_error_response(error_details)
        print(f"Error response: {json.dumps(response, indent=2)}")
    
    # Test decorator
    @handle_errors(include_technical_details=True)
    def test_function():
        raise LLMError("LLM service unavailable", provider="openai")
    
    try:
        result = test_function()
    except Exception as e:
        print(f"Decorator handled error: {e}")
    
    # Get error statistics
    stats = error_handler.get_error_statistics()
    print(f"\nError statistics: {json.dumps(stats, indent=2)}")
    
    print("Error handler test completed")