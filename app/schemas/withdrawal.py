"""
Withdrawal-related schemas.
"""

from typing import Optional
from pydantic import BaseModel, Field


class BankAccountInfo(BaseModel):
    """Bank account info for withdrawal."""

    accountName: str = Field(..., description="Account holder name")
    accountNumber: str = Field(..., description="Account number")
    bankName: str = Field(..., description="Bank name")


class WithdrawRequest(BaseModel):
    """Request body for creating a withdrawal."""

    userId: int = Field(..., description="User ID")
    amount: float = Field(..., gt=0, description="Amount to withdraw")
    bank_account: Optional[BankAccountInfo] = Field(
        default=None, description="Bank account details"
    )


class WithdrawResponse(BaseModel):
    """Response for successful withdrawal request."""

    request_id: int = Field(..., description="Withdrawal request ID")
    amount: float = Field(..., description="Withdrawal amount")
    new_balance: float = Field(..., description="Remaining balance")


class WithdrawHistoryItem(BaseModel):
    """Single withdrawal history entry."""

    id: int = Field(..., description="Withdrawal request ID")
    user_id: int = Field(..., description="User ID")
    amount: float = Field(..., description="Withdrawal amount")
    status: str = Field(..., description="Request status: pending, paid, canceled")
    created_at: str = Field(..., description="Creation timestamp")
    updated_at: Optional[str] = Field(default=None, description="Last update timestamp")
    bank_info: Optional[str] = Field(default=None, description="Bank account info")
