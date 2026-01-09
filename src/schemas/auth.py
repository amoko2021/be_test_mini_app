"""Authentication schemas."""

from typing import Any, Dict, Optional

from pydantic import BaseModel, Field


class ValidateRequest(BaseModel):
    """Validate init data request."""

    initData: str = Field(..., description="Telegram WebApp initData")


class ValidateResponse(BaseModel):
    """Validate init data response."""

    ok: bool = True
    data: Dict[str, Any] = Field(..., description="Parsed and validated initData")
