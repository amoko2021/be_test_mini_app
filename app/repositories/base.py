"""
Base repository with common database operations.
"""

from typing import Any, Optional
import asyncpg


class BaseRepository:
    """Base class for all repositories with connection pool injection."""

    def __init__(self, pool: asyncpg.Pool):
        self.pool = pool

    async def fetch_one(
        self, query: str, *args: Any
    ) -> Optional[asyncpg.Record]:
        """Execute query and return single row."""
        async with self.pool.acquire() as conn:
            return await conn.fetchrow(query, *args)

    async def fetch_all(
        self, query: str, *args: Any
    ) -> list[asyncpg.Record]:
        """Execute query and return all rows."""
        async with self.pool.acquire() as conn:
            return await conn.fetch(query, *args)

    async def fetch_value(
        self, query: str, *args: Any
    ) -> Any:
        """Execute query and return single value."""
        async with self.pool.acquire() as conn:
            return await conn.fetchval(query, *args)

    async def execute(
        self, query: str, *args: Any
    ) -> str:
        """Execute query and return status."""
        async with self.pool.acquire() as conn:
            return await conn.execute(query, *args)

    async def execute_many(
        self, query: str, args: list[tuple]
    ) -> None:
        """Execute query with multiple argument sets."""
        async with self.pool.acquire() as conn:
            await conn.executemany(query, args)
