"""
Postback webhook schemas.
"""

from typing import Optional
from pydantic import BaseModel, Field


class PostbackParams(BaseModel):
    """Parameters received from survey postback."""

    status: str = Field(..., description="Transaction status")
    trans_id: str = Field(..., description="Transaction ID")
    user_id: str = Field(..., description="User ID")
    amount_local: str = Field(..., description="Amount in local currency")
    secure_hash: str = Field(..., description="Security hash for validation")
    subid_1: Optional[str] = Field(default=None)
    subid_2: Optional[str] = Field(default=None)
    amount_usd: Optional[str] = Field(default=None)
    ip_click: Optional[str] = Field(default=None)
    type: Optional[str] = Field(
        default=None, description="Postback type: complete, out, bonus"
    )


class TransactionInfo(BaseModel):
    """Transaction record information."""

    trans_id: str = Field(..., description="Transaction ID")
    user_id: int = Field(..., description="User ID")
    amount: float = Field(..., description="Transaction amount")
    amount_usd: Optional[float] = Field(default=None)
    status: int = Field(..., description="Status: 1=active, 2=reversed")
    type: Optional[str] = Field(default=None)
    created_at: str = Field(..., description="Creation timestamp")
    updated_at: str = Field(..., description="Last update timestamp")
