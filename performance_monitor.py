#!/usr/bin/env python3
"""
Performance Monitor for TutorGPT

Centralized performance monitoring, metrics collection,
and system resource management.
"""

import os
import time
import psutil
import threading
import logging
from typing import Dict, Any, Optional, List, Tuple, Union
from dataclasses import dataclass, field
from enum import Enum
from collections import deque, defaultdict
import json
from datetime import datetime, timedelta

from config import get_config

logger = logging.getLogger(__name__)

class MetricType(Enum):
    """Types of performance metrics"""
    CPU_USAGE = "cpu_usage"
    MEMORY_USAGE = "memory_usage"
    DISK_USAGE = "disk_usage"
    NETWORK_IO = "network_io"
    PROCESS_COUNT = "process_count"
    REQUEST_COUNT = "request_count"
    REQUEST_DURATION = "request_duration"
    ERROR_COUNT = "error_count"
    CACHE_HIT_RATE = "cache_hit_rate"
    LLM_REQUEST_COUNT = "llm_request_count"
    LLM_REQUEST_DURATION = "llm_request_duration"
    VIDEO_GENERATION_COUNT = "video_generation_count"
    VIDEO_GENERATION_DURATION = "video_generation_duration"

class AlertLevel(Enum):
    """Alert severity levels"""
    INFO = "info"
    WARNING = "warning"
    ERROR = "error"
    CRITICAL = "critical"

@dataclass
class MetricPoint:
    """Single metric data point"""
    timestamp: float
    value: Union[int, float]
    metadata: Dict[str, Any] = field(default_factory=dict)

@dataclass
class SystemMetrics:
    """System resource metrics"""
    cpu_percent: float
    memory_percent: float
    memory_available: int
    memory_used: int
    disk_percent: float
    disk_free: int
    disk_used: int
    network_bytes_sent: int
    network_bytes_recv: int
    process_count: int
    timestamp: float = field(default_factory=time.time)

@dataclass
class ApplicationMetrics:
    """Application-specific metrics"""
    request_count: int = 0
    error_count: int = 0
    avg_request_duration: float = 0.0
    cache_hit_rate: float = 0.0
    llm_request_count: int = 0
    avg_llm_duration: float = 0.0
    video_generation_count: int = 0
    avg_video_duration: float = 0.0
    active_connections: int = 0
    timestamp: float = field(default_factory=time.time)

@dataclass
class PerformanceAlert:
    """Performance alert"""
    level: AlertLevel
    metric_type: MetricType
    message: str
    value: Union[int, float]
    threshold: Union[int, float]
    timestamp: float = field(default_factory=time.time)
    resolved: bool = False

