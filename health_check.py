#!/usr/bin/env python3
"""
Health Check System for TutorGPT

Provides comprehensive health monitoring for all application components,
including dependencies, services, and system resources.
"""

import time
import logging
import asyncio
import threading
from typing import Dict, Any, Optional, List, Callable, Union
from dataclasses import dataclass, field
from datetime import datetime, timezone, timedelta
from enum import Enum
from contextlib import contextmanager

from interfaces import IHealthCheckable

logger = logging.getLogger(__name__)

class HealthStatus(Enum):
    """Health check status levels"""
    HEALTHY = "healthy"
    DEGRADED = "degraded"
    UNHEALTHY = "unhealthy"
    UNKNOWN = "unknown"

class CheckType(Enum):
    """Types of health checks"""
    LIVENESS = "liveness"      # Is the service running?
    READINESS = "readiness"    # Is the service ready to handle requests?
    STARTUP = "startup"        # Has the service started successfully?
    DEPENDENCY = "dependency"  # Are dependencies available?
    RESOURCE = "resource"      # Are system resources adequate?

@dataclass
class HealthCheckResult:
    """Result of a health check"""
    name: str
    status: HealthStatus
    check_type: CheckType
    message: str = ""
    details: Dict[str, Any] = field(default_factory=dict)
    duration: float = 0.0
    timestamp: datetime = field(default_factory=lambda: datetime.now(timezone.utc))
    error: Optional[str] = None
    
    def is_healthy(self) -> bool:
        """Check if result indicates healthy status"""
        return self.status == HealthStatus.HEALTHY
    
    def to_dict(self) -> Dict[str, Any]:
        """Convert to dictionary"""
        return {
            "name": self.name,
            "status": self.status.value,
            "check_type": self.check_type.value,
            "message": self.message,
            "details": self.details,
            "duration": self.duration,
            "timestamp": self.timestamp.isoformat(),
            "error": self.error
        }

class HealthCheck:
    """Individual health check definition"""
    
    def __init__(self, name: str, check_func: Callable[[], HealthCheckResult],
                 check_type: CheckType = CheckType.LIVENESS,
                 timeout: float = 5.0, interval: float = 30.0,
                 critical: bool = True, enabled: bool = True):
        self.name = name
        self.check_func = check_func
        self.check_type = check_type
        self.timeout = timeout
        self.interval = interval
        self.critical = critical  # If True, failure affects overall health
        self.enabled = enabled
        self.last_result: Optional[HealthCheckResult] = None
        self.last_check_time: Optional[datetime] = None
        self.consecutive_failures = 0
        self.total_checks = 0
        self.total_failures = 0
    
    def execute(self) -> HealthCheckResult:
        """Execute the health check"""
        if not self.enabled:
            return HealthCheckResult(
                name=self.name,
                status=HealthStatus.UNKNOWN,
                check_type=self.check_type,
                message="Check disabled"
            )
        
        start_time = time.time()
        
        try:
            # Execute with timeout
            result = self._execute_with_timeout()
            result.duration = time.time() - start_time
            
            # Update statistics
            self.total_checks += 1
            if result.is_healthy():
                self.consecutive_failures = 0
            else:
                self.consecutive_failures += 1
                self.total_failures += 1
            
            self.last_result = result
            self.last_check_time = datetime.now(timezone.utc)
            
            return result
            
        except Exception as e:
            duration = time.time() - start_time
            self.total_checks += 1
            self.consecutive_failures += 1
            self.total_failures += 1
            
            result = HealthCheckResult(
                name=self.name,
                status=HealthStatus.UNHEALTHY,
                check_type=self.check_type,
                message=f"Health check failed: {str(e)}",
                duration=duration,
                error=str(e)
            )
            
            self.last_result = result
            self.last_check_time = datetime.now(timezone.utc)
            
            return result
    
    def _execute_with_timeout(self) -> HealthCheckResult:
        """Execute check function with timeout"""
        if self.timeout <= 0:
            return self.check_func()
        
        # Use threading for timeout (simple approach)
        result_container = []
        exception_container = []
        
        def target():
            try:
                result_container.append(self.check_func())
            except Exception as e:
                exception_container.append(e)
        
        thread = threading.Thread(target=target)
        thread.daemon = True
        thread.start()
        thread.join(timeout=self.timeout)
        
        if thread.is_alive():
            # Timeout occurred
            raise TimeoutError(f"Health check '{self.name}' timed out after {self.timeout}s")
        
        if exception_container:
            raise exception_container[0]
        
        if result_container:
            return result_container[0]
        
        raise RuntimeError(f"Health check '{self.name}' completed without result")
    
    def get_statistics(self) -> Dict[str, Any]:
        """Get check statistics"""
        success_rate = 0.0
        if self.total_checks > 0:
            success_rate = ((self.total_checks - self.total_failures) / self.total_checks) * 100
        
        return {
            "total_checks": self.total_checks,
            "total_failures": self.total_failures,
            "consecutive_failures": self.consecutive_failures,
            "success_rate": success_rate,
            "last_check": self.last_check_time.isoformat() if self.last_check_time else None,
            "enabled": self.enabled,
            "critical": self.critical
        }

