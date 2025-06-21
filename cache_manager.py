#!/usr/bin/env python3
"""
Cache Manager for TutorGPT

Centralized caching system with multiple cache types, TTL support,
memory management, and performance monitoring.
"""

import time
import hashlib
import pickle
import threading
import gc
import logging
from typing import Dict, Any, Optional, List, Tuple, Union
from dataclasses import dataclass, field
from collections import OrderedDict
from enum import Enum
import psutil

from config import get_config

logger = logging.getLogger(__name__)

class CacheType(Enum):
    """Types of caches"""
    MAIN = "main"  # General purpose cache
    LLM_RESPONSE = "llm_response"  # LLM responses
    VIDEO = "video"  # Video generation cache
    AUDIO = "audio"  # Audio generation cache
    TEMPLATE = "template"  # Template cache
    DECODE = "decode"  # JSON decode cache
    MANIM_CODE = "manim_code"  # Manim code cache
    SYSTEM_PROMPT = "system_prompt"  # System prompts cache

@dataclass
class CacheEntry:
    """Cache entry with metadata"""
    value: Any
    created_at: float
    last_accessed: float
    access_count: int = 0
    ttl: Optional[float] = None
    size_bytes: int = 0
    
    def __post_init__(self):
        if self.size_bytes == 0:
            self.size_bytes = self._calculate_size()
    
    def _calculate_size(self) -> int:
        """Calculate approximate size of cached value"""
        try:
            return len(pickle.dumps(self.value))
        except Exception:
            # Fallback for non-picklable objects
            if isinstance(self.value, str):
                return len(self.value.encode('utf-8'))
            elif isinstance(self.value, (list, dict)):
                return len(str(self.value).encode('utf-8'))
            else:
                return 1024  # Default estimate
    
    def is_expired(self) -> bool:
        """Check if entry is expired"""
        if self.ttl is None:
            return False
        return time.time() - self.created_at > self.ttl
    
    def touch(self):
        """Update access time and count"""
        self.last_accessed = time.time()
        self.access_count += 1
    
    def age_seconds(self) -> float:
        """Get age in seconds"""
        return time.time() - self.created_at

@dataclass
class CacheStats:
    """Cache statistics"""
    hits: int = 0
    misses: int = 0
    evictions: int = 0
    size_bytes: int = 0
    entry_count: int = 0
    hit_rate: float = 0.0
    
    def update_hit_rate(self):
        """Update hit rate calculation"""
        total = self.hits + self.misses
        self.hit_rate = (self.hits / total * 100) if total > 0 else 0.0
    
    def to_dict(self) -> Dict[str, Any]:
        """Convert to dictionary"""
        return {
            'hits': self.hits,
            'misses': self.misses,
            'evictions': self.evictions,
            'size_bytes': self.size_bytes,
            'entry_count': self.entry_count,
            'hit_rate': round(self.hit_rate, 2)
        }

