"""Base repository with common database operations."""

from typing import Any, List, Optional

from asyncpg import Record

from src.core.database import db
from src.core.logging import logger


class BaseRepository:
    """Base repository class with common database operations."""

    def __init__(self, table_name: str):
        """Initialize repository.

        Args:
            table_name: Name of the database table
        """
        self.table_name = table_name

    async def get_by_id(self, id_column: str, id_value: Any) -> Optional[Record]:
        """Get a single row by ID.

        Args:
            id_column: Name of the ID column
            id_value: Value of the ID

        Returns:
            Single row or None
        """
        query = f"SELECT * FROM {self.table_name} WHERE {id_column} = $1"
        return await db.fetchrow(query, id_value)

    async def get_all(self, limit: int = 100, offset: int = 0) -> List[Record]:
        """Get all rows with pagination.

        Args:
            limit: Maximum number of rows
            offset: Number of rows to skip

        Returns:
            List of rows
        """
        query = f"SELECT * FROM {self.table_name} LIMIT $1 OFFSET $2"
        return await db.fetch(query, limit, offset)

    async def get_by_filter(
        self,
        where_clause: str,
        params: List[Any] = None,
        limit: int = 100,
    ) -> List[Record]:
        """Get rows matching a filter.

        Args:
            where_clause: WHERE clause SQL
            params: Query parameters
            limit: Maximum number of rows

        Returns:
            List of matching rows
        """
        params = params or []
        query = f"SELECT * FROM {self.table_name} WHERE {where_clause} LIMIT {limit}"
        return await db.fetch(query, *params)

    async def create(self, data: dict) -> Record:
        """Insert a new row.

        Args:
            data: Dictionary of column names to values

        Returns:
            The created row
        """
        columns = ", ".join(data.keys())
        placeholders = ", ".join(f"${i+1}" for i in range(len(data)))
        query = (
            f"INSERT INTO {self.table_name} ({columns}) "
            f"VALUES ({placeholders}) RETURNING *"
        )

        result = await db.fetchrow(query, *data.values())
        logger.debug(f"Created row in {self.table_name}: {result}")
        return result

    async def update(self, id_column: str, id_value: Any, data: dict) -> Optional[Record]:
        """Update a row by ID.

        Args:
            id_column: Name of the ID column
            id_value: Value of the ID
            data: Dictionary of columns to update

        Returns:
            The updated row or None if not found
        """
        if not data:
            return await self.get_by_id(id_column, id_value)

        set_clause = ", ".join(f"{k} = ${i+1}" for i, k in enumerate(data.keys()))
        query = (
            f"UPDATE {self.table_name} SET {set_clause} "
            f"WHERE {id_column} = ${len(data)+1} RETURNING *"
        )

        result = await db.fetchrow(query, *data.values(), id_value)
        logger.debug(f"Updated row in {self.table_name}: {result}")
        return result

    async def delete(self, id_column: str, id_value: Any) -> bool:
        """Delete a row by ID.

        Args:
            id_column: Name of the ID column
            id_value: Value of the ID

        Returns:
            True if deleted, False if not found
        """
        query = f"DELETE FROM {self.table_name} WHERE {id_column} = $1"
        result = await db.execute(query, id_value)
        deleted = result == "DELETE 1"
        if deleted:
            logger.debug(f"Deleted row from {self.table_name}: {id_column}={id_value}")
        return deleted

    async def count(self, where_clause: str = None, params: List[Any] = None) -> int:
        """Count rows.

        Args:
            where_clause: Optional WHERE clause
            params: Query parameters

        Returns:
            Number of matching rows
        """
        params = params or []
        query = f"SELECT COUNT(*) as count FROM {self.table_name}"
        if where_clause:
            query += f" WHERE {where_clause}"

        result = await db.fetchval(query, *params)
        return result or 0

    async def exists(self, id_column: str, id_value: Any) -> bool:
        """Check if a row exists.

        Args:
            id_column: Name of the ID column
            id_value: Value of the ID

        Returns:
            True if exists, False otherwise
        """
        query = (
            f"SELECT 1 FROM {self.table_name} "
            f"WHERE {id_column} = $1 LIMIT 1"
        )
        return await db.fetchval(query, id_value) is not None

    async def batch_get(self, id_column: str, id_values: List[Any]) -> List[Record]:
        """Get multiple rows by IDs in a single query (efficient).

        Args:
            id_column: Name of the ID column
            id_values: List of ID values

        Returns:
            List of matching rows
        """
        if not id_values:
            return []

        query = f"SELECT * FROM {self.table_name} WHERE {id_column} = ANY($1)"
        return await db.fetch(query, id_values)