class MetricCollector:
    """Collects and stores performance metrics"""
    
    def __init__(self, max_points: int = 1000):
        self.config = get_config()
        self.max_points = max_points
        self.metrics: Dict[MetricType, deque] = defaultdict(lambda: deque(maxlen=max_points))
        self.lock = threading.RLock()
        
        # Initialize network counters
        self._last_network_io = psutil.net_io_counters()
        self._last_network_time = time.time()
    
    def add_metric(self, metric_type: MetricType, value: Union[int, float], 
                  metadata: Optional[Dict[str, Any]] = None):
        """Add a metric point"""
        with self.lock:
            point = MetricPoint(
                timestamp=time.time(),
                value=value,
                metadata=metadata or {}
            )
            self.metrics[metric_type].append(point)
    
    def get_metrics(self, metric_type: MetricType, 
                   since: Optional[float] = None) -> List[MetricPoint]:
        """Get metrics of a specific type"""
        with self.lock:
            points = list(self.metrics[metric_type])
            
            if since is not None:
                points = [p for p in points if p.timestamp >= since]
            
            return points
    
    def get_latest_metric(self, metric_type: MetricType) -> Optional[MetricPoint]:
        """Get the latest metric point"""
        with self.lock:
            points = self.metrics[metric_type]
            return points[-1] if points else None
    
    def get_average(self, metric_type: MetricType, 
                   since: Optional[float] = None) -> Optional[float]:
        """Get average value for a metric type"""
        points = self.get_metrics(metric_type, since)
        
        if not points:
            return None
        
        return sum(p.value for p in points) / len(points)
    
    def collect_system_metrics(self) -> SystemMetrics:
        """Collect current system metrics"""
        try:
            # CPU usage
            cpu_percent = psutil.cpu_percent(interval=0.1)
            
            # Memory usage
            memory = psutil.virtual_memory()
            
            # Disk usage
            disk = psutil.disk_usage('/')
            
            # Network I/O (calculate rate)
            current_network = psutil.net_io_counters()
            current_time = time.time()
            
            time_delta = current_time - self._last_network_time
            bytes_sent_rate = 0
            bytes_recv_rate = 0
            
            if time_delta > 0:
                bytes_sent_rate = (current_network.bytes_sent - self._last_network_io.bytes_sent) / time_delta
                bytes_recv_rate = (current_network.bytes_recv - self._last_network_io.bytes_recv) / time_delta
            
            self._last_network_io = current_network
            self._last_network_time = current_time
            
            # Process count
            process_count = len(psutil.pids())
            
            metrics = SystemMetrics(
                cpu_percent=cpu_percent,
                memory_percent=memory.percent,
                memory_available=memory.available,
                memory_used=memory.used,
                disk_percent=disk.percent,
                disk_free=disk.free,
                disk_used=disk.used,
                network_bytes_sent=int(bytes_sent_rate),
                network_bytes_recv=int(bytes_recv_rate),
                process_count=process_count
            )
            
            # Store metrics
            self.add_metric(MetricType.CPU_USAGE, cpu_percent)
            self.add_metric(MetricType.MEMORY_USAGE, memory.percent)
            self.add_metric(MetricType.DISK_USAGE, disk.percent)
            self.add_metric(MetricType.PROCESS_COUNT, process_count)
            
            return metrics
            
        except Exception as e:
            logger.error(f"Error collecting system metrics: {str(e)}")
            # Return default metrics
            return SystemMetrics(
                cpu_percent=0.0,
                memory_percent=0.0,
                memory_available=0,
                memory_used=0,
                disk_percent=0.0,
                disk_free=0,
                disk_used=0,
                network_bytes_sent=0,
                network_bytes_recv=0,
                process_count=0
            )
    
    def clear_old_metrics(self, older_than_hours: int = 24):
        """Clear metrics older than specified hours"""
        cutoff_time = time.time() - (older_than_hours * 3600)
        
        with self.lock:
            for metric_type in self.metrics:
                # Convert deque to list, filter, and recreate deque
                points = list(self.metrics[metric_type])
                filtered_points = [p for p in points if p.timestamp >= cutoff_time]
                
                self.metrics[metric_type].clear()
                self.metrics[metric_type].extend(filtered_points)
    
    def get_metrics_summary(self) -> Dict[str, Any]:
        """Get summary of all metrics"""
        summary = {}
        
        with self.lock:
            for metric_type in MetricType:
                points = list(self.metrics[metric_type])
                
                if points:
                    values = [p.value for p in points]
                    summary[metric_type.value] = {
                        "count": len(values),
                        "latest": values[-1],
                        "average": sum(values) / len(values),
                        "min": min(values),
                        "max": max(values),
                        "last_updated": points[-1].timestamp
                    }
                else:
                    summary[metric_type.value] = {
                        "count": 0,
                        "latest": None,
                        "average": None,
                        "min": None,
                        "max": None,
                        "last_updated": None
                    }
        
        return summary

