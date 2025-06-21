#!/usr/bin/env python3
"""
Dependency Injection Container for TutorGPT

Implements a service container for dependency injection,
supporting singleton and transient lifetimes.
"""

import logging
from typing import Dict, Any, Type, TypeVar, Optional, Callable
from threading import Lock
from interfaces import IServiceContainer

logger = logging.getLogger(__name__)

T = TypeVar('T')

class ServiceRegistration:
    """Service registration information"""
    
    def __init__(self, implementation: Type, singleton: bool = True, factory: Optional[Callable] = None):
        self.implementation = implementation
        self.singleton = singleton
        self.factory = factory
        self.instance = None
        self.lock = Lock()

class DependencyContainer(IServiceContainer):
    """Dependency injection container implementation"""
    
    def __init__(self):
        self._services: Dict[Type, ServiceRegistration] = {}
        self._instances: Dict[Type, Any] = {}
        self._lock = Lock()
        
        logger.info("Dependency container initialized")
    
    def register(self, interface: Type[T], implementation: Type[T], singleton: bool = True) -> None:
        """Register a service implementation"""
        with self._lock:
            if interface in self._services:
                logger.warning(f"Service {interface.__name__} is already registered, overriding")
            
            self._services[interface] = ServiceRegistration(implementation, singleton)
            logger.debug(f"Registered {implementation.__name__} for {interface.__name__} (singleton: {singleton})")
    
    def register_factory(self, interface: Type[T], factory: Callable[[], T], singleton: bool = True) -> None:
        """Register a service factory"""
        with self._lock:
            if interface in self._services:
                logger.warning(f"Service {interface.__name__} is already registered, overriding")
            
            self._services[interface] = ServiceRegistration(None, singleton, factory)
            logger.debug(f"Registered factory for {interface.__name__} (singleton: {singleton})")
    
    def register_instance(self, interface: Type[T], instance: T) -> None:
        """Register a service instance"""
        with self._lock:
            if interface in self._services:
                logger.warning(f"Service {interface.__name__} is already registered, overriding")
            
            registration = ServiceRegistration(type(instance), True)
            registration.instance = instance
            self._services[interface] = registration
            logger.debug(f"Registered instance for {interface.__name__}")
    
    def resolve(self, interface: Type[T]) -> T:
        """Resolve a service instance"""
        if not self.is_registered(interface):
            raise ValueError(f"Service {interface.__name__} is not registered")
        
        registration = self._services[interface]
        
        if registration.singleton:
            return self._get_singleton_instance(interface, registration)
        else:
            return self._create_instance(registration)
    
    def _get_singleton_instance(self, interface: Type[T], registration: ServiceRegistration) -> T:
        """Get or create singleton instance"""
        if registration.instance is not None:
            return registration.instance
        
        with registration.lock:
            # Double-check locking pattern
            if registration.instance is not None:
                return registration.instance
            
            registration.instance = self._create_instance(registration)
            logger.debug(f"Created singleton instance for {interface.__name__}")
            return registration.instance
    
    def _create_instance(self, registration: ServiceRegistration) -> Any:
        """Create a new instance"""
        try:
            if registration.factory:
                return registration.factory()
            else:
                # Try to resolve constructor dependencies
                return self._create_with_dependencies(registration.implementation)
        except Exception as e:
            logger.error(f"Failed to create instance of {registration.implementation.__name__}: {e}")
            raise
    
    def _create_with_dependencies(self, implementation: Type) -> Any:
        """Create instance with dependency injection"""
        try:
            # Get constructor annotations
            if hasattr(implementation, '__init__'):
                init_method = implementation.__init__
                if hasattr(init_method, '__annotations__'):
                    annotations = init_method.__annotations__
                    
                    # Remove 'return' annotation if present
                    annotations = {k: v for k, v in annotations.items() if k != 'return'}
                    
                    # Resolve dependencies
                    dependencies = {}
                    for param_name, param_type in annotations.items():
                        if param_name != 'self' and self.is_registered(param_type):
                            dependencies[param_name] = self.resolve(param_type)
                    
                    return implementation(**dependencies)
            
            # Fallback to parameterless constructor
            return implementation()
            
        except Exception as e:
            logger.error(f"Failed to create instance with dependencies: {e}")
            # Fallback to parameterless constructor
            return implementation()
    
    def is_registered(self, interface: Type) -> bool:
        """Check if service is registered"""
        return interface in self._services
    
    def get_registered_services(self) -> Dict[str, str]:
        """Get list of registered services"""
        return {
            interface.__name__: registration.implementation.__name__ if registration.implementation else "Factory"
            for interface, registration in self._services.items()
        }
    
    def clear(self) -> None:
        """Clear all registrations"""
        with self._lock:
            self._services.clear()
            self._instances.clear()
            logger.info("Dependency container cleared")
    
    def health_check(self) -> Dict[str, Any]:
        """Get container health information"""
        return {
            "registered_services": len(self._services),
            "singleton_instances": sum(1 for reg in self._services.values() if reg.singleton and reg.instance),
            "services": self.get_registered_services()
        }

# Global container instance
_container: Optional[DependencyContainer] = None
_container_lock = Lock()

def get_container() -> DependencyContainer:
    """Get the global dependency container"""
    global _container
    
    if _container is None:
        with _container_lock:
            if _container is None:
                _container = DependencyContainer()
    
    return _container

def configure_container() -> DependencyContainer:
    """Configure the dependency container with default services"""
    container = get_container()
    
    # Import and register default implementations
    try:
        from llm_service import LLMService
        from cache_manager import CacheManager
        from media_processor import MediaProcessor
        from manim_helper import ManimRenderer
        from performance_monitor import PerformanceMonitor
        from error_handler import ErrorHandler
        
        from interfaces import (
            ILLMService, ICacheManager, IMediaProcessor, 
            IManimRenderer, IPerformanceMonitor, IErrorHandler
        )
        
        # Register services
        container.register(ILLMService, LLMService)
        container.register(ICacheManager, CacheManager)
        container.register(IMediaProcessor, MediaProcessor)
        container.register(IManimRenderer, ManimRenderer)
        container.register(IPerformanceMonitor, PerformanceMonitor)
        container.register(IErrorHandler, ErrorHandler)
        
        logger.info("Default services registered in container")
        
    except ImportError as e:
        logger.warning(f"Could not register some default services: {e}")
    
    return container

# Decorator for dependency injection
def inject(interface: Type[T]) -> Callable:
    """Decorator for dependency injection"""
    def decorator(func):
        def wrapper(*args, **kwargs):
            if interface.__name__.lower() not in kwargs:
                kwargs[interface.__name__.lower()] = get_container().resolve(interface)
            return func(*args, **kwargs)
        return wrapper
    return decorator