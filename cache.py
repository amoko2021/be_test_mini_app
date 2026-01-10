import redis.asyncio as redis
import json
import os
from typing import Optional, Any


class Cache:
    def __init__(self):
        redis_url = os.getenv("REDIS_URL", "redis://localhost:6379")
        self.redis = None
        self.enabled = True
        self.redis_url = redis_url

    async def init(self):
        """Initialize Redis connection"""
        try:
            self.redis = await redis.from_url(
                self.redis_url,
                encoding="utf-8",
                decode_responses=True,
                max_connections=50,
            )
            # Test connection
            await self.redis.ping()
            print("✅ Connected to Redis cache")
        except Exception as e:
            print(f"⚠️  Redis connection failed: {e}. Caching disabled.")
            self.enabled = False

    async def get(self, key: str) -> Optional[Any]:
        """Get value from cache"""
        if not self.enabled or not self.redis:
            return None
        try:
            value = await self.redis.get(key)
            if value:
                return json.loads(value)
            return None
        except Exception as e:
            print(f"Cache get error: {e}")
            return None

    async def set(self, key: str, value: Any, ttl: int = 300):
        """
        Set value in cache with TTL (time to live in seconds)
        Default TTL: 5 minutes
        """
        if not self.enabled or not self.redis:
            return
        try:
            await self.redis.setex(key, ttl, json.dumps(value))
        except Exception as e:
            print(f"Cache set error: {e}")

    async def delete(self, key: str):
        """Delete value from cache"""
        if not self.enabled or not self.redis:
            return
        try:
            await self.redis.delete(key)
        except Exception as e:
            print(f"Cache delete error: {e}")

    async def delete_pattern(self, pattern: str):
        """Delete all keys matching pattern (e.g., 'user:*')"""
        if not self.enabled or not self.redis:
            return
        try:
            keys = []
            async for key in self.redis.scan_iter(match=pattern):
                keys.append(key)
            if keys:
                await self.redis.delete(*keys)
        except Exception as e:
            print(f"Cache delete pattern error: {e}")

    async def close(self):
        """Close Redis connection"""
        if self.redis:
            await self.redis.close()


cache = Cache()
