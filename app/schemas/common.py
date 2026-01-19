"""
Common response schemas used across all endpoints.
"""

from typing import Any, Generic, Optional, TypeVar
from pydantic import BaseModel, Field

T = TypeVar("T")


class ErrorResponse(BaseModel):
    """Standard error response."""

    ok: bool = Field(default=False)
    error: str = Field(..., description="Error message")
    details: Optional[dict[str, Any]] = Field(
        default=None, description="Additional error details"
    )


class APIResponse(BaseModel, Generic[T]):
    """Standard API response wrapper."""

    ok: bool = Field(default=True)
    message: Optional[str] = Field(default=None, description="Optional success message")
    data: Optional[T] = Field(default=None, description="Response data")
    total: Optional[int] = Field(
        default=None, description="Total count for list responses"
    )

    class Config:
        json_schema_extra = {
            "example": {
                "ok": True,
                "message": "Operation successful",
                "data": {"id": 1, "name": "example"},
            }
        }


class HealthResponse(BaseModel):
    """Health check response."""

    ok: bool = True
    status: str = "healthy"
