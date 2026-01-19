"""
Frontend logging schemas.
"""

from typing import Any, Optional
from pydantic import BaseModel, Field


class ErrorInfo(BaseModel):
    """Error information from frontend."""

    name: Optional[str] = Field(default=None)
    message: Optional[str] = Field(default=None)
    stack: Optional[str] = Field(default=None)
    code: Optional[str] = Field(default=None)
    config: Optional[dict[str, Any]] = Field(default=None)
    response: Optional[dict[str, Any]] = Field(default=None)


class LogRequest(BaseModel):
    """Request body for frontend log submission."""

    level: str = Field(
        default="info",
        pattern="^(error|warn|info)$",
        description="Log level: error, warn, or info",
    )
    message: str = Field(..., min_length=1, description="Log message")
    error: Optional[ErrorInfo] = Field(default=None, description="Error details")
    context: Optional[dict[str, Any]] = Field(
        default=None, description="Additional context"
    )
    user: Optional[dict[str, Any]] = Field(default=None, description="User information")
    device: Optional[dict[str, Any]] = Field(
        default=None, description="Device information"
    )


class LogResponse(BaseModel):
    """Response for log submission."""

    log_id: int = Field(..., description="Created log entry ID")