class LRUCache:
    """Thread-safe LRU cache with TTL support"""
    
    def __init__(self, max_size: int, default_ttl: Optional[float] = None):
        self.max_size = max_size
        self.default_ttl = default_ttl
        self._cache: OrderedDict[str, CacheEntry] = OrderedDict()
        self._lock = threading.RLock()
        self._stats = CacheStats()
    
    def get(self, key: str) -> Optional[Any]:
        """Get value from cache"""
        with self._lock:
            if key not in self._cache:
                self._stats.misses += 1
                self._stats.update_hit_rate()
                return None
            
            entry = self._cache[key]
            
            # Check if expired
            if entry.is_expired():
                del self._cache[key]
                self._stats.misses += 1
                self._stats.evictions += 1
                self._update_stats()
                return None
            
            # Move to end (most recently used)
            self._cache.move_to_end(key)
            entry.touch()
            
            self._stats.hits += 1
            self._stats.update_hit_rate()
            
            return entry.value
    
    def put(self, key: str, value: Any, ttl: Optional[float] = None) -> bool:
        """Put value in cache"""
        with self._lock:
            current_time = time.time()
            
            # Use default TTL if not specified
            if ttl is None:
                ttl = self.default_ttl
            
            # Create cache entry
            entry = CacheEntry(
                value=value,
                created_at=current_time,
                last_accessed=current_time,
                ttl=ttl
            )
            
            # Remove existing entry if present
            if key in self._cache:
                del self._cache[key]
            
            # Add new entry
            self._cache[key] = entry
            self._cache.move_to_end(key)
            
            # Evict if necessary
            while len(self._cache) > self.max_size:
                oldest_key = next(iter(self._cache))
                del self._cache[oldest_key]
                self._stats.evictions += 1
            
            self._update_stats()
            return True
    
    def delete(self, key: str) -> bool:
        """Delete entry from cache"""
        with self._lock:
            if key in self._cache:
                del self._cache[key]
                self._update_stats()
                return True
            return False
    
    def clear(self):
        """Clear all entries"""
        with self._lock:
            self._cache.clear()
            self._stats = CacheStats()
    
    def cleanup_expired(self) -> int:
        """Remove expired entries and return count removed"""
        with self._lock:
            expired_keys = []
            for key, entry in self._cache.items():
                if entry.is_expired():
                    expired_keys.append(key)
            
            for key in expired_keys:
                del self._cache[key]
                self._stats.evictions += 1
            
            if expired_keys:
                self._update_stats()
            
            return len(expired_keys)
    
    def _update_stats(self):
        """Update cache statistics"""
        self._stats.entry_count = len(self._cache)
        self._stats.size_bytes = sum(entry.size_bytes for entry in self._cache.values())
    
    def get_stats(self) -> CacheStats:
        """Get cache statistics"""
        with self._lock:
            self._update_stats()
            return self._stats
    
    def get_info(self) -> Dict[str, Any]:
        """Get detailed cache information"""
        with self._lock:
            stats = self.get_stats()
            
            # Calculate additional metrics
            entries = list(self._cache.values())
            avg_age = sum(entry.age_seconds() for entry in entries) / len(entries) if entries else 0
            avg_access_count = sum(entry.access_count for entry in entries) / len(entries) if entries else 0
            
            return {
                'max_size': self.max_size,
                'current_size': len(self._cache),
                'size_bytes': stats.size_bytes,
                'hits': stats.hits,
                'misses': stats.misses,
                'evictions': stats.evictions,
                'hit_rate': stats.hit_rate,
                'avg_age_seconds': round(avg_age, 2),
                'avg_access_count': round(avg_access_count, 2),
                'default_ttl': self.default_ttl
            }

