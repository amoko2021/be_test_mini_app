"""
Authentication-related schemas.
"""

from typing import Any, Optional
from pydantic import BaseModel, Field


class TelegramUser(BaseModel):
    """Telegram user data from initData."""

    id: int = Field(..., description="Telegram user ID")
    first_name: Optional[str] = Field(default=None)
    last_name: Optional[str] = Field(default=None)
    username: Optional[str] = Field(default=None)
    language_code: Optional[str] = Field(default=None)
    is_premium: Optional[bool] = Field(default=None)
    allows_write_to_pm: Optional[bool] = Field(default=None)


class InitDataRequest(BaseModel):
    """Request body for validating initData."""

    initData: str = Field(..., description="Telegram WebApp initData string")


class ValidateResponse(BaseModel):
    """Response from validation endpoint."""

    user: Optional[TelegramUser] = Field(default=None)
    auth_date: Optional[int] = Field(default=None)
    query_id: Optional[str] = Field(default=None)
    chat_instance: Optional[str] = Field(default=None)
    chat_type: Optional[str] = Field(default=None)
    start_param: Optional[str] = Field(default=None)

    class Config:
        extra = "allow"  # Allow additional fields from Telegram


class AuthenticatedUser(BaseModel):
    """Authenticated user context attached to requests."""

    user_id: int
    user_data: dict[str, Any]