class AlertManager:
    """Manages performance alerts and thresholds"""
    
    def __init__(self):
        self.config = get_config()
        self.alerts: List[PerformanceAlert] = []
        self.alert_thresholds = self._load_default_thresholds()
        self.lock = threading.RLock()
    
    def _load_default_thresholds(self) -> Dict[MetricType, Dict[AlertLevel, float]]:
        """Load default alert thresholds"""
        return {
            MetricType.CPU_USAGE: {
                AlertLevel.WARNING: 70.0,
                AlertLevel.ERROR: 85.0,
                AlertLevel.CRITICAL: 95.0
            },
            MetricType.MEMORY_USAGE: {
                AlertLevel.WARNING: 75.0,
                AlertLevel.ERROR: 90.0,
                AlertLevel.CRITICAL: 95.0
            },
            MetricType.DISK_USAGE: {
                AlertLevel.WARNING: 80.0,
                AlertLevel.ERROR: 90.0,
                AlertLevel.CRITICAL: 95.0
            },
            MetricType.REQUEST_DURATION: {
                AlertLevel.WARNING: 10.0,  # Increased from 5.0 to accommodate web search
                AlertLevel.ERROR: 25.0,    # Increased from 10.0 to accommodate web search
                AlertLevel.CRITICAL: 45.0  # Increased from 30.0 for extreme cases
            },
            MetricType.ERROR_COUNT: {
                AlertLevel.WARNING: 10,
                AlertLevel.ERROR: 50,
                AlertLevel.CRITICAL: 100
            }
        }
    
    def check_metric(self, metric_type: MetricType, value: Union[int, float], 
                    operation_type: Optional[str] = None) -> Optional[PerformanceAlert]:
        """Check if a metric value triggers an alert"""
        if metric_type not in self.alert_thresholds:
            return None
        
        thresholds = self.alert_thresholds[metric_type].copy()
        
        # Apply operation-specific threshold adjustments
        if metric_type == MetricType.REQUEST_DURATION and operation_type:
            if operation_type in ['web_search', 'chat_with_search']:
                # More lenient thresholds for web search operations
                thresholds[AlertLevel.WARNING] = 15.0
                thresholds[AlertLevel.ERROR] = 30.0
                thresholds[AlertLevel.CRITICAL] = 60.0
            elif operation_type in ['video_generation', 'manim_render']:
                # Even more lenient for video generation
                thresholds[AlertLevel.WARNING] = 30.0
                thresholds[AlertLevel.ERROR] = 60.0
                thresholds[AlertLevel.CRITICAL] = 120.0
        
        # Check thresholds in order of severity
        for level in [AlertLevel.CRITICAL, AlertLevel.ERROR, AlertLevel.WARNING]:
            if level in thresholds and value >= thresholds[level]:
                alert = PerformanceAlert(
                    level=level,
                    metric_type=metric_type,
                    message=f"{metric_type.value} is {value} (threshold: {thresholds[level]}) for {operation_type or 'general'} operation",
                    value=value,
                    threshold=thresholds[level]
                )
                
                self.add_alert(alert)
                return alert
        
        return None
    
    def add_alert(self, alert: PerformanceAlert):
        """Add an alert"""
        with self.lock:
            self.alerts.append(alert)
            
            # Log the alert
            log_level = {
                AlertLevel.INFO: logging.INFO,
                AlertLevel.WARNING: logging.WARNING,
                AlertLevel.ERROR: logging.ERROR,
                AlertLevel.CRITICAL: logging.CRITICAL
            }.get(alert.level, logging.INFO)
            
            logger.log(log_level, f"Performance Alert [{alert.level.value.upper()}]: {alert.message}")
    
    def get_active_alerts(self) -> List[PerformanceAlert]:
        """Get all active (unresolved) alerts"""
        with self.lock:
            return [alert for alert in self.alerts if not alert.resolved]
    
    def get_recent_alerts(self, hours: int = 24) -> List[PerformanceAlert]:
        """Get alerts from the last N hours"""
        cutoff_time = time.time() - (hours * 3600)
        
        with self.lock:
            return [alert for alert in self.alerts if alert.timestamp >= cutoff_time]
    
    def resolve_alert(self, alert: PerformanceAlert):
        """Mark an alert as resolved"""
        with self.lock:
            alert.resolved = True
            logger.info(f"Alert resolved: {alert.message}")
    
    def clear_old_alerts(self, older_than_days: int = 7):
        """Clear alerts older than specified days"""
        cutoff_time = time.time() - (older_than_days * 24 * 3600)
        
        with self.lock:
            self.alerts = [alert for alert in self.alerts if alert.timestamp >= cutoff_time]

