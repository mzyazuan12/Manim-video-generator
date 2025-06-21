#!/usr/bin/env python3
"""
Monitoring and Metrics System for TutorGPT

Provides comprehensive monitoring, metrics collection,
and observability for the application.
"""

import time
import logging
import threading
import psutil
import json
from typing import Dict, Any, Optional, List, Callable, Union
from dataclasses import dataclass, field
from collections import defaultdict, deque
from datetime import datetime, timezone, timedelta
from contextlib import contextmanager
from functools import wraps
from enum import Enum

from interfaces import IMetricsProvider, IPerformanceMonitor

logger = logging.getLogger(__name__)

class MetricType(Enum):
    """Types of metrics"""
    COUNTER = "counter"
    GAUGE = "gauge"
    HISTOGRAM = "histogram"
    TIMER = "timer"
    RATE = "rate"

class AlertLevel(Enum):
    """Alert severity levels"""
    INFO = "info"
    WARNING = "warning"
    ERROR = "error"
    CRITICAL = "critical"

@dataclass
class MetricValue:
    """Metric value with metadata"""
    value: Union[int, float]
    timestamp: datetime = field(default_factory=lambda: datetime.now(timezone.utc))
    tags: Dict[str, str] = field(default_factory=dict)
    
@dataclass
class Alert:
    """Alert definition"""
    name: str
    level: AlertLevel
    message: str
    metric_name: str
    threshold: float
    operator: str  # gt, lt, gte, lte, eq, ne
    duration: int  # seconds
    triggered_at: Optional[datetime] = None
    resolved_at: Optional[datetime] = None
    
    def is_triggered(self, value: float) -> bool:
        """Check if alert should be triggered"""
        if self.operator == "gt":
            return value > self.threshold
        elif self.operator == "lt":
            return value < self.threshold
        elif self.operator == "gte":
            return value >= self.threshold
        elif self.operator == "lte":
            return value <= self.threshold
        elif self.operator == "eq":
            return value == self.threshold
        elif self.operator == "ne":
            return value != self.threshold
        return False

class MetricsCollector:
    """Collects and stores metrics"""
    
    def __init__(self, max_history: int = 1000):
        self.metrics: Dict[str, List[MetricValue]] = defaultdict(list)
        self.max_history = max_history
        self._lock = threading.Lock()
        
    def record(self, name: str, value: Union[int, float], 
              metric_type: MetricType = MetricType.GAUGE,
              tags: Optional[Dict[str, str]] = None) -> None:
        """Record a metric value"""
        with self._lock:
            metric_value = MetricValue(value=value, tags=tags or {})
            self.metrics[name].append(metric_value)
            
            # Keep only recent history
            if len(self.metrics[name]) > self.max_history:
                self.metrics[name] = self.metrics[name][-self.max_history:]
    
    def increment(self, name: str, value: Union[int, float] = 1,
                 tags: Optional[Dict[str, str]] = None) -> None:
        """Increment a counter metric"""
        with self._lock:
            if name in self.metrics and self.metrics[name]:
                current_value = self.metrics[name][-1].value
                new_value = current_value + value
            else:
                new_value = value
            
            self.record(name, new_value, MetricType.COUNTER, tags)
    
    def get_latest(self, name: str) -> Optional[MetricValue]:
        """Get latest metric value"""
        with self._lock:
            if name in self.metrics and self.metrics[name]:
                return self.metrics[name][-1]
            return None
    
    def get_history(self, name: str, limit: Optional[int] = None) -> List[MetricValue]:
        """Get metric history"""
        with self._lock:
            history = self.metrics.get(name, [])
            if limit:
                return history[-limit:]
            return history.copy()
    
    def get_average(self, name: str, duration_seconds: int = 300) -> Optional[float]:
        """Get average value over duration"""
        cutoff = datetime.now(timezone.utc) - timedelta(seconds=duration_seconds)
        
        with self._lock:
            values = [
                mv.value for mv in self.metrics.get(name, [])
                if mv.timestamp >= cutoff
            ]
            
            if values:
                return sum(values) / len(values)
            return None
    
    def get_rate(self, name: str, duration_seconds: int = 60) -> Optional[float]:
        """Get rate of change over duration"""
        cutoff = datetime.now(timezone.utc) - timedelta(seconds=duration_seconds)
        
        with self._lock:
            recent_values = [
                mv for mv in self.metrics.get(name, [])
                if mv.timestamp >= cutoff
            ]
            
            if len(recent_values) < 2:
                return None
            
            # Calculate rate as change per second
            first_value = recent_values[0].value
            last_value = recent_values[-1].value
            time_diff = (recent_values[-1].timestamp - recent_values[0].timestamp).total_seconds()
            
            if time_diff > 0:
                return (last_value - first_value) / time_diff
            return None
    
    def clear(self, name: Optional[str] = None) -> None:
        """Clear metrics"""
        with self._lock:
            if name:
                self.metrics.pop(name, None)
            else:
                self.metrics.clear()

