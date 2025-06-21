#!/usr/bin/env python3
"""
Circuit Breaker Pattern Implementation for TutorGPT

Provides fault tolerance and resilience for external service calls
using the circuit breaker pattern.
"""

import time
import logging
from typing import Any, Callable, Optional, Dict
from enum import Enum
from threading import Lock
from dataclasses import dataclass, field
from datetime import datetime, timedelta

from interfaces import ICircuitBreaker

logger = logging.getLogger(__name__)

class CircuitState(Enum):
    """Circuit breaker states"""
    CLOSED = "closed"      # Normal operation
    OPEN = "open"          # Failing, rejecting calls
    HALF_OPEN = "half_open" # Testing if service recovered

class CircuitBreakerError(Exception):
    """Exception raised when circuit breaker is open"""
    pass

@dataclass
class CircuitBreakerConfig:
    """Circuit breaker configuration"""
    failure_threshold: int = 5          # Number of failures before opening
    recovery_timeout: float = 60.0      # Seconds before trying half-open
    success_threshold: int = 3          # Successes needed to close from half-open
    timeout: float = 30.0               # Call timeout in seconds
    expected_exception: tuple = (Exception,)  # Exceptions that count as failures

@dataclass
class CircuitBreakerStats:
    """Circuit breaker statistics"""
    total_calls: int = 0
    successful_calls: int = 0
    failed_calls: int = 0
    rejected_calls: int = 0
    last_failure_time: Optional[datetime] = None
    last_success_time: Optional[datetime] = None
    state_changes: int = 0
    current_consecutive_failures: int = 0
    current_consecutive_successes: int = 0

class CircuitBreaker(ICircuitBreaker):
    """Circuit breaker implementation"""
    
    def __init__(self, name: str, config: Optional[CircuitBreakerConfig] = None):
        self.name = name
        self.config = config or CircuitBreakerConfig()
        self.state = CircuitState.CLOSED
        self.stats = CircuitBreakerStats()
        self.last_failure_time = 0.0
        self.lock = Lock()
        
        logger.info(f"Circuit breaker '{name}' initialized")
    
    def call(self, func: Callable, *args, **kwargs) -> Any:
        """Execute function with circuit breaker protection"""
        with self.lock:
            self.stats.total_calls += 1
            
            # Check if we should reject the call
            if self._should_reject_call():
                self.stats.rejected_calls += 1
                raise CircuitBreakerError(
                    f"Circuit breaker '{self.name}' is {self.state.value}, rejecting call"
                )
            
            # Try to execute the function
            try:
                start_time = time.time()
                result = self._execute_with_timeout(func, *args, **kwargs)
                duration = time.time() - start_time
                
                self._on_success(duration)
                return result
                
            except self.config.expected_exception as e:
                self._on_failure(e)
                raise
            except Exception as e:
                # Unexpected exceptions don't count as circuit breaker failures
                logger.warning(f"Unexpected exception in circuit breaker '{self.name}': {e}")
                raise
    
    def _should_reject_call(self) -> bool:
        """Determine if call should be rejected"""
        if self.state == CircuitState.CLOSED:
            return False
        
        if self.state == CircuitState.OPEN:
            # Check if we should transition to half-open
            if time.time() - self.last_failure_time >= self.config.recovery_timeout:
                self._transition_to_half_open()
                return False
            return True
        
        # HALF_OPEN state - allow limited calls
        return False
    
    def _execute_with_timeout(self, func: Callable, *args, **kwargs) -> Any:
        """Execute function with timeout"""
        import signal
        
        def timeout_handler(signum, frame):
            raise TimeoutError(f"Function call timed out after {self.config.timeout} seconds")
        
        # Set up timeout (Unix-like systems only)
        try:
            old_handler = signal.signal(signal.SIGALRM, timeout_handler)
            signal.alarm(int(self.config.timeout))
            
            try:
                result = func(*args, **kwargs)
                return result
            finally:
                signal.alarm(0)
                signal.signal(signal.SIGALRM, old_handler)
        
        except AttributeError:
            # Windows doesn't support SIGALRM, fallback to simple execution
            return func(*args, **kwargs)
    
    def _on_success(self, duration: float) -> None:
        """Handle successful call"""
        self.stats.successful_calls += 1
        self.stats.last_success_time = datetime.now()
        self.stats.current_consecutive_failures = 0
        self.stats.current_consecutive_successes += 1
        
        logger.debug(f"Circuit breaker '{self.name}' success (duration: {duration:.2f}s)")
        
        # Transition from half-open to closed if enough successes
        if (self.state == CircuitState.HALF_OPEN and 
            self.stats.current_consecutive_successes >= self.config.success_threshold):
            self._transition_to_closed()
    
    def _on_failure(self, exception: Exception) -> None:
        """Handle failed call"""
        self.stats.failed_calls += 1
        self.stats.last_failure_time = datetime.now()
        self.stats.current_consecutive_successes = 0
        self.stats.current_consecutive_failures += 1
        self.last_failure_time = time.time()
        
        logger.warning(f"Circuit breaker '{self.name}' failure: {exception}")
        
        # Transition to open if failure threshold reached
        if (self.state in [CircuitState.CLOSED, CircuitState.HALF_OPEN] and
            self.stats.current_consecutive_failures >= self.config.failure_threshold):
            self._transition_to_open()
    
    def _transition_to_open(self) -> None:
        """Transition to open state"""
        if self.state != CircuitState.OPEN:
            self.state = CircuitState.OPEN
            self.stats.state_changes += 1
            logger.warning(f"Circuit breaker '{self.name}' opened due to failures")
    
    def _transition_to_half_open(self) -> None:
        """Transition to half-open state"""
        if self.state != CircuitState.HALF_OPEN:
            self.state = CircuitState.HALF_OPEN
            self.stats.state_changes += 1
            self.stats.current_consecutive_successes = 0
            logger.info(f"Circuit breaker '{self.name}' transitioned to half-open")
    
    def _transition_to_closed(self) -> None:
        """Transition to closed state"""
        if self.state != CircuitState.CLOSED:
            self.state = CircuitState.CLOSED
            self.stats.state_changes += 1
            self.stats.current_consecutive_failures = 0
            logger.info(f"Circuit breaker '{self.name}' closed after recovery")
    
    def get_state(self) -> str:
        """Get current circuit breaker state"""
        return self.state.value
    
    def reset(self) -> None:
        """Reset circuit breaker to closed state"""
        with self.lock:
            self.state = CircuitState.CLOSED
            self.stats.current_consecutive_failures = 0
            self.stats.current_consecutive_successes = 0
            self.last_failure_time = 0.0
            logger.info(f"Circuit breaker '{self.name}' manually reset")
    
    def get_stats(self) -> Dict[str, Any]:
        """Get circuit breaker statistics"""
        success_rate = 0.0
        if self.stats.total_calls > 0:
            success_rate = self.stats.successful_calls / self.stats.total_calls * 100
        
        return {
            "name": self.name,
            "state": self.state.value,
            "total_calls": self.stats.total_calls,
            "successful_calls": self.stats.successful_calls,
            "failed_calls": self.stats.failed_calls,
            "rejected_calls": self.stats.rejected_calls,
            "success_rate": round(success_rate, 2),
            "consecutive_failures": self.stats.current_consecutive_failures,
            "consecutive_successes": self.stats.current_consecutive_successes,
            "state_changes": self.stats.state_changes,
            "last_failure": self.stats.last_failure_time.isoformat() if self.stats.last_failure_time else None,
            "last_success": self.stats.last_success_time.isoformat() if self.stats.last_success_time else None,
            "config": {
                "failure_threshold": self.config.failure_threshold,
                "recovery_timeout": self.config.recovery_timeout,
                "success_threshold": self.config.success_threshold,
                "timeout": self.config.timeout
            }
        }

