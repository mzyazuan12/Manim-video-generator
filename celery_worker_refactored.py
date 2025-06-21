#!/usr/bin/env python3
"""
Refactored Celery Worker Configuration

Optimized worker configuration for the new asynchronous video generation system.
Run with: celery -A celery_worker_refactored worker --loglevel=info
"""

import os
import sys
import logging
from celery.signals import worker_ready, worker_shutdown, task_prerun, task_postrun
import redis

# Add the current directory to Python path
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

# Import the refactored app and celery instance
from app_refactored import celery, logger, cache_manager

# Configure optimized Celery worker settings
celery.conf.update(
    # Task routing - single queue for simplicity
    task_routes={
        'generate_video_task': {'queue': 'video_generation'}
    },
    
    # Worker settings optimized for video generation
    worker_prefetch_multiplier=1,  # Process one task at a time to avoid memory issues
    task_acks_late=True,  # Acknowledge tasks after completion
    worker_disable_rate_limits=False,
    
    # Time limits optimized for the new architecture
    task_time_limit=1800,  # 30 minutes hard limit
    task_soft_time_limit=1500,  # 25 minutes soft limit
    
    # Result backend settings
    result_expires=3600,  # Results expire after 1 hour
    
    # Serialization
    task_serializer='json',
    accept_content=['json'],
    result_serializer='json',
    
    # Timezone
    timezone='UTC',
    enable_utc=True,
    
    # Error handling - fail fast approach
    task_reject_on_worker_lost=True,
    task_ignore_result=False,
    task_track_started=True,
    
    # Memory management - aggressive cleanup
    worker_max_tasks_per_child=20,  # Restart worker after 20 tasks
    worker_max_memory_per_child=1500000,  # 1.5GB memory limit per worker
    
    # Concurrency settings
    worker_concurrency=2,  # Limit concurrent tasks
    
    # Task execution settings
    task_always_eager=False,  # Ensure tasks run asynchronously
    task_eager_propagates=True,  # Propagate exceptions in eager mode
    
    # Monitoring and logging
    worker_send_task_events=True,
    task_send_sent_event=True,
)


@worker_ready.connect
def worker_ready_handler(sender=None, **kwargs):
    """Called when worker is ready to receive tasks."""
    logger.info(f"🚀 Refactored Celery worker {sender.hostname} is ready")
    
    # Test Redis connection
    try:
        redis_client = redis.Redis.from_url(os.getenv('REDIS_URL', 'redis://localhost:6379/0'))
        redis_client.ping()
        logger.info("✅ Redis connection successful")
    except Exception as e:
        logger.error(f"❌ Redis connection failed: {e}")
    
    # Test cache manager
    try:
        test_key = cache_manager.get_cache_key('test', 'worker_startup')
        cache_manager.set(test_key, {'status': 'worker_ready'}, 60)
        cached_data = cache_manager.get(test_key)
        if cached_data:
            logger.info("✅ Cache manager working correctly")
            cache_manager.delete(test_key)
        else:
            logger.warning("⚠️ Cache manager test failed")
    except Exception as e:
        logger.error(f"❌ Cache manager test failed: {e}")
    
    # Log optimized worker configuration
    logger.info("📋 Optimized Worker Configuration:")
    logger.info(f"  • Max tasks per child: {celery.conf.worker_max_tasks_per_child}")
    logger.info(f"  • Max memory per child: {celery.conf.worker_max_memory_per_child / 1000000:.1f}MB")
    logger.info(f"  • Task time limit: {celery.conf.task_time_limit}s")
    logger.info(f"  • Prefetch multiplier: {celery.conf.worker_prefetch_multiplier}")
    logger.info(f"  • Concurrency: {celery.conf.worker_concurrency}")
    logger.info("🎯 Worker optimized for fast, reliable video generation")


@worker_shutdown.connect
def worker_shutdown_handler(sender=None, **kwargs):
    """Called when worker is shutting down."""
    logger.info(f"🛑 Refactored Celery worker {sender.hostname} is shutting down")
    
    # Cleanup temporary files
    try:
        import tempfile
        import shutil
        from pathlib import Path
        
        # Clean up any remaining temp directories
        temp_base = Path(tempfile.gettempdir())
        for temp_dir in temp_base.glob('tmp*'):
            if temp_dir.is_dir():
                try:
                    shutil.rmtree(temp_dir)
                    logger.info(f"🧹 Cleaned up temp directory: {temp_dir}")
                except Exception as e:
                    logger.warning(f"⚠️ Failed to clean temp directory {temp_dir}: {e}")
        
        logger.info("✅ Temporary files cleanup completed")
    except Exception as e:
        logger.error(f"❌ Cleanup failed during shutdown: {e}")


@task_prerun.connect
def task_prerun_handler(sender=None, task_id=None, task=None, args=None, kwargs=None, **kwds):
    """Called before task execution."""
    logger.info(f"🎬 Starting task {task.name} (ID: {task_id})")
    
    # Log memory usage before task
    try:
        import psutil
        process = psutil.Process()
        memory_mb = process.memory_info().rss / 1024 / 1024
        logger.info(f"📊 Memory usage before task: {memory_mb:.1f}MB")
    except ImportError:
        pass
    except Exception as e:
        logger.warning(f"⚠️ Memory check failed: {e}")


@task_postrun.connect
def task_postrun_handler(sender=None, task_id=None, task=None, args=None, kwargs=None, 
                        retval=None, state=None, **kwds):
    """Called after task execution."""
    logger.info(f"🏁 Completed task {task.name} (ID: {task_id}) - State: {state}")
    
    # Log memory usage after task
    try:
        import psutil
        process = psutil.Process()
        memory_mb = process.memory_info().rss / 1024 / 1024
        logger.info(f"📊 Memory usage after task: {memory_mb:.1f}MB")
    except ImportError:
        pass
    except Exception as e:
        logger.warning(f"⚠️ Memory check failed: {e}")
    
    # Force garbage collection after each task
    try:
        import gc
        collected = gc.collect()
        if collected > 0:
            logger.info(f"🗑️ Garbage collected {collected} objects")
    except Exception as e:
        logger.warning(f"⚠️ Garbage collection failed: {e}")


if __name__ == '__main__':
    # Start the optimized worker
    logger.info("🚀 Starting refactored Celery worker...")
    celery.start()