class PerformanceTimer:
    """Context manager for timing operations"""
    
    def __init__(self, metrics_collector: MetricsCollector, 
                 metric_name: str, tags: Optional[Dict[str, str]] = None):
        self.metrics_collector = metrics_collector
        self.metric_name = metric_name
        self.tags = tags or {}
        self.start_time = None
        
    def __enter__(self):
        self.start_time = time.time()
        return self
        
    def __exit__(self, exc_type, exc_val, exc_tb):
        if self.start_time:
            duration = time.time() - self.start_time
            self.metrics_collector.record(
                self.metric_name, 
                duration, 
                MetricType.TIMER, 
                self.tags
            )

class SystemMonitor:
    """Monitors system resources"""
    
    def __init__(self, metrics_collector: MetricsCollector):
        self.metrics_collector = metrics_collector
        self.monitoring = False
        self.monitor_thread = None
        self.interval = 30  # seconds
        
    def start(self, interval: int = 30) -> None:
        """Start system monitoring"""
        if self.monitoring:
            return
        
        self.interval = interval
        self.monitoring = True
        self.monitor_thread = threading.Thread(target=self._monitor_loop, daemon=True)
        self.monitor_thread.start()
        logger.info(f"System monitoring started with {interval}s interval")
    
    def stop(self) -> None:
        """Stop system monitoring"""
        self.monitoring = False
        if self.monitor_thread:
            self.monitor_thread.join(timeout=5)
        logger.info("System monitoring stopped")
    
    def _monitor_loop(self) -> None:
        """Main monitoring loop"""
        while self.monitoring:
            try:
                self._collect_system_metrics()
                time.sleep(self.interval)
            except Exception as e:
                logger.error(f"Error in system monitoring: {e}")
                time.sleep(self.interval)
    
    def _collect_system_metrics(self) -> None:
        """Collect system metrics"""
        # CPU metrics
        cpu_percent = psutil.cpu_percent(interval=1)
        self.metrics_collector.record("system.cpu.usage_percent", cpu_percent)
        
        # Memory metrics
        memory = psutil.virtual_memory()
        self.metrics_collector.record("system.memory.usage_percent", memory.percent)
        self.metrics_collector.record("system.memory.available_bytes", memory.available)
        self.metrics_collector.record("system.memory.used_bytes", memory.used)
        
        # Disk metrics
        disk = psutil.disk_usage('/')
        self.metrics_collector.record("system.disk.usage_percent", 
                                    (disk.used / disk.total) * 100)
        self.metrics_collector.record("system.disk.free_bytes", disk.free)
        
        # Network metrics
        network = psutil.net_io_counters()
        self.metrics_collector.record("system.network.bytes_sent", network.bytes_sent)
        self.metrics_collector.record("system.network.bytes_recv", network.bytes_recv)
        
        # Process metrics
        process = psutil.Process()
        self.metrics_collector.record("process.memory.rss_bytes", process.memory_info().rss)
        self.metrics_collector.record("process.cpu.usage_percent", process.cpu_percent())
        self.metrics_collector.record("process.threads.count", process.num_threads())
        
        # File descriptors (Unix only)
        try:
            self.metrics_collector.record("process.fds.count", process.num_fds())
        except AttributeError:
            pass  # Windows doesn't have num_fds