class PerformanceMonitor:
    """Main performance monitoring system"""
    
    def __init__(self):
        self.config = get_config()
        self.collector = MetricCollector()
        self.alert_manager = AlertManager()
        self.monitoring_active = False
        self.monitor_thread = None
        self.app_metrics = ApplicationMetrics()
        self.lock = threading.RLock()
    
    def start_monitoring(self, interval: float = 30.0):
        """Start background monitoring"""
        if self.monitoring_active:
            logger.warning("Monitoring is already active")
            return
        
        self.monitoring_active = True
        self.monitor_thread = threading.Thread(
            target=self._monitoring_loop,
            args=(interval,),
            daemon=True
        )
        self.monitor_thread.start()
        logger.info(f"Performance monitoring started (interval: {interval}s)")
    
    def stop_monitoring(self):
        """Stop background monitoring"""
        self.monitoring_active = False
        if self.monitor_thread:
            self.monitor_thread.join(timeout=5.0)
        logger.info("Performance monitoring stopped")
    
    def _monitoring_loop(self, interval: float):
        """Background monitoring loop"""
        while self.monitoring_active:
            try:
                # Collect system metrics
                system_metrics = self.collector.collect_system_metrics()
                
                # Check for alerts
                self.alert_manager.check_metric(MetricType.CPU_USAGE, system_metrics.cpu_percent)
                self.alert_manager.check_metric(MetricType.MEMORY_USAGE, system_metrics.memory_percent)
                self.alert_manager.check_metric(MetricType.DISK_USAGE, system_metrics.disk_percent)
                
                # Clean up old data periodically
                if int(time.time()) % 3600 == 0:  # Every hour
                    self.collector.clear_old_metrics()
                    self.alert_manager.clear_old_alerts()
                
                time.sleep(interval)
                
            except Exception as e:
                logger.error(f"Error in monitoring loop: {str(e)}")
                time.sleep(interval)
    
    def record_request(self, duration: float, success: bool = True, operation_type: Optional[str] = None):
        """Record a request metric"""
        with self.lock:
            self.app_metrics.request_count += 1
            if not success:
                self.app_metrics.error_count += 1
            
            # Update average duration
            current_avg = self.app_metrics.avg_request_duration
            count = self.app_metrics.request_count
            self.app_metrics.avg_request_duration = ((current_avg * (count - 1)) + duration) / count
            
            # Store in collector
            self.collector.add_metric(MetricType.REQUEST_DURATION, duration)
            self.collector.add_metric(MetricType.REQUEST_COUNT, 1)
            
            if not success:
                self.collector.add_metric(MetricType.ERROR_COUNT, 1)
            
            # Check for alerts with operation type context
            self.alert_manager.check_metric(MetricType.REQUEST_DURATION, duration, operation_type)
    
    def record_llm_request(self, duration: float, success: bool = True):
        """Record an LLM request metric"""
        with self.lock:
            self.app_metrics.llm_request_count += 1
            
            # Update average duration
            current_avg = self.app_metrics.avg_llm_duration
            count = self.app_metrics.llm_request_count
            self.app_metrics.avg_llm_duration = ((current_avg * (count - 1)) + duration) / count
            
            # Store in collector
            self.collector.add_metric(MetricType.LLM_REQUEST_DURATION, duration)
            self.collector.add_metric(MetricType.LLM_REQUEST_COUNT, 1)
    
    def record_video_generation(self, duration: float, success: bool = True):
        """Record a video generation metric"""
        with self.lock:
            self.app_metrics.video_generation_count += 1
            
            # Update average duration
            current_avg = self.app_metrics.avg_video_duration
            count = self.app_metrics.video_generation_count
            self.app_metrics.avg_video_duration = ((current_avg * (count - 1)) + duration) / count
            
            # Store in collector
            self.collector.add_metric(MetricType.VIDEO_GENERATION_DURATION, duration)
            self.collector.add_metric(MetricType.VIDEO_GENERATION_COUNT, 1)
    
    def record_cache_hit(self, hit: bool):
        """Record a cache hit/miss"""
        with self.lock:
            # Simple hit rate calculation (could be improved with sliding window)
            total_requests = self.app_metrics.request_count
            if total_requests > 0:
                current_hits = self.app_metrics.cache_hit_rate * total_requests
                new_hits = current_hits + (1 if hit else 0)
                self.app_metrics.cache_hit_rate = new_hits / total_requests
            
            # Store in collector
            self.collector.add_metric(MetricType.CACHE_HIT_RATE, 1 if hit else 0)
    
    def get_system_status(self) -> Dict[str, Any]:
        """Get current system status"""
        system_metrics = self.collector.collect_system_metrics()
        active_alerts = self.alert_manager.get_active_alerts()
        
        return {
            "system": {
                "cpu_percent": system_metrics.cpu_percent,
                "memory_percent": system_metrics.memory_percent,
                "memory_available_gb": system_metrics.memory_available / (1024**3),
                "disk_percent": system_metrics.disk_percent,
                "disk_free_gb": system_metrics.disk_free / (1024**3),
                "process_count": system_metrics.process_count,
                "network_bytes_sent_per_sec": system_metrics.network_bytes_sent,
                "network_bytes_recv_per_sec": system_metrics.network_bytes_recv
            },
            "application": {
                "request_count": self.app_metrics.request_count,
                "error_count": self.app_metrics.error_count,
                "error_rate": (self.app_metrics.error_count / max(1, self.app_metrics.request_count)) * 100,
                "avg_request_duration": self.app_metrics.avg_request_duration,
                "cache_hit_rate": self.app_metrics.cache_hit_rate * 100,
                "llm_request_count": self.app_metrics.llm_request_count,
                "avg_llm_duration": self.app_metrics.avg_llm_duration,
                "video_generation_count": self.app_metrics.video_generation_count,
                "avg_video_duration": self.app_metrics.avg_video_duration
            },
            "alerts": {
                "active_count": len(active_alerts),
                "active_alerts": [
                    {
                        "level": alert.level.value,
                        "metric": alert.metric_type.value,
                        "message": alert.message,
                        "timestamp": alert.timestamp
                    }
                    for alert in active_alerts
                ]
            },
            "timestamp": time.time()
        }
    
    def get_performance_stats(self) -> Dict[str, Any]:
        """Get detailed performance statistics"""
        metrics_summary = self.collector.get_metrics_summary()
        recent_alerts = self.alert_manager.get_recent_alerts(24)
        
        return {
            "metrics": metrics_summary,
            "alerts": {
                "recent_24h": len(recent_alerts),
                "by_level": {
                    level.value: len([a for a in recent_alerts if a.level == level])
                    for level in AlertLevel
                }
            },
            "uptime": time.time() - self.app_metrics.timestamp,
            "monitoring_active": self.monitoring_active
        }
    
    def reset_metrics(self):
        """Reset application metrics"""
        with self.lock:
            self.app_metrics = ApplicationMetrics()
            logger.info("Application metrics reset")