class CacheManager:
    """Centralized cache management system"""
    
    def __init__(self):
        self.config = get_config()
        self._caches: Dict[CacheType, LRUCache] = {}
        self._lock = threading.RLock()
        self._last_cleanup = time.time()
        self._memory_monitor = MemoryMonitor()
        
        # Initialize caches
        self._initialize_caches()
        
        logger.info("Cache Manager initialized with {} cache types".format(len(self._caches)))
    
    def _initialize_caches(self):
        """Initialize all cache types"""
        cache_configs = {
            CacheType.MAIN: (self.config.cache.main_cache_limit, self.config.cache.ttl_seconds),
            CacheType.LLM_RESPONSE: (self.config.cache.main_cache_limit, self.config.cache.ttl_seconds),
            CacheType.VIDEO: (self.config.cache.video_cache_limit, self.config.cache.ttl_seconds * 2),
            CacheType.AUDIO: (self.config.cache.video_cache_limit, self.config.cache.ttl_seconds),
            CacheType.TEMPLATE: (self.config.cache.template_cache_limit, self.config.cache.ttl_seconds * 4),
            CacheType.DECODE: (self.config.cache.decode_cache_limit, self.config.cache.ttl_seconds),
            CacheType.MANIM_CODE: (self.config.cache.video_cache_limit, self.config.cache.ttl_seconds * 2),
            CacheType.SYSTEM_PROMPT: (50, None)  # System prompts don't expire
        }
        
        for cache_type, (max_size, ttl) in cache_configs.items():
            self._caches[cache_type] = LRUCache(max_size=max_size, default_ttl=ttl)
    
    def get(self, cache_type: CacheType, key: str) -> Optional[Any]:
        """Get value from specific cache"""
        cache = self._caches.get(cache_type)
        if cache is None:
            return None
        
        # Periodic cleanup check
        self._maybe_cleanup()
        
        return cache.get(key)
    
    def put(self, cache_type: CacheType, key: str, value: Any, ttl: Optional[float] = None) -> bool:
        """Put value in specific cache"""
        cache = self._caches.get(cache_type)
        if cache is None:
            return False
        
        # Check memory usage before adding
        if self._memory_monitor.should_limit_caching():
            logger.warning("Memory usage high, skipping cache put")
            return False
        
        return cache.put(key, value, ttl)
    
    def delete(self, cache_type: CacheType, key: str) -> bool:
        """Delete from specific cache"""
        cache = self._caches.get(cache_type)
        if cache is None:
            return False
        
        return cache.delete(key)
    
    def clear(self, cache_type: Optional[CacheType] = None):
        """Clear specific cache or all caches"""
        if cache_type is not None:
            cache = self._caches.get(cache_type)
            if cache:
                cache.clear()
                logger.info(f"Cleared {cache_type.value} cache")
        else:
            for cache in self._caches.values():
                cache.clear()
            logger.info("Cleared all caches")
            
            # Force garbage collection after clearing all caches
            gc.collect()
    
    def cleanup_expired(self) -> Dict[CacheType, int]:
        """Clean up expired entries from all caches"""
        results = {}
        total_removed = 0
        
        for cache_type, cache in self._caches.items():
            removed = cache.cleanup_expired()
            results[cache_type] = removed
            total_removed += removed
        
        if total_removed > 0:
            logger.info(f"Cleaned up {total_removed} expired cache entries")
            gc.collect()  # Force garbage collection after cleanup
        
        self._last_cleanup = time.time()
        return results
    
    def _maybe_cleanup(self):
        """Perform cleanup if enough time has passed"""
        if time.time() - self._last_cleanup > self.config.cache.cleanup_interval:
            self.cleanup_expired()
    
    def get_stats(self) -> Dict[CacheType, Dict[str, Any]]:
        """Get statistics for all caches"""
        stats = {}
        for cache_type, cache in self._caches.items():
            stats[cache_type] = cache.get_info()
        return stats
    
    def get_total_stats(self) -> Dict[str, Any]:
        """Get aggregated statistics across all caches"""
        total_hits = 0
        total_misses = 0
        total_evictions = 0
        total_size_bytes = 0
        total_entries = 0
        
        for cache in self._caches.values():
            stats = cache.get_stats()
            total_hits += stats.hits
            total_misses += stats.misses
            total_evictions += stats.evictions
            total_size_bytes += stats.size_bytes
            total_entries += stats.entry_count
        
        total_requests = total_hits + total_misses
        overall_hit_rate = (total_hits / total_requests * 100) if total_requests > 0 else 0.0
        
        return {
            'total_hits': total_hits,
            'total_misses': total_misses,
            'total_evictions': total_evictions,
            'total_size_bytes': total_size_bytes,
            'total_entries': total_entries,
            'overall_hit_rate': round(overall_hit_rate, 2),
            'memory_usage': self._memory_monitor.get_memory_info()
        }
    
    def optimize_memory(self) -> Dict[str, Any]:
        """Optimize memory usage by cleaning caches"""
        logger.info("Starting cache memory optimization")
        
        # Get initial memory usage
        initial_memory = self._memory_monitor.get_memory_usage_mb()
        
        # Clean up expired entries
        expired_results = self.cleanup_expired()
        
        # If memory is still high, clear some caches
        if self._memory_monitor.should_limit_caching():
            # Clear least important caches first
            cache_priority = [
                CacheType.DECODE,
                CacheType.AUDIO,
                CacheType.LLM_RESPONSE,
                CacheType.MANIM_CODE,
                CacheType.VIDEO
            ]
            
            for cache_type in cache_priority:
                if not self._memory_monitor.should_limit_caching():
                    break
                self.clear(cache_type)
                logger.info(f"Cleared {cache_type.value} cache for memory optimization")
        
        # Force garbage collection
        gc.collect()
        
        # Get final memory usage
        final_memory = self._memory_monitor.get_memory_usage_mb()
        memory_saved = initial_memory - final_memory
        
        result = {
            'initial_memory_mb': initial_memory,
            'final_memory_mb': final_memory,
            'memory_saved_mb': memory_saved,
            'expired_entries_removed': sum(expired_results.values()),
            'caches_cleared': [ct.value for ct in cache_priority if ct in expired_results]
        }
        
        logger.info(f"Memory optimization complete: saved {memory_saved:.1f}MB")
        return result
    
    # Convenience methods for common cache operations
    def cache_llm_response(self, prompt_hash: str, response: Any, ttl: Optional[float] = None) -> bool:
        """Cache LLM response"""
        return self.put(CacheType.LLM_RESPONSE, prompt_hash, response, ttl)
    
    def get_llm_response(self, prompt_hash: str) -> Optional[Any]:
        """Get cached LLM response"""
        return self.get(CacheType.LLM_RESPONSE, prompt_hash)
    
    def cache_video(self, video_hash: str, video_path: str, ttl: Optional[float] = None) -> bool:
        """Cache video file path"""
        return self.put(CacheType.VIDEO, video_hash, video_path, ttl)
    
    def get_video(self, video_hash: str) -> Optional[str]:
        """Get cached video path"""
        return self.get(CacheType.VIDEO, video_hash)
    
    def cache_audio(self, audio_hash: str, audio_path: str, ttl: Optional[float] = None) -> bool:
        """Cache audio file path"""
        return self.put(CacheType.AUDIO, audio_hash, audio_path, ttl)
    
    def get_audio(self, audio_hash: str) -> Optional[str]:
        """Get cached audio path"""
        return self.get(CacheType.AUDIO, audio_hash)
    
    def cache_manim_code(self, code_hash: str, code: str, ttl: Optional[float] = None) -> bool:
        """Cache Manim code"""
        return self.put(CacheType.MANIM_CODE, code_hash, code, ttl)
    
    def get_manim_code(self, code_hash: str) -> Optional[str]:
        """Get cached Manim code"""
        return self.get(CacheType.MANIM_CODE, code_hash)

