"""
Redis client configuration and utilities
"""

import redis
import json
import logging
import os
from typing import Any, Optional, Dict, Union
from datetime import timedelta

logger = logging.getLogger(__name__)


class RedisClient:
    """Redis client wrapper with connection pooling and error handling"""
    
    def __init__(self, 
                 host: str = None,
                 port: int = None,
                 db: int = None,
                 password: str = None,
                 decode_responses: bool = True,
                 socket_timeout: int = 5,
                 socket_connect_timeout: int = 5,
                 retry_on_timeout: bool = True,
                 health_check_interval: int = 30):
        """
        Initialize Redis client
        
        Args:
            host: Redis host
            port: Redis port
            db: Redis database number
            password: Redis password
            decode_responses: Whether to decode responses
            socket_timeout: Socket timeout in seconds
            socket_connect_timeout: Socket connect timeout in seconds
            retry_on_timeout: Whether to retry on timeout
            health_check_interval: Health check interval in seconds
        """
        self.host = host or os.getenv('REDIS_HOST', 'localhost')
        self.port = port or int(os.getenv('REDIS_PORT', '6379'))
        self.db = db or int(os.getenv('REDIS_DB', '0'))
        self.password = password or os.getenv('REDIS_PASSWORD', '')
        
        # Connection pool configuration
        self.pool = redis.ConnectionPool(
            host=self.host,
            port=self.port,
            db=self.db,
            password=self.password,
            decode_responses=decode_responses,
            socket_timeout=socket_timeout,
            socket_connect_timeout=socket_connect_timeout,
            retry_on_timeout=retry_on_timeout,
            health_check_interval=health_check_interval,
            max_connections=20
        )
        
        self.client = redis.Redis(connection_pool=self.pool)
        self.is_connected = False
        
        # Test connection
        self._test_connection()
    
    def _test_connection(self) -> bool:
        """Test Redis connection"""
        try:
            self.client.ping()
            self.is_connected = True
            logger.info(f"Connected to Redis at {self.host}:{self.port}/{self.db}")
            return True
        except Exception as e:
            logger.error(f"Failed to connect to Redis: {e}")
            self.is_connected = False
            return False
    
    def is_healthy(self) -> bool:
        """Check if Redis is healthy"""
        try:
            self.client.ping()
            return True
        except Exception:
            return False
    
    def get(self, key: str) -> Optional[Any]:
        """Get value from Redis"""
        try:
            value = self.client.get(key)
            if value is None:
                return None
            
            # Try to deserialize JSON
            try:
                return json.loads(value)
            except (json.JSONDecodeError, TypeError):
                return value
                
        except Exception as e:
            logger.error(f"Failed to get key {key}: {e}")
            return None
    
    def set(self, key: str, value: Any, ttl: Optional[int] = None) -> bool:
        """Set value in Redis"""
        try:
            # Serialize value if it's not a string
            if not isinstance(value, (str, bytes)):
                value = json.dumps(value, default=str)
            
            if ttl:
                return self.client.setex(key, ttl, value)
            else:
                return self.client.set(key, value)
                
        except Exception as e:
            logger.error(f"Failed to set key {key}: {e}")
            return False
    
    def delete(self, key: str) -> bool:
        """Delete key from Redis"""
        try:
            return bool(self.client.delete(key))
        except Exception as e:
            logger.error(f"Failed to delete key {key}: {e}")
            return False
    
    def exists(self, key: str) -> bool:
        """Check if key exists"""
        try:
            return bool(self.client.exists(key))
        except Exception as e:
            logger.error(f"Failed to check existence of key {key}: {e}")
            return False
    
    def expire(self, key: str, ttl: int) -> bool:
        """Set expiration for key"""
        try:
            return bool(self.client.expire(key, ttl))
        except Exception as e:
            logger.error(f"Failed to set expiration for key {key}: {e}")
            return False
    
    def ttl(self, key: str) -> int:
        """Get TTL for key"""
        try:
            return self.client.ttl(key)
        except Exception as e:
            logger.error(f"Failed to get TTL for key {key}: {e}")
            return -1
    
    def keys(self, pattern: str = "*") -> list:
        """Get keys matching pattern"""
        try:
            return self.client.keys(pattern)
        except Exception as e:
            logger.error(f"Failed to get keys with pattern {pattern}: {e}")
            return []
    
    def flushdb(self) -> bool:
        """Flush current database"""
        try:
            self.client.flushdb()
            return True
        except Exception as e:
            logger.error(f"Failed to flush database: {e}")
            return False
    
    def info(self) -> Dict[str, Any]:
        """Get Redis info"""
        try:
            return self.client.info()
        except Exception as e:
            logger.error(f"Failed to get Redis info: {e}")
            return {}
    
    def publish(self, channel: str, message: str) -> int:
        """Pub/sub publish (used by Celery PDF progress)."""
        try:
            return int(self.client.publish(channel, message))
        except Exception as e:
            logger.error("Redis publish failed: %s", e)
            return 0

    def close(self):
        """Close Redis connection"""
        try:
            self.client.close()
            logger.info("Redis connection closed")
        except Exception as e:
            logger.error(f"Failed to close Redis connection: {e}")