class HealthCheckRegistry:
    """Registry for health checks"""
    
    def __init__(self):
        self.checks: Dict[str, HealthCheck] = {}
        self.groups: Dict[str, List[str]] = {}
        self._lock = threading.Lock()
    
    def register(self, health_check: HealthCheck, group: Optional[str] = None) -> None:
        """Register a health check"""
        with self._lock:
            self.checks[health_check.name] = health_check
            
            if group:
                if group not in self.groups:
                    self.groups[group] = []
                self.groups[group].append(health_check.name)
        
        logger.debug(f"Registered health check: {health_check.name}")
    
    def unregister(self, name: str) -> None:
        """Unregister a health check"""
        with self._lock:
            if name in self.checks:
                del self.checks[name]
                
                # Remove from groups
                for group_checks in self.groups.values():
                    if name in group_checks:
                        group_checks.remove(name)
        
        logger.debug(f"Unregistered health check: {name}")
    
    def get_check(self, name: str) -> Optional[HealthCheck]:
        """Get health check by name"""
        return self.checks.get(name)
    
    def get_checks_by_group(self, group: str) -> List[HealthCheck]:
        """Get health checks by group"""
        check_names = self.groups.get(group, [])
        return [self.checks[name] for name in check_names if name in self.checks]
    
    def get_all_checks(self) -> List[HealthCheck]:
        """Get all health checks"""
        return list(self.checks.values())
    
    def execute_check(self, name: str) -> Optional[HealthCheckResult]:
        """Execute specific health check"""
        check = self.get_check(name)
        if check:
            return check.execute()
        return None
    
    def execute_group(self, group: str) -> List[HealthCheckResult]:
        """Execute all checks in a group"""
        checks = self.get_checks_by_group(group)
        return [check.execute() for check in checks]
    
    def execute_all(self) -> List[HealthCheckResult]:
        """Execute all health checks"""
        return [check.execute() for check in self.get_all_checks()]

