"""
Authentication-related schemas.
"""

from typing import Any, Optional, Union
from pydantic import BaseModel, Field, field_validator


class TelegramUser(BaseModel):
    """Telegram user data from initData."""

    id: int = Field(..., description="Telegram user ID")
    first_name: Optional[str] = Field(default=None)
    last_name: Optional[str] = Field(default=None)
    username: Optional[str] = Field(default=None)
    language_code: Optional[str] = Field(default=None)
    is_premium: Optional[bool] = Field(default=None)
    allows_write_to_pm: Optional[bool] = Field(default=None)
    photo_url: Optional[str] = Field(default=None)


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
    signature: Optional[str] = Field(default=None)

    @field_validator("chat_instance", mode="before")
    @classmethod
    def convert_chat_instance(cls, v: Union[str, int, None]) -> Optional[str]:
        """Convert chat_instance to string (Telegram sends it as int)."""
        if v is None:
            return None
        return str(v)

    class Config:
        extra = "allow"  # Allow additional fields from Telegram


class AuthenticatedUser(BaseModel):
    """Authenticated user context attached to requests."""

    user_id: int
    user_data: dict[str, Any]