# Global performance monitor instance
_performance_monitor_instance = None

def get_performance_monitor() -> PerformanceMonitor:
    """Get global performance monitor instance (singleton pattern)"""
    global _performance_monitor_instance
    if _performance_monitor_instance is None:
        _performance_monitor_instance = PerformanceMonitor()
    return _performance_monitor_instance

def reload_performance_monitor() -> PerformanceMonitor:
    """Reload performance monitor (useful for testing)"""
    global _performance_monitor_instance
    if _performance_monitor_instance:
        _performance_monitor_instance.stop_monitoring()
    _performance_monitor_instance = None
    return get_performance_monitor()

# Decorator for monitoring function performance
def monitor_performance(metric_type: MetricType = MetricType.REQUEST_DURATION):
    """Decorator to monitor function performance"""
    def performance_decorator(func):
        def wrapper(*args, **kwargs):
            start_time = time.time()
            success = True
            
            try:
                result = func(*args, **kwargs)
                return result
            except Exception as e:
                success = False
                raise
            finally:
                duration = time.time() - start_time
                monitor = get_performance_monitor()
                
                if metric_type == MetricType.REQUEST_DURATION:
                    monitor.record_request(duration, success)
                elif metric_type == MetricType.LLM_REQUEST_DURATION:
                    monitor.record_llm_request(duration, success)
                elif metric_type == MetricType.VIDEO_GENERATION_DURATION:
                    monitor.record_video_generation(duration, success)
        
        return wrapper
    return performance_decorator