class MemoryMonitor:
    """Monitor system memory usage"""
    
    def __init__(self):
        self.config = get_config()
    
    def get_memory_usage_mb(self) -> float:
        """Get current memory usage in MB"""
        try:
            process = psutil.Process()
            return process.memory_info().rss / 1024 / 1024
        except Exception:
            return 0.0
    
    def get_memory_percent(self) -> float:
        """Get memory usage percentage"""
        try:
            return psutil.virtual_memory().percent
        except Exception:
            return 0.0
    
    def should_limit_caching(self) -> bool:
        """Check if caching should be limited due to memory usage"""
        memory_percent = self.get_memory_percent()
        return memory_percent > self.config.performance.max_memory_usage_percent
    
    def get_memory_info(self) -> Dict[str, Any]:
        """Get detailed memory information"""
        try:
            vm = psutil.virtual_memory()
            process = psutil.Process()
            process_memory = process.memory_info()
            
            return {
                'system_total_mb': vm.total / 1024 / 1024,
                'system_available_mb': vm.available / 1024 / 1024,
                'system_used_percent': vm.percent,
                'process_rss_mb': process_memory.rss / 1024 / 1024,
                'process_vms_mb': process_memory.vms / 1024 / 1024,
                'should_limit_caching': self.should_limit_caching()
            }
        except Exception as e:
            return {'error': str(e)}

# Utility functions for generating cache keys
def generate_cache_key(*args, **kwargs) -> str:
    """Generate a cache key from arguments"""
    # Combine all arguments into a string
    key_parts = [str(arg) for arg in args]
    key_parts.extend([f"{k}={v}" for k, v in sorted(kwargs.items())])
    key_string = "|".join(key_parts)
    
    # Generate hash
    return hashlib.md5(key_string.encode('utf-8')).hexdigest()

def generate_prompt_hash(prompt: str, mode: str = "", language: str = "", **kwargs) -> str:
    """Generate hash for prompt-based caching"""
    return generate_cache_key(prompt, mode, language, **kwargs)

def generate_content_hash(content: str) -> str:
    """Generate hash for content"""
    return hashlib.md5(content.encode('utf-8')).hexdigest()

# Global cache manager instance
_cache_manager_instance = None

def get_cache_manager() -> CacheManager:
    """Get global cache manager instance (singleton pattern)"""
    global _cache_manager_instance
    if _cache_manager_instance is None:
        _cache_manager_instance = CacheManager()
    return _cache_manager_instance

def reload_cache_manager() -> CacheManager:
    """Reload cache manager (useful for testing)"""
    global _cache_manager_instance
    _cache_manager_instance = None
    return get_cache_manager()

if __name__ == '__main__':
    # Example usage and testing
    import logging
    logging.basicConfig(level=logging.INFO)
    
    cache_manager = get_cache_manager()
    
    # Test basic caching
    cache_manager.put(CacheType.MAIN, "test_key", "test_value")
    value = cache_manager.get(CacheType.MAIN, "test_key")
    print(f"Cache test: {'✓' if value == 'test_value' else '✗'}")
    
    # Test LLM response caching
    prompt_hash = generate_prompt_hash("What is Python?", "text", "en")
    cache_manager.cache_llm_response(prompt_hash, {"response": "Python is a programming language"})
    cached_response = cache_manager.get_llm_response(prompt_hash)
    print(f"LLM cache test: {'✓' if cached_response else '✗'}")
    
    # Test statistics
    stats = cache_manager.get_total_stats()
    print(f"\nTotal cache stats:")
    print(f"  Entries: {stats['total_entries']}")
    print(f"  Hit rate: {stats['overall_hit_rate']}%")
    print(f"  Memory usage: {stats['memory_usage'].get('process_rss_mb', 0):.1f}MB")
    
    # Test memory optimization
    optimization_result = cache_manager.optimize_memory()
    print(f"\nMemory optimization: {optimization_result['memory_saved_mb']:.1f}MB saved")