class HealthCheckService(IHealthCheckable):
    """Main health check service"""
    
    def __init__(self):
        self.registry = HealthCheckRegistry()
        self.monitoring_enabled = False
        self.monitoring_thread: Optional[threading.Thread] = None
        self.monitoring_interval = 30.0  # seconds
        self.results_history: List[Dict[str, HealthCheckResult]] = []
        self.max_history = 100
        self._stop_monitoring = threading.Event()
        
        # Register built-in checks
        self._register_builtin_checks()
        
        logger.info("Health check service initialized")
    
    def _register_builtin_checks(self) -> None:
        """Register built-in system health checks"""
        # System resource checks
        self.registry.register(
            HealthCheck(
                name="system_memory",
                check_func=self._check_system_memory,
                check_type=CheckType.RESOURCE,
                interval=60.0
            ),
            group="system"
        )
        
        self.registry.register(
            HealthCheck(
                name="system_disk",
                check_func=self._check_system_disk,
                check_type=CheckType.RESOURCE,
                interval=60.0
            ),
            group="system"
        )
        
        self.registry.register(
            HealthCheck(
                name="system_cpu",
                check_func=self._check_system_cpu,
                check_type=CheckType.RESOURCE,
                interval=30.0
            ),
            group="system"
        )
    
    def _check_system_memory(self) -> HealthCheckResult:
        """Check system memory usage"""
        try:
            import psutil
            
            memory = psutil.virtual_memory()
            usage_percent = memory.percent
            
            if usage_percent > 90:
                status = HealthStatus.UNHEALTHY
                message = f"High memory usage: {usage_percent:.1f}%"
            elif usage_percent > 80:
                status = HealthStatus.DEGRADED
                message = f"Elevated memory usage: {usage_percent:.1f}%"
            else:
                status = HealthStatus.HEALTHY
                message = f"Memory usage normal: {usage_percent:.1f}%"
            
            return HealthCheckResult(
                name="system_memory",
                status=status,
                check_type=CheckType.RESOURCE,
                message=message,
                details={
                    "usage_percent": usage_percent,
                    "available_bytes": memory.available,
                    "used_bytes": memory.used,
                    "total_bytes": memory.total
                }
            )
            
        except ImportError:
            return HealthCheckResult(
                name="system_memory",
                status=HealthStatus.UNKNOWN,
                check_type=CheckType.RESOURCE,
                message="psutil not available"
            )
        except Exception as e:
            return HealthCheckResult(
                name="system_memory",
                status=HealthStatus.UNHEALTHY,
                check_type=CheckType.RESOURCE,
                message=f"Memory check failed: {str(e)}",
                error=str(e)
            )
    
    def _check_system_disk(self) -> HealthCheckResult:
        """Check system disk usage"""
        try:
            import psutil
            
            disk = psutil.disk_usage('/')
            usage_percent = (disk.used / disk.total) * 100
            
            if usage_percent > 95:
                status = HealthStatus.UNHEALTHY
                message = f"Critical disk usage: {usage_percent:.1f}%"
            elif usage_percent > 85:
                status = HealthStatus.DEGRADED
                message = f"High disk usage: {usage_percent:.1f}%"
            else:
                status = HealthStatus.HEALTHY
                message = f"Disk usage normal: {usage_percent:.1f}%"
            
            return HealthCheckResult(
                name="system_disk",
                status=status,
                check_type=CheckType.RESOURCE,
                message=message,
                details={
                    "usage_percent": usage_percent,
                    "free_bytes": disk.free,
                    "used_bytes": disk.used,
                    "total_bytes": disk.total
                }
            )
            
        except ImportError:
            return HealthCheckResult(
                name="system_disk",
                status=HealthStatus.UNKNOWN,
                check_type=CheckType.RESOURCE,
                message="psutil not available"
            )
        except Exception as e:
            return HealthCheckResult(
                name="system_disk",
                status=HealthStatus.UNHEALTHY,
                check_type=CheckType.RESOURCE,
                message=f"Disk check failed: {str(e)}",
                error=str(e)
            )
    
    def _check_system_cpu(self) -> HealthCheckResult:
        """Check system CPU usage"""
        try:
            import psutil
            
            cpu_percent = psutil.cpu_percent(interval=1)
            
            if cpu_percent > 90:
                status = HealthStatus.UNHEALTHY
                message = f"High CPU usage: {cpu_percent:.1f}%"
            elif cpu_percent > 80:
                status = HealthStatus.DEGRADED
                message = f"Elevated CPU usage: {cpu_percent:.1f}%"
            else:
                status = HealthStatus.HEALTHY
                message = f"CPU usage normal: {cpu_percent:.1f}%"
            
            return HealthCheckResult(
                name="system_cpu",
                status=status,
                check_type=CheckType.RESOURCE,
                message=message,
                details={
                    "usage_percent": cpu_percent,
                    "cpu_count": psutil.cpu_count(),
                    "load_average": psutil.getloadavg() if hasattr(psutil, 'getloadavg') else None
                }
            )
            
        except ImportError:
            return HealthCheckResult(
                name="system_cpu",
                status=HealthStatus.UNKNOWN,
                check_type=CheckType.RESOURCE,
                message="psutil not available"
            )
        except Exception as e:
            return HealthCheckResult(
                name="system_cpu",
                status=HealthStatus.UNHEALTHY,
                check_type=CheckType.RESOURCE,
                message=f"CPU check failed: {str(e)}",
                error=str(e)
            )
    
    def register_check(self, health_check: HealthCheck, group: Optional[str] = None) -> None:
        """Register a health check"""
        self.registry.register(health_check, group)
    
    def register_component(self, component: IHealthCheckable, 
                          name: Optional[str] = None, group: Optional[str] = None) -> None:
        """Register a component that implements IHealthCheckable"""
        check_name = name or component.__class__.__name__.lower()
        
        def check_func() -> HealthCheckResult:
            try:
                health_data = component.health_check()
                
                # Determine status from health data
                if isinstance(health_data, dict):
                    status_str = health_data.get("status", "unknown")
                    try:
                        status = HealthStatus(status_str)
                    except ValueError:
                        status = HealthStatus.UNKNOWN
                    
                    message = health_data.get("message", "Component health check")
                    details = {k: v for k, v in health_data.items() 
                             if k not in ["status", "message"]}
                else:
                    status = HealthStatus.HEALTHY if health_data else HealthStatus.UNHEALTHY
                    message = "Component health check"
                    details = {"result": health_data}
                
                return HealthCheckResult(
                    name=check_name,
                    status=status,
                    check_type=CheckType.DEPENDENCY,
                    message=message,
                    details=details
                )
                
            except Exception as e:
                return HealthCheckResult(
                    name=check_name,
                    status=HealthStatus.UNHEALTHY,
                    check_type=CheckType.DEPENDENCY,
                    message=f"Component check failed: {str(e)}",
                    error=str(e)
                )
        
        health_check = HealthCheck(
            name=check_name,
            check_func=check_func,
            check_type=CheckType.DEPENDENCY
        )
        
        self.registry.register(health_check, group)
    
    def start_monitoring(self, interval: float = 30.0) -> None:
        """Start continuous health monitoring"""
        if self.monitoring_enabled:
            return
        
        self.monitoring_interval = interval
        self.monitoring_enabled = True
        self._stop_monitoring.clear()
        
        self.monitoring_thread = threading.Thread(
            target=self._monitoring_loop,
            daemon=True
        )
        self.monitoring_thread.start()
        
        logger.info(f"Health monitoring started with {interval}s interval")
    
    def stop_monitoring(self) -> None:
        """Stop continuous health monitoring"""
        if not self.monitoring_enabled:
            return
        
        self.monitoring_enabled = False
        self._stop_monitoring.set()
        
        if self.monitoring_thread:
            self.monitoring_thread.join(timeout=5)
        
        logger.info("Health monitoring stopped")
    
    def _monitoring_loop(self) -> None:
        """Main monitoring loop"""
        while self.monitoring_enabled and not self._stop_monitoring.is_set():
            try:
                # Execute all checks
                results = self.registry.execute_all()
                
                # Store results in history
                result_dict = {result.name: result for result in results}
                self.results_history.append(result_dict)
                
                # Limit history size
                if len(self.results_history) > self.max_history:
                    self.results_history = self.results_history[-self.max_history:]
                
                # Log unhealthy checks
                for result in results:
                    if not result.is_healthy():
                        logger.warning(f"Health check failed: {result.name} - {result.message}")
                
            except Exception as e:
                logger.error(f"Error in health monitoring loop: {e}")
            
            # Wait for next interval
            self._stop_monitoring.wait(self.monitoring_interval)
    
    # IHealthCheckable implementation
    def health_check(self) -> Dict[str, Any]:
        """Get overall health status"""
        results = self.registry.execute_all()
        
        # Determine overall status
        critical_results = [r for r in results if self.registry.get_check(r.name).critical]
        
        overall_status = HealthStatus.HEALTHY
        if any(not r.is_healthy() for r in critical_results):
            if any(r.status == HealthStatus.UNHEALTHY for r in critical_results):
                overall_status = HealthStatus.UNHEALTHY
            else:
                overall_status = HealthStatus.DEGRADED
        
        # Calculate statistics
        total_checks = len(results)
        healthy_checks = sum(1 for r in results if r.is_healthy())
        
        return {
            "status": overall_status.value,
            "message": f"{healthy_checks}/{total_checks} checks passing",
            "timestamp": datetime.now(timezone.utc).isoformat(),
            "checks": [result.to_dict() for result in results],
            "summary": {
                "total": total_checks,
                "healthy": healthy_checks,
                "degraded": sum(1 for r in results if r.status == HealthStatus.DEGRADED),
                "unhealthy": sum(1 for r in results if r.status == HealthStatus.UNHEALTHY),
                "unknown": sum(1 for r in results if r.status == HealthStatus.UNKNOWN)
            },
            "monitoring_enabled": self.monitoring_enabled
        }
    
    def get_check_history(self, check_name: str, limit: int = 10) -> List[Dict[str, Any]]:
        """Get history for specific check"""
        history = []
        
        for result_dict in self.results_history[-limit:]:
            if check_name in result_dict:
                history.append(result_dict[check_name].to_dict())
        
        return history
    
    def get_statistics(self) -> Dict[str, Any]:
        """Get health check statistics"""
        checks = self.registry.get_all_checks()
        
        return {
            "total_checks": len(checks),
            "enabled_checks": sum(1 for c in checks if c.enabled),
            "critical_checks": sum(1 for c in checks if c.critical),
            "groups": list(self.registry.groups.keys()),
            "monitoring_enabled": self.monitoring_enabled,
            "monitoring_interval": self.monitoring_interval,
            "history_size": len(self.results_history),
            "check_statistics": {
                check.name: check.get_statistics()
                for check in checks
            }
        }

