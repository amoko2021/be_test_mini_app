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
            json.dumps(error.get("response")) if error and error.get("response") else None,
            json.dumps(context) if context else None,
            json.dumps(user_info) if user_info else None,
            json.dumps(device_info) if device_info else None,
        )

    async def get_logs(
        self,
        level: Optional[str] = None,
        limit: int = 100,
        offset: int = 0,
        search: Optional[str] = None
    ) -> dict:
        """Get logs with filtering and pagination."""
        conditions = []
        params = []
        param_count = 1

        if level:
            conditions.append(f"level = ${param_count}")
            params.append(level)
            param_count += 1

        if search:
            conditions.append(f"message ILIKE ${param_count}")
            params.append(f"%{search}%")
            param_count += 1

        where_clause = "WHERE " + " AND ".join(conditions) if conditions else ""

        # Get total count
        total = await self.fetch_value(
            f"SELECT COUNT(*) FROM logs {where_clause}",
            *params
        )

        # Get logs
        rows = await self.fetch_all(
            f"""
            SELECT * FROM logs
            {where_clause}
            ORDER BY created_at DESC, id DESC
            LIMIT ${param_count} OFFSET ${param_count + 1}
            """,
            *params,
            limit,
            offset
        )

        # Get stats
        stats = await self.fetch_all(
            "SELECT level, COUNT(*) as count FROM logs GROUP BY level"
        )
        stats_dict = {row['level']: row['count'] for row in stats}
        stats_dict['total'] = total

        return {
            'logs': [dict(row) for row in rows],
            'total': total,
            'stats': stats_dict
        }

    async def clear_old_logs(self, days: int = 7) -> int:
        """Delete logs older than specified days."""
        result = await self.execute(
            f"DELETE FROM logs WHERE created_at < NOW() - INTERVAL '{days} days'"
        )
        # result is like "DELETE 123"
        try:
            return int(result.split()[-1])
        except (IndexError, ValueError):
            return 0

