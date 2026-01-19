"""
Log repository for frontend log storage operations.
"""

import json
from typing import Any, Optional
from app.repositories.base import BaseRepository


class LogRepository(BaseRepository):
    """Repository for log operations."""

    async def create(
        self,
        level: str,
        message: str,
        error: Optional[dict[str, Any]] = None,
        context: Optional[dict[str, Any]] = None,
        user_info: Optional[dict[str, Any]] = None,
        device_info: Optional[dict[str, Any]] = None,
    ) -> int:
        """Create log entry and return ID."""
        return await self.fetch_value(
            """
            INSERT INTO logs (
                level, message,
                error_name, error_message, error_stack, error_code, error_config, error_response,
                context, user_info, device_info
            )
            VALUES ($1, $2, $3, $4, $5, $6, $7, $8, $9, $10, $11)
            RETURNING id
            """,
            level,
            message,
            error.get("name") if error else None,
            error.get("message") if error else None,
            error.get("stack") if error else None,
            error.get("code") if error else None,
            json.dumps(error.get("config")) if error and error.get("config") else None,
            json.dumps(error.get("response"))
            if error and error.get("response")
            else None,
            json.dumps(context) if context else None,
            json.dumps(user_info) if user_info else None,
            json.dumps(device_info) if device_info else None,
        )

    async def get_recent(self, limit: int = 100) -> list[dict]:
        """Get recent log entries."""
        rows = await self.fetch_all(
            """
            SELECT id, level, message, error_name, error_message, created_at
            FROM logs
            ORDER BY created_at DESC
            LIMIT $1
            """,
            limit,
        )

        return [
            {
                "id": row["id"],
                "level": row["level"],
                "message": row["message"],
                "error_name": row["error_name"],
                "error_message": row["error_message"],
                "created_at": row["created_at"].isoformat(),
            }
            for row in rows
        ]

    async def get_by_level(self, level: str, limit: int = 100) -> list[dict]:
        """Get log entries by level."""
        rows = await self.fetch_all(
            """
            SELECT id, level, message, error_name, error_message, created_at
            FROM logs
            WHERE level = $1
            ORDER BY created_at DESC
            LIMIT $2
            """,
            level,
            limit,
        )

        return [
            {
                "id": row["id"],
                "level": row["level"],
                "message": row["message"],
                "error_name": row["error_name"],
                "error_message": row["error_message"],
                "created_at": row["created_at"].isoformat(),
            }
            for row in rows
        ]
