#!/usr/bin/env python3
"""
Celery Worker Configuration for Video Generation

This file configures and starts Celery workers for asynchronous video generation.
Run with: celery -A celery_worker worker --loglevel=info
"""

import os
import sys
from celery import Celery
from celery.signals import worker_ready, worker_shutdown
import redis
import logging

# Add the current directory to Python path
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

# Import the app and celery instance
from app import celery, logger

# Configure Celery worker settings
celery.conf.update(
    # Task routing
    task_routes={
        'generate_video_async': {'queue': 'video_generation'},
        'cleanup_temp_files': {'queue': 'maintenance'}
    },
    
    # Worker settings
    worker_prefetch_multiplier=1,  # Process one task at a time
    task_acks_late=True,  # Acknowledge tasks after completion
    worker_disable_rate_limits=False,
    
    # Task time limits
    task_time_limit=1800,  # 30 minutes hard limit
    task_soft_time_limit=200,  # Just above Manim timeout (180s + 20s buffer)
    
    # Result backend settings
    result_expires=3600,  # Results expire after 1 hour
    
    # Serialization
    task_serializer='json',
    accept_content=['json'],
    result_serializer='json',
    
    # Timezone
    timezone='UTC',
    enable_utc=True,
    
    # Error handling
    task_reject_on_worker_lost=True,
    task_ignore_result=False,
    
    # Memory management
    worker_max_tasks_per_child=50,  # Restart worker after 50 tasks
    worker_max_memory_per_child=2000000,  # 2GB memory limit per worker
)

@worker_ready.connect
def worker_ready_handler(sender=None, **kwargs):
    """Called when worker is ready to receive tasks."""
    logger.info(f"Celery worker {sender.hostname} is ready")
    
    # Test Redis connection
    try:
        redis_client = redis.Redis.from_url(os.getenv('REDIS_URL', 'redis://localhost:6379/0'))
        redis_client.ping()
        logger.info("Redis connection successful")
    except Exception as e:
        logger.error(f"Redis connection failed: {e}")
    
    # Log worker configuration
    logger.info(f"Worker configuration:")
    logger.info(f"  - Max tasks per child: {celery.conf.worker_max_tasks_per_child}")
    logger.info(f"  - Max memory per child: {celery.conf.worker_max_memory_per_child} bytes")
    logger.info(f"  - Task time limit: {celery.conf.task_time_limit}s")
    logger.info(f"  - Prefetch multiplier: {celery.conf.worker_prefetch_multiplier}")

@worker_shutdown.connect
def worker_shutdown_handler(sender=None, **kwargs):
    """Called when worker is shutting down."""
    logger.info(f"Celery worker {sender.hostname} is shutting down")
    
    # Cleanup any remaining temporary files
    try:
        from app import cleanup_old_files
        import tempfile
        cleanup_old_files(tempfile.gettempdir())
        logger.info("Temporary files cleaned up")
    except Exception as e:
        logger.error(f"Cleanup failed during shutdown: {e}")

if __name__ == '__main__':
    # Start the worker
    celery.start()