# Global health check service
_health_service: Optional[HealthCheckService] = None

def get_health_service() -> HealthCheckService:
    """Get the global health check service"""
    global _health_service
    
    if _health_service is None:
        _health_service = HealthCheckService()
    
    return _health_service

# Convenience functions
def register_health_check(name: str, check_func: Callable[[], HealthCheckResult],
                         check_type: CheckType = CheckType.LIVENESS,
                         group: Optional[str] = None, **kwargs) -> None:
    """Register a health check"""
    health_check = HealthCheck(name, check_func, check_type, **kwargs)
    get_health_service().register_check(health_check, group)

def register_component(component: IHealthCheckable, name: Optional[str] = None,
                      group: Optional[str] = None) -> None:
    """Register a component for health checking"""
    get_health_service().register_component(component, name, group)

def get_health_status() -> Dict[str, Any]:
    """Get overall health status"""
    return get_health_service().health_check()

# Decorators
def health_check_endpoint(func):
    """Decorator to create health check endpoint"""
    def wrapper(*args, **kwargs):
        try:
            health_data = get_health_status()
            
            # Set HTTP status code based on health
            status_code = 200
            if health_data["status"] == "unhealthy":
                status_code = 503
            elif health_data["status"] == "degraded":
                status_code = 200  # Still accepting traffic
            
            return health_data, status_code
            
        except Exception as e:
            logger.error(f"Health check endpoint error: {e}")
            return {
                "status": "unhealthy",
                "message": "Health check failed",
                "error": str(e)
            }, 503
    
    return wrapper