class AlertManager:
    """Manages alerts and notifications"""
    
    def __init__(self, metrics_collector: MetricsCollector):
        self.metrics_collector = metrics_collector
        self.alerts: Dict[str, Alert] = {}
        self.alert_states: Dict[str, Dict[str, Any]] = {}
        self.handlers: List[Callable[[Alert], None]] = []
        self._lock = threading.Lock()
        
    def add_alert(self, alert: Alert) -> None:
        """Add an alert"""
        with self._lock:
            self.alerts[alert.name] = alert
            self.alert_states[alert.name] = {
                "triggered": False,
                "trigger_start": None,
                "last_check": None
            }
        logger.info(f"Added alert: {alert.name}")
    
    def remove_alert(self, name: str) -> None:
        """Remove an alert"""
        with self._lock:
            self.alerts.pop(name, None)
            self.alert_states.pop(name, None)
        logger.info(f"Removed alert: {name}")
    
    def add_handler(self, handler: Callable[[Alert], None]) -> None:
        """Add alert handler"""
        self.handlers.append(handler)
    
    def check_alerts(self) -> None:
        """Check all alerts"""
        now = datetime.now(timezone.utc)
        
        with self._lock:
            for alert_name, alert in self.alerts.items():
                try:
                    self._check_single_alert(alert, now)
                except Exception as e:
                    logger.error(f"Error checking alert {alert_name}: {e}")
    
    def _check_single_alert(self, alert: Alert, now: datetime) -> None:
        """Check a single alert"""
        metric_value = self.metrics_collector.get_latest(alert.metric_name)
        if not metric_value:
            return
        
        state = self.alert_states[alert.name]
        is_condition_met = alert.is_triggered(metric_value.value)
        
        if is_condition_met:
            if not state["triggered"]:
                # Start tracking trigger duration
                state["trigger_start"] = now
            elif state["trigger_start"]:
                # Check if duration threshold is met
                trigger_duration = (now - state["trigger_start"]).total_seconds()
                if trigger_duration >= alert.duration and not state["triggered"]:
                    # Trigger alert
                    alert.triggered_at = now
                    state["triggered"] = True
                    self._fire_alert(alert)
        else:
            if state["triggered"]:
                # Resolve alert
                alert.resolved_at = now
                state["triggered"] = False
                state["trigger_start"] = None
                self._resolve_alert(alert)
            else:
                # Reset trigger start if condition is not met
                state["trigger_start"] = None
        
        state["last_check"] = now
    
    def _fire_alert(self, alert: Alert) -> None:
        """Fire an alert"""
        logger.warning(f"Alert triggered: {alert.name} - {alert.message}")
        
        for handler in self.handlers:
            try:
                handler(alert)
            except Exception as e:
                logger.error(f"Error in alert handler: {e}")
    
    def _resolve_alert(self, alert: Alert) -> None:
        """Resolve an alert"""
        logger.info(f"Alert resolved: {alert.name}")
    
    def get_active_alerts(self) -> List[Alert]:
        """Get currently active alerts"""
        with self._lock:
            return [
                alert for alert_name, alert in self.alerts.items()
                if self.alert_states[alert_name]["triggered"]
            ]

