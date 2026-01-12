"""
Log service for frontend log handling.
"""

from typing import Any, Optional

from app.repositories.log_repository import LogRepository


class LogService:
    """Service for log operations."""

    def __init__(self, log_repo: LogRepository):
        self.log_repo = log_repo

    async def create_log(
        self,
        level: str,
        message: str,
        error: Optional[dict[str, Any]] = None,
        context: Optional[dict[str, Any]] = None,
        user_info: Optional[dict[str, Any]] = None,
        device_info: Optional[dict[str, Any]] = None,
    ) -> int:
        """Create log entry and return ID."""
        # Validate level
        if level not in ["error", "warn", "info"]:
            level = "info"

        return await self.log_repo.create(
            level=level,
            message=message,
            error=error,
            context=context,
            user_info=user_info,
            device_info=device_info,
        )

    async def get_recent_logs(self, limit: int = 100) -> list[dict]:
        """Get recent log entries."""
        return await self.log_repo.get_recent(limit)

    async def get_error_logs(self, limit: int = 100) -> list[dict]:
        """Get error log entries."""
        return await self.log_repo.get_by_level("error", limit)