# Context manager for monitoring operations
class PerformanceContext:
    """Context manager for monitoring operations"""
    
    def __init__(self, operation_name: str, metric_type: MetricType = MetricType.REQUEST_DURATION):
        self.operation_name = operation_name
        self.metric_type = metric_type
        self.start_time = None
        self.monitor = get_performance_monitor()
    
    def __enter__(self):
        self.start_time = time.time()
        return self
    
    def __exit__(self, exc_type, exc_val, exc_tb):
        if self.start_time:
            duration = time.time() - self.start_time
            success = exc_type is None
            
            if self.metric_type == MetricType.REQUEST_DURATION:
                self.monitor.record_request(duration, success)
            elif self.metric_type == MetricType.LLM_REQUEST_DURATION:
                self.monitor.record_llm_request(duration, success)
            elif self.metric_type == MetricType.VIDEO_GENERATION_DURATION:
                self.monitor.record_video_generation(duration, success)
            
            logger.info(f"Operation '{self.operation_name}' completed in {duration:.2f}s (success: {success})")

if __name__ == '__main__':
    # Example usage and testing
    import logging
    logging.basicConfig(level=logging.INFO)
    
    # Test performance monitor
    monitor = get_performance_monitor()
    
    # Start monitoring
    monitor.start_monitoring(interval=5.0)
    
    # Simulate some operations
    monitor.record_request(1.5, True)
    monitor.record_request(2.3, True)
    monitor.record_request(0.8, False)
    
    monitor.record_llm_request(3.2, True)
    monitor.record_video_generation(45.6, True)
    
    monitor.record_cache_hit(True)
    monitor.record_cache_hit(False)
    monitor.record_cache_hit(True)
    
    # Get status
    status = monitor.get_system_status()
    print("System Status:")
    print(json.dumps(status, indent=2))
    
    # Test decorator
    @monitor_performance(MetricType.REQUEST_DURATION)
    def test_function():
        time.sleep(0.1)
        return "test result"
    
    result = test_function()
    print(f"Test function result: {result}")
    
    # Test context manager
    with PerformanceContext("test operation", MetricType.LLM_REQUEST_DURATION):
        time.sleep(0.2)
    
    # Get performance stats
    stats = monitor.get_performance_stats()
    print("\nPerformance Stats:")
    print(json.dumps(stats, indent=2))
    
    # Stop monitoring
    time.sleep(1)
    monitor.stop_monitoring()
    
    print("Performance monitor test completed")