class MonitoringSystem(IMetricsProvider, IPerformanceMonitor):
    """Main monitoring system"""
    
    def __init__(self):
        self.metrics_collector = MetricsCollector()
        self.system_monitor = SystemMonitor(self.metrics_collector)
        self.alert_manager = AlertManager(self.metrics_collector)
        self.started = False
        
        # Setup default alerts
        self._setup_default_alerts()
        
        logger.info("Monitoring system initialized")
    
    def start(self, system_monitoring_interval: int = 30) -> None:
        """Start monitoring"""
        if self.started:
            return
        
        self.system_monitor.start(system_monitoring_interval)
        
        # Start alert checking thread
        self._start_alert_checking()
        
        self.started = True
        logger.info("Monitoring system started")
    
    def stop(self) -> None:
        """Stop monitoring"""
        if not self.started:
            return
        
        self.system_monitor.stop()
        self.started = False
        logger.info("Monitoring system stopped")
    
    def _start_alert_checking(self) -> None:
        """Start alert checking thread"""
        def alert_loop():
            while self.started:
                try:
                    self.alert_manager.check_alerts()
                    time.sleep(10)  # Check alerts every 10 seconds
                except Exception as e:
                    logger.error(f"Error in alert checking: {e}")
                    time.sleep(10)
        
        alert_thread = threading.Thread(target=alert_loop, daemon=True)
        alert_thread.start()
    
    def _setup_default_alerts(self) -> None:
        """Setup default system alerts"""
        # High CPU usage
        self.alert_manager.add_alert(Alert(
            name="high_cpu_usage",
            level=AlertLevel.WARNING,
            message="High CPU usage detected",
            metric_name="system.cpu.usage_percent",
            threshold=80.0,
            operator="gt",
            duration=60  # 1 minute
        ))
        
        # High memory usage
        self.alert_manager.add_alert(Alert(
            name="high_memory_usage",
            level=AlertLevel.WARNING,
            message="High memory usage detected",
            metric_name="system.memory.usage_percent",
            threshold=85.0,
            operator="gt",
            duration=60
        ))
        
        # Low disk space
        self.alert_manager.add_alert(Alert(
            name="low_disk_space",
            level=AlertLevel.ERROR,
            message="Low disk space detected",
            metric_name="system.disk.usage_percent",
            threshold=90.0,
            operator="gt",
            duration=300  # 5 minutes
        ))
    
    # IMetricsProvider implementation
    def record_metric(self, name: str, value: Union[int, float], 
                     tags: Optional[Dict[str, str]] = None) -> None:
        """Record a metric"""
        self.metrics_collector.record(name, value, tags=tags)
    
    def increment_counter(self, name: str, value: Union[int, float] = 1,
                         tags: Optional[Dict[str, str]] = None) -> None:
        """Increment a counter"""
        self.metrics_collector.increment(name, value, tags)
    
    def get_metric_value(self, name: str) -> Optional[float]:
        """Get latest metric value"""
        metric_value = self.metrics_collector.get_latest(name)
        return metric_value.value if metric_value else None
    
    def get_metrics_summary(self) -> Dict[str, Any]:
        """Get metrics summary"""
        summary = {}
        
        # System metrics
        system_metrics = [
            "system.cpu.usage_percent",
            "system.memory.usage_percent",
            "system.disk.usage_percent",
            "process.memory.rss_bytes",
            "process.cpu.usage_percent"
        ]
        
        for metric_name in system_metrics:
            latest = self.metrics_collector.get_latest(metric_name)
            if latest:
                summary[metric_name] = {
                    "value": latest.value,
                    "timestamp": latest.timestamp.isoformat(),
                    "average_5m": self.metrics_collector.get_average(metric_name, 300)
                }
        
        # Active alerts
        summary["active_alerts"] = [
            {
                "name": alert.name,
                "level": alert.level.value,
                "message": alert.message,
                "triggered_at": alert.triggered_at.isoformat() if alert.triggered_at else None
            }
            for alert in self.alert_manager.get_active_alerts()
        ]
        
        return summary
    
    # IPerformanceMonitor implementation
    @contextmanager
    def measure_time(self, operation_name: str, tags: Optional[Dict[str, str]] = None):
        """Context manager for measuring operation time"""
        with PerformanceTimer(self.metrics_collector, f"operation.{operation_name}.duration", tags):
            yield
    
    def record_operation_time(self, operation_name: str, duration: float,
                            tags: Optional[Dict[str, str]] = None) -> None:
        """Record operation time"""
        self.metrics_collector.record(f"operation.{operation_name}.duration", duration, tags=tags)
    
    def get_performance_stats(self, operation_name: str) -> Dict[str, Any]:
        """Get performance statistics for operation"""
        metric_name = f"operation.{operation_name}.duration"
        
        return {
            "latest": self.metrics_collector.get_latest(metric_name),
            "average_5m": self.metrics_collector.get_average(metric_name, 300),
            "average_1h": self.metrics_collector.get_average(metric_name, 3600),
            "history": self.metrics_collector.get_history(metric_name, 100)
        }
    
    # Additional methods
    def add_alert(self, alert: Alert) -> None:
        """Add custom alert"""
        self.alert_manager.add_alert(alert)
    
    def add_alert_handler(self, handler: Callable[[Alert], None]) -> None:
        """Add alert handler"""
        self.alert_manager.add_handler(handler)
    
    def health_check(self) -> Dict[str, Any]:
        """Get system health status"""
        return {
            "monitoring_active": self.started,
            "metrics_count": len(self.metrics_collector.metrics),
            "alerts_count": len(self.alert_manager.alerts),
            "active_alerts_count": len(self.alert_manager.get_active_alerts()),
            "system_metrics": self.get_metrics_summary()
        }

# Global monitoring instance
_monitoring_system: Optional[MonitoringSystem] = None

def get_monitoring_system() -> MonitoringSystem:
    """Get the global monitoring system"""
    global _monitoring_system
    
    if _monitoring_system is None:
        _monitoring_system = MonitoringSystem()
    
    return _monitoring_system

# Decorators for easy monitoring
def monitor_performance(operation_name: str, tags: Optional[Dict[str, str]] = None):
    """Decorator to monitor function performance"""
    def decorator(func):
        @wraps(func)
        def wrapper(*args, **kwargs):
            monitoring = get_monitoring_system()
            with monitoring.measure_time(operation_name, tags):
                return func(*args, **kwargs)
        return wrapper
    return decorator

def count_calls(metric_name: str, tags: Optional[Dict[str, str]] = None):
    """Decorator to count function calls"""
    def decorator(func):
        @wraps(func)
        def wrapper(*args, **kwargs):
            monitoring = get_monitoring_system()
            monitoring.increment_counter(metric_name, tags=tags)
            return func(*args, **kwargs)
        return wrapper
    return decorator

# Default alert handlers
def log_alert_handler(alert: Alert) -> None:
    """Log alert to logger"""
    level_map = {
        AlertLevel.INFO: logging.INFO,
        AlertLevel.WARNING: logging.WARNING,
        AlertLevel.ERROR: logging.ERROR,
        AlertLevel.CRITICAL: logging.CRITICAL
    }
    
    logger.log(
        level_map.get(alert.level, logging.WARNING),
        f"ALERT [{alert.level.value.upper()}] {alert.name}: {alert.message}"
    )