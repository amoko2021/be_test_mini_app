"""Database connection pool management with asyncpg."""

from typing import Optional

import asyncpg
from asyncpg import Connection, Pool

from src.core.config import settings
from src.core.logging import logger


class Database:
    """Database connection pool manager."""

    def __init__(self):
        """Initialize database manager."""
        self._pool: Optional[Pool] = None

    @property
    def pool(self) -> Pool:
        """Get the connection pool.

        Returns:
            Connection pool instance

        Raises:
            RuntimeError: If pool is not initialized
        """
        if self._pool is None:
            raise RuntimeError("Database pool not initialized. Call init() first.")
        return self._pool

    async def init(self) -> None:
        """Initialize the connection pool."""
        try:
            db_url = settings.get_database_url_for_railway()

            logger.info(f"Initializing database connection pool to {db_url.split('@')[1]}")

            self._pool = await asyncpg.create_pool(
                dsn=db_url,
                ssl="require" if settings.app_env == "production" else None,
                min_size=settings.db_min_size,
                max_size=settings.db_max_size,
                max_queries=settings.db_max_queries,
                max_inactive_connection_lifetime=settings.db_max_inactive_connection_lifetime,
                timeout=settings.db_timeout,
                command_timeout=settings.db_command_timeout,
            )

            logger.info(
                f"Database pool initialized: min={settings.db_min_size}, "
                f"max={settings.db_max_size}"
            )

            # Test connection
            async with self._pool.acquire() as conn:
                await conn.execute("SELECT 1")
            logger.info("Database connection test successful")

        except Exception as e:
            logger.error(f"Failed to initialize database pool: {e}")
            raise

    async def close(self) -> None:
        """Close the connection pool."""
        if self._pool:
            await self._pool.close()
            logger.info("Database pool closed")

    async def acquire(self) -> Connection:
        """Acquire a connection from the pool.

        Returns:
            Database connection

        Raises:
            RuntimeError: If pool is not initialized
        """
        return await self.pool.acquire()

    async def execute(self, query: str, *args, **kwargs) -> str:
        """Execute a query that returns a result string.

        Args:
            query: SQL query
            *args: Query parameters
            **kwargs: Additional arguments

        Returns:
            Query result
        """
        async with self.pool.acquire() as conn:
            return await conn.execute(query, *args, **kwargs)

    async def fetch(self, query: str, *args, **kwargs) -> list:
        """Fetch multiple rows.

        Args:
            query: SQL query
            *args: Query parameters
            **kwargs: Additional arguments

        Returns:
            List of rows as records
        """
        async with self.pool.acquire() as conn:
            return await conn.fetch(query, *args, **kwargs)

    async def fetchrow(self, query: str, *args, **kwargs) -> Optional[asyncpg.Record]:
        """Fetch a single row.

        Args:
            query: SQL query
            *args: Query parameters
            **kwargs: Additional arguments

        Returns:
            Single row as record or None
        """
        async with self.pool.acquire() as conn:
            return await conn.fetchrow(query, *args, **kwargs)

    async def fetchval(self, query: str, *args, **kwargs):
        """Fetch a single value.

        Args:
            query: SQL query
            *args: Query parameters
            **kwargs: Additional arguments

        Returns:
            Single value
        """
        async with self.pool.acquire() as conn:
            return await conn.fetchval(query, *args, **kwargs)


# Global database instance
db = Database()
