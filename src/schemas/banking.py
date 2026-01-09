"""Banking-related schemas."""

from typing import List, Optional

from pydantic import BaseModel, Field


class WithdrawRequest(BaseModel):
    """Create withdrawal request."""

    userId: int = Field(..., description="User ID")
    amount: float = Field(..., gt=0, description="Withdrawal amount")
    bank_account: Optional[dict] = Field(None, description="Bank account details")


class WithdrawHistory(BaseModel):
    """Withdrawal history item."""

    id: int
    user_id: int
    amount: float
    bank_account: Optional[str] = None
    status: str  # pending, completed, rejected
    created_at: str

    class Config:
        from_attributes = True


class WithdrawHistoryList(BaseModel):
    """List of withdrawals."""

    ok: bool = True
    data: List[WithdrawHistory]
    total: int


class BankAccountInfo(BaseModel):
    """Bank account information."""

    accountName: str
    accountNumber: str
    bankName: str
