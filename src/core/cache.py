"""Redis cache management."""

from typing import Any, Optional

import aioredis
from aioredis import Redis

from src.core.config import settings
from src.core.logging import logger


class Cache:
    """Redis cache manager."""

    def __init__(self):
        """Initialize cache manager."""
        self._redis: Optional[Redis] = None

    @property
    def redis(self) -> Redis:
        """Get the Redis connection.

        Returns:
            Redis connection instance

        Raises:
            RuntimeError: If Redis is not initialized
        """
        if self._redis is None:
            raise RuntimeError("Redis not initialized. Call init() first.")
        return self._redis

    async def init(self) -> None:
        """Initialize Redis connection."""
        try:
            logger.info(f"Initializing Redis connection to {settings.redis_url}")

            self._redis = await aioredis.from_url(
                settings.redis_url,
                db=settings.redis_db,
                encoding="utf-8",
                decode_responses=True,
                socket_connect_timeout=settings.redis_timeout,
            )

            # Test connection
            await self._redis.ping()
            logger.info("Redis connection test successful")

        except Exception as e:
            logger.error(f"Failed to initialize Redis: {e}")
            raise

    async def close(self) -> None:
        """Close Redis connection."""
        if self._redis:
            await self._redis.close()
            logger.info("Redis connection closed")

    async def get(self, key: str) -> Optional[Any]:
        """Get value from cache.

        Args:
            key: Cache key

        Returns:
            Cached value or None if not found or expired
        """
        try:
            return await self.redis.get(key)
        except Exception as e:
            logger.warning(f"Cache get error for key '{key}': {e}")
            return None

    async def set(self, key: str, value: Any, ttl: int = None) -> bool:
        """Set value in cache.

        Args:
            key: Cache key
            value: Value to cache
            ttl: Time to live in seconds (None = no expiration)

        Returns:
            Success status
        """
        try:
            if ttl:
                await self.redis.setex(key, ttl, value)
            else:
                await self.redis.set(key, value)
            return True
        except Exception as e:
            logger.warning(f"Cache set error for key '{key}': {e}")
            return False

    async def delete(self, key: str) -> bool:
        """Delete value from cache.

        Args:
            key: Cache key

        Returns:
            Number of keys deleted
        """
        try:
            return await self.redis.delete(key) > 0
        except Exception as e:
            logger.warning(f"Cache delete error for key '{key}': {e}")
            return False

    async def invalidate_pattern(self, pattern: str) -> int:
        """Delete all keys matching a pattern.

        Args:
            pattern: Key pattern (e.g., 'user:*')

        Returns:
            Number of keys deleted
        """
        try:
            cursor = 0
            count = 0
            while True:
                cursor, keys = await self.redis.scan(cursor, match=pattern)
                if keys:
                    count += await self.redis.delete(*keys)
                if cursor == 0:
                    break
            return count
        except Exception as e:
            logger.warning(f"Cache invalidate pattern error for '{pattern}': {e}")
            return 0

    async def incr(self, key: str, amount: int = 1) -> int:
        """Increment a counter.

        Args:
            key: Cache key
            amount: Amount to increment by

        Returns:
            New value
        """
        try:
            return await self.redis.incrby(key, amount)
        except Exception as e:
            logger.warning(f"Cache incr error for key '{key}': {e}")
            return 0

    async def expire(self, key: str, ttl: int) -> bool:
        """Set expiration for a key.

        Args:
            key: Cache key
            ttl: Time to live in seconds

        Returns:
            Success status
        """
        try:
            return await self.redis.expire(key, ttl)
        except Exception as e:
            logger.warning(f"Cache expire error for key '{key}': {e}")
            return False

    async def exists(self, key: str) -> bool:
        """Check if key exists.

        Args:
            key: Cache key

        Returns:
            True if key exists, False otherwise
        """
        try:
            return await self.redis.exists(key) > 0
        except Exception as e:
            logger.warning(f"Cache exists error for key '{key}': {e}")
            return False

    async def flush_all(self) -> bool:
        """Flush all cache data. Use with caution!

        Returns:
            Success status
        """
        try:
            await self.redis.flushall()
            logger.warning("Cache flushed completely")
            return True
        except Exception as e:
            logger.error(f"Cache flush error: {e}")
            return False


# Global cache instance
cache = Cache()
