"""User-related schemas."""

from datetime import datetime
from typing import Optional

from pydantic import BaseModel, Field


class UserData(BaseModel):
    """User information."""

    user_id: int = Field(..., description="Telegram user ID")
    balance: float = Field(0, description="User balance in VNĐ")
    wallet: Optional[str] = Field(None, description="Bank account info")
    join_at: Optional[datetime] = Field(None, description="Account creation time")

    class Config:
        from_attributes = True


class BalanceUpdate(BaseModel):
    """Update user balance request."""

    amount: float = Field(..., gt=0, description="Amount to add")


class BankAccount(BaseModel):
    """Bank account information."""

    accountName: str = Field(..., description="Account holder name")
    accountNumber: str = Field(..., description="Account number")
    bankName: str = Field(..., description="Bank name")


class BankAccountUpdate(BaseModel):
    """Update bank account request."""

    bankName: str = Field(..., description="Bank name")
    accountName: str = Field(..., description="Account holder name")
    accountNumber: str = Field(..., description="Account number")


class UserInfo(BaseModel):
    """Full user information."""

    user_id: int
    balance: float
    wallet: Optional[str] = None
    join_at: Optional[datetime] = None

    class Config:
        from_attributes = True