class RedisCache:
    """High-level Redis cache with TTL and serialization"""
    
    def __init__(self, redis_client: RedisClient, default_ttl: int = 3600):
        """
        Initialize Redis cache
        
        Args:
            redis_client: Redis client instance
            default_ttl: Default TTL in seconds
        """
        self.redis = redis_client
        self.default_ttl = default_ttl
    
    def get(self, key: str) -> Optional[Any]:
        """Get value from cache"""
        return self.redis.get(key)
    
    def set(self, key: str, value: Any, ttl: Optional[int] = None) -> bool:
        """Set value in cache"""
        ttl = ttl or self.default_ttl
        return self.redis.set(key, value, ttl)
    
    def delete(self, key: str) -> bool:
        """Delete value from cache"""
        return self.redis.delete(key)
    
    def get_or_set(self, key: str, factory_func, ttl: Optional[int] = None) -> Any:
        """
        Get value from cache or set it using factory function
        
        Args:
            key: Cache key
            factory_func: Function to generate value if not in cache
            ttl: TTL for the cached value
            
        Returns:
            Cached or generated value
        """
        value = self.get(key)
        if value is not None:
            return value
        
        # Generate value using factory function
        try:
            value = factory_func()
            self.set(key, value, ttl)
            return value
        except Exception as e:
            logger.error(f"Failed to generate value for key {key}: {e}")
            raise
    
    def invalidate_pattern(self, pattern: str) -> int:
        """
        Invalidate all keys matching pattern
        
        Args:
            pattern: Pattern to match keys
            
        Returns:
            Number of keys deleted
        """
        keys = self.redis.keys(pattern)
        if not keys:
            return 0
        
        deleted = 0
        for key in keys:
            if self.redis.delete(key):
                deleted += 1
        
        logger.info(f"Invalidated {deleted} keys matching pattern {pattern}")
        return deleted


# Global Redis client instance
_redis_client = None
_redis_cache = None


def get_redis_client() -> RedisClient:
    """Get global Redis client instance"""
    global _redis_client
    if _redis_client is None:
        _redis_client = RedisClient()
    return _redis_client


def get_redis_cache() -> RedisCache:
    """Get global Redis cache instance"""
    global _redis_cache
    if _redis_cache is None:
        _redis_cache = RedisCache(get_redis_client())
    return _redis_cache


def cache_key(*args, **kwargs) -> str:
    """
    Generate cache key from arguments
    
    Args:
        *args: Positional arguments
        **kwargs: Keyword arguments
        
    Returns:
        Cache key string
    """
    key_parts = []
    
    # Add positional arguments
    for arg in args:
        if isinstance(arg, (str, int, float)):
            key_parts.append(str(arg))
        else:
            key_parts.append(str(hash(str(arg))))
    
    # Add keyword arguments
    for key, value in sorted(kwargs.items()):
        if isinstance(value, (str, int, float)):
            key_parts.append(f"{key}:{value}")
        else:
            key_parts.append(f"{key}:{hash(str(value))}")
    
    return ":".join(key_parts)


# Cache decorators
def cached(ttl: int = 3600, key_prefix: str = ""):
    """
    Decorator for caching function results
    
    Args:
        ttl: Time to live in seconds
        key_prefix: Prefix for cache key
    """
    def decorator(func):
        def wrapper(*args, **kwargs):
            # Generate cache key
            cache_key_str = key_prefix + cache_key(*args, **kwargs)
            
            # Try to get from cache
            cache = get_redis_cache()
            result = cache.get(cache_key_str)
            if result is not None:
                return result
            
            # Execute function and cache result
            result = func(*args, **kwargs)
            cache.set(cache_key_str, result, ttl)
            return result
        
        return wrapper
    return decorator


def cache_invalidate(pattern: str):
    """
    Decorator for invalidating cache on function call
    
    Args:
        pattern: Pattern to match cache keys for invalidation
    """
    def decorator(func):
        def wrapper(*args, **kwargs):
            result = func(*args, **kwargs)
            
            # Invalidate cache after function execution
            cache = get_redis_cache()
            cache.invalidate_pattern(pattern)
            
            return result
        
        return wrapper
    return decorator
