#!/usr/bin/env python3
"""
Rate Limiting Implementation for TutorGPT

Provides various rate limiting strategies including token bucket,
sliding window, and fixed window algorithms.
"""

import time
import logging
from typing import Dict, Any, Optional, Union
from threading import Lock
from dataclasses import dataclass
from enum import Enum
from collections import defaultdict, deque

from interfaces import IRateLimiter

logger = logging.getLogger(__name__)

class RateLimitStrategy(Enum):
    """Rate limiting strategies"""
    TOKEN_BUCKET = "token_bucket"
    SLIDING_WINDOW = "sliding_window"
    FIXED_WINDOW = "fixed_window"

@dataclass
class RateLimitConfig:
    """Rate limit configuration"""
    strategy: RateLimitStrategy = RateLimitStrategy.TOKEN_BUCKET
    requests_per_window: int = 100
    window_size_seconds: int = 60
    burst_capacity: Optional[int] = None  # For token bucket
    
    def __post_init__(self):
        if self.burst_capacity is None:
            self.burst_capacity = self.requests_per_window * 2

class RateLimitExceeded(Exception):
    """Exception raised when rate limit is exceeded"""
    
    def __init__(self, message: str, retry_after: Optional[float] = None):
        self.retry_after = retry_after
        super().__init__(message)

class TokenBucket:
    """Token bucket rate limiter implementation"""
    
    def __init__(self, capacity: int, refill_rate: float):
        self.capacity = capacity
        self.tokens = capacity
        self.refill_rate = refill_rate  # tokens per second
        self.last_refill = time.time()
        self.lock = Lock()
    
    def acquire(self, tokens: int = 1) -> bool:
        """Try to acquire tokens"""
        with self.lock:
            self._refill()
            
            if self.tokens >= tokens:
                self.tokens -= tokens
                return True
            return False
    
    def _refill(self):
        """Refill tokens based on elapsed time"""
        now = time.time()
        elapsed = now - self.last_refill
        tokens_to_add = elapsed * self.refill_rate
        
        self.tokens = min(self.capacity, self.tokens + tokens_to_add)
        self.last_refill = now
    
    def get_remaining(self) -> int:
        """Get remaining tokens"""
        with self.lock:
            self._refill()
            return int(self.tokens)
    
    def time_until_available(self, tokens: int = 1) -> float:
        """Get time until tokens are available"""
        with self.lock:
            self._refill()
            
            if self.tokens >= tokens:
                return 0.0
            
            needed_tokens = tokens - self.tokens
            return needed_tokens / self.refill_rate

class SlidingWindowCounter:
    """Sliding window rate limiter implementation"""
    
    def __init__(self, limit: int, window_size: int):
        self.limit = limit
        self.window_size = window_size
        self.requests = deque()
        self.lock = Lock()
    
    def acquire(self, tokens: int = 1) -> bool:
        """Try to acquire tokens"""
        with self.lock:
            now = time.time()
            self._cleanup_old_requests(now)
            
            if len(self.requests) + tokens <= self.limit:
                for _ in range(tokens):
                    self.requests.append(now)
                return True
            return False
    
    def _cleanup_old_requests(self, now: float):
        """Remove requests outside the window"""
        cutoff = now - self.window_size
        while self.requests and self.requests[0] < cutoff:
            self.requests.popleft()
    
    def get_remaining(self) -> int:
        """Get remaining requests in window"""
        with self.lock:
            self._cleanup_old_requests(time.time())
            return max(0, self.limit - len(self.requests))
    
    def time_until_available(self, tokens: int = 1) -> float:
        """Get time until tokens are available"""
        with self.lock:
            now = time.time()
            self._cleanup_old_requests(now)
            
            if len(self.requests) + tokens <= self.limit:
                return 0.0
            
            # Find when enough requests will expire
            needed_slots = len(self.requests) + tokens - self.limit
            if needed_slots <= len(self.requests):
                oldest_request = self.requests[needed_slots - 1]
                return max(0, oldest_request + self.window_size - now)
            
            return self.window_size