class CircuitBreakerManager:
    """Manages multiple circuit breakers"""
    
    def __init__(self):
        self.circuit_breakers: Dict[str, CircuitBreaker] = {}
        self.lock = Lock()
        
        logger.info("Circuit breaker manager initialized")
    
    def get_circuit_breaker(self, name: str, config: Optional[CircuitBreakerConfig] = None) -> CircuitBreaker:
        """Get or create a circuit breaker"""
        if name not in self.circuit_breakers:
            with self.lock:
                if name not in self.circuit_breakers:
                    self.circuit_breakers[name] = CircuitBreaker(name, config)
        
        return self.circuit_breakers[name]
    
    def get_all_stats(self) -> Dict[str, Dict[str, Any]]:
        """Get statistics for all circuit breakers"""
        return {
            name: cb.get_stats() 
            for name, cb in self.circuit_breakers.items()
        }
    
    def reset_all(self) -> None:
        """Reset all circuit breakers"""
        for cb in self.circuit_breakers.values():
            cb.reset()
        logger.info("All circuit breakers reset")
    
    def health_check(self) -> Dict[str, Any]:
        """Get health status of all circuit breakers"""
        healthy_count = sum(
            1 for cb in self.circuit_breakers.values() 
            if cb.get_state() == CircuitState.CLOSED.value
        )
        
        return {
            "total_circuit_breakers": len(self.circuit_breakers),
            "healthy_circuit_breakers": healthy_count,
            "unhealthy_circuit_breakers": len(self.circuit_breakers) - healthy_count,
            "circuit_breakers": {
                name: {
                    "state": cb.get_state(),
                    "success_rate": cb.get_stats()["success_rate"]
                }
                for name, cb in self.circuit_breakers.items()
            }
        }

# Global circuit breaker manager
_manager: Optional[CircuitBreakerManager] = None
_manager_lock = Lock()

def get_circuit_breaker_manager() -> CircuitBreakerManager:
    """Get the global circuit breaker manager"""
    global _manager
    
    if _manager is None:
        with _manager_lock:
            if _manager is None:
                _manager = CircuitBreakerManager()
    
    return _manager

def circuit_breaker(name: str, config: Optional[CircuitBreakerConfig] = None):
    """Decorator for circuit breaker protection"""
    def decorator(func):
        def wrapper(*args, **kwargs):
            cb = get_circuit_breaker_manager().get_circuit_breaker(name, config)
            return cb.call(func, *args, **kwargs)
        return wrapper
    return decorator

# Predefined circuit breaker configurations
LLM_CIRCUIT_BREAKER_CONFIG = CircuitBreakerConfig(
    failure_threshold=3,
    recovery_timeout=30.0,
    success_threshold=2,
    timeout=45.0,
    expected_exception=(Exception,)
)

MANIM_CIRCUIT_BREAKER_CONFIG = CircuitBreakerConfig(
    failure_threshold=2,
    recovery_timeout=60.0,
    success_threshold=1,
    timeout=60.0,
    expected_exception=(Exception,)
)

TTS_CIRCUIT_BREAKER_CONFIG = CircuitBreakerConfig(
    failure_threshold=3,
    recovery_timeout=20.0,
    success_threshold=2,
    timeout=30.0,
    expected_exception=(Exception,)
)