"""Common request/response schemas."""

from typing import Any, Dict, Optional

from pydantic import BaseModel, Field


class APIResponse(BaseModel):
    """Standard API response format."""

    ok: bool = Field(..., description="Success status")
    data: Optional[Dict[str, Any]] = Field(None, description="Response data")
    message: Optional[str] = Field(None, description="Response message")
    error: Optional[str] = Field(None, description="Error message if failed")


class PaginationParams(BaseModel):
    """Pagination parameters."""

    limit: int = Field(100, ge=1, le=1000, description="Results per page")
    offset: int = Field(0, ge=0, description="Number of results to skip")


class PaginatedResponse(BaseModel):
    """Paginated API response."""

    ok: bool = Field(True)
    data: list = Field(..., description="List of items")
    total: int = Field(..., description="Total count of items")
    limit: int = Field(..., description="Items per page")
    offset: int = Field(..., description="Items skipped")


class ErrorResponse(BaseModel):
    """Error response."""

    ok: bool = Field(False)
    error: str = Field(..., description="Error message")
    code: Optional[str] = Field(None, description="Error code")
    details: Optional[Dict[str, Any]] = Field(None, description="Error details")