class FixedWindowCounter:
    """Fixed window rate limiter implementation"""
    
    def __init__(self, limit: int, window_size: int):
        self.limit = limit
        self.window_size = window_size
        self.current_window = 0
        self.request_count = 0
        self.lock = Lock()
    
    def acquire(self, tokens: int = 1) -> bool:
        """Try to acquire tokens"""
        with self.lock:
            now = time.time()
            current_window = int(now // self.window_size)
            
            if current_window != self.current_window:
                self.current_window = current_window
                self.request_count = 0
            
            if self.request_count + tokens <= self.limit:
                self.request_count += tokens
                return True
            return False
    
    def get_remaining(self) -> int:
        """Get remaining requests in window"""
        with self.lock:
            now = time.time()
            current_window = int(now // self.window_size)
            
            if current_window != self.current_window:
                return self.limit
            
            return max(0, self.limit - self.request_count)
    
    def time_until_available(self, tokens: int = 1) -> float:
        """Get time until tokens are available"""
        with self.lock:
            now = time.time()
            current_window = int(now // self.window_size)
            
            if current_window != self.current_window or self.request_count + tokens <= self.limit:
                return 0.0
            
            # Time until next window
            next_window_start = (current_window + 1) * self.window_size
            return next_window_start - now

class RateLimiter(IRateLimiter):
    """Main rate limiter class"""
    
    def __init__(self, config: RateLimitConfig):
        self.config = config
        self.limiters: Dict[str, Union[TokenBucket, SlidingWindowCounter, FixedWindowCounter]] = {}
        self.lock = Lock()
        
        logger.info(f"Rate limiter initialized with strategy: {config.strategy.value}")
    
    def acquire(self, key: str, limit: Optional[int] = None, window: Optional[int] = None) -> bool:
        """Acquire rate limit token"""
        limit = limit or self.config.requests_per_window
        window = window or self.config.window_size_seconds
        
        limiter = self._get_limiter(key, limit, window)
        return limiter.acquire()
    
    def get_remaining(self, key: str, limit: Optional[int] = None, window: Optional[int] = None) -> int:
        """Get remaining tokens"""
        limit = limit or self.config.requests_per_window
        window = window or self.config.window_size_seconds
        
        limiter = self._get_limiter(key, limit, window)
        return limiter.get_remaining()
    
    def time_until_available(self, key: str, limit: Optional[int] = None, window: Optional[int] = None) -> float:
        """Get time until tokens are available"""
        limit = limit or self.config.requests_per_window
        window = window or self.config.window_size_seconds
        
        limiter = self._get_limiter(key, limit, window)
        return limiter.time_until_available()
    
    def _get_limiter(self, key: str, limit: int, window: int) -> Union[TokenBucket, SlidingWindowCounter, FixedWindowCounter]:
        """Get or create limiter for key"""
        limiter_key = f"{key}:{limit}:{window}"
        
        if limiter_key not in self.limiters:
            with self.lock:
                if limiter_key not in self.limiters:
                    self.limiters[limiter_key] = self._create_limiter(limit, window)
        
        return self.limiters[limiter_key]
    
    def _create_limiter(self, limit: int, window: int) -> Union[TokenBucket, SlidingWindowCounter, FixedWindowCounter]:
        """Create appropriate limiter based on strategy"""
        if self.config.strategy == RateLimitStrategy.TOKEN_BUCKET:
            refill_rate = limit / window
            return TokenBucket(self.config.burst_capacity, refill_rate)
        
        elif self.config.strategy == RateLimitStrategy.SLIDING_WINDOW:
            return SlidingWindowCounter(limit, window)
        
        elif self.config.strategy == RateLimitStrategy.FIXED_WINDOW:
            return FixedWindowCounter(limit, window)
        
        else:
            raise ValueError(f"Unknown rate limit strategy: {self.config.strategy}")
    
    def get_stats(self) -> Dict[str, Any]:
        """Get rate limiter statistics"""
        return {
            "strategy": self.config.strategy.value,
            "active_limiters": len(self.limiters),
            "config": {
                "requests_per_window": self.config.requests_per_window,
                "window_size_seconds": self.config.window_size_seconds,
                "burst_capacity": self.config.burst_capacity
            }
        }
    
    def cleanup_expired(self) -> int:
        """Clean up expired limiters"""
        # This is a simple implementation - in production, you might want
        # more sophisticated cleanup based on last access time
        return 0

class MultiTierRateLimiter:
    """Multi-tier rate limiter with different limits for different user types"""
    
    def __init__(self):
        self.limiters: Dict[str, RateLimiter] = {}
        self.user_tiers: Dict[str, str] = defaultdict(lambda: "free")
        self.lock = Lock()
        
        # Default tier configurations
        self.tier_configs = {
            "free": RateLimitConfig(
                strategy=RateLimitStrategy.TOKEN_BUCKET,
                requests_per_window=10,
                window_size_seconds=60,
                burst_capacity=20
            ),
            "premium": RateLimitConfig(
                strategy=RateLimitStrategy.TOKEN_BUCKET,
                requests_per_window=100,
                window_size_seconds=60,
                burst_capacity=200
            ),
            "enterprise": RateLimitConfig(
                strategy=RateLimitStrategy.TOKEN_BUCKET,
                requests_per_window=1000,
                window_size_seconds=60,
                burst_capacity=2000
            )
        }
        
        # Initialize limiters for each tier
        for tier, config in self.tier_configs.items():
            self.limiters[tier] = RateLimiter(config)
        
        logger.info("Multi-tier rate limiter initialized")
    
    def set_user_tier(self, user_id: str, tier: str) -> None:
        """Set user tier"""
        if tier not in self.tier_configs:
            raise ValueError(f"Unknown tier: {tier}")
        
        self.user_tiers[user_id] = tier
        logger.debug(f"Set user {user_id} to tier {tier}")
    
    def acquire(self, user_id: str, endpoint: str = "default") -> bool:
        """Acquire rate limit token for user"""
        tier = self.user_tiers[user_id]
        limiter = self.limiters[tier]
        key = f"{user_id}:{endpoint}"
        
        return limiter.acquire(key)
    
    def get_remaining(self, user_id: str, endpoint: str = "default") -> int:
        """Get remaining tokens for user"""
        tier = self.user_tiers[user_id]
        limiter = self.limiters[tier]
        key = f"{user_id}:{endpoint}"
        
        return limiter.get_remaining(key)
    
    def get_user_info(self, user_id: str) -> Dict[str, Any]:
        """Get user rate limit information"""
        tier = self.user_tiers[user_id]
        config = self.tier_configs[tier]
        
        return {
            "user_id": user_id,
            "tier": tier,
            "requests_per_window": config.requests_per_window,
            "window_size_seconds": config.window_size_seconds,
            "burst_capacity": config.burst_capacity,
            "remaining_tokens": self.get_remaining(user_id)
        }
    
    def get_all_stats(self) -> Dict[str, Any]:
        """Get statistics for all tiers"""
        return {
            "tiers": {
                tier: limiter.get_stats()
                for tier, limiter in self.limiters.items()
            },
            "total_users": len(self.user_tiers),
            "users_by_tier": {
                tier: sum(1 for t in self.user_tiers.values() if t == tier)
                for tier in self.tier_configs.keys()
            }
        }

# Global rate limiter instances
_rate_limiter: Optional[RateLimiter] = None
_multi_tier_limiter: Optional[MultiTierRateLimiter] = None
_limiter_lock = Lock()

def get_rate_limiter(config: Optional[RateLimitConfig] = None) -> RateLimiter:
    """Get the global rate limiter"""
    global _rate_limiter
    
    if _rate_limiter is None:
        with _limiter_lock:
            if _rate_limiter is None:
                _rate_limiter = RateLimiter(config or RateLimitConfig())
    
    return _rate_limiter

def get_multi_tier_limiter() -> MultiTierRateLimiter:
    """Get the global multi-tier rate limiter"""
    global _multi_tier_limiter
    
    if _multi_tier_limiter is None:
        with _limiter_lock:
            if _multi_tier_limiter is None:
                _multi_tier_limiter = MultiTierRateLimiter()
    
    return _multi_tier_limiter

# Decorator for rate limiting
def rate_limit(key_func: callable = None, limit: int = 100, window: int = 60):
    """Decorator for rate limiting endpoints"""
    def decorator(func):
        def wrapper(*args, **kwargs):
            # Extract key from request or use default
            if key_func:
                key = key_func(*args, **kwargs)
            else:
                key = "default"
            
            limiter = get_rate_limiter()
            
            if not limiter.acquire(key, limit, window):
                retry_after = limiter.time_until_available(key, limit, window)
                raise RateLimitExceeded(
                    f"Rate limit exceeded for {key}",
                    retry_after=retry_after
                )
            
            return func(*args, **kwargs)
        return wrapper
    return decorator