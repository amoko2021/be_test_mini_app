"""
Redis connection management.
"""

from typing import Optional
import redis.asyncio as redis
from app.config import Settings


class RedisManager:
    """Redis client manager."""

    def __init__(self, settings: Settings):
        self.settings = settings
        self.client: Optional[redis.Redis] = None

    async def connect(self) -> None:
        """Create the Redis client."""
        print(f"Connecting to Redis at {self.settings.redis_url}...")
        self.client = redis.from_url(
            self.settings.redis_url,
            decode_responses=True,
        )
        await self.client.ping()
        print("Connected to Redis!")

    async def disconnect(self) -> None:
        """Close the Redis connection."""
        if self.client:
            await self.client.close()
            print("Redis connection closed.")


# Global redis instance
redis_manager: Optional[RedisManager] = None


async def get_redis() -> redis.Redis:
    """Get the Redis client instance."""
    if redis_manager is None or redis_manager.client is None:
        raise RuntimeError("Redis not initialized")
    return redis_manager.client
