"""
User-related schemas.
"""

from typing import Optional
from pydantic import BaseModel, Field


class BankAccount(BaseModel):
    """Bank account information."""

    bankName: str = Field(..., description="Bank name")
    accountName: str = Field(..., description="Account holder name")
    accountNumber: str = Field(..., description="Account number")


class BankAccountUpdate(BaseModel):
    """Request body for updating bank account."""

    bankName: str = Field(..., min_length=1, description="Bank name")
    accountName: str = Field(..., min_length=1, description="Account holder name")
    accountNumber: str = Field(..., min_length=1, description="Account number")


class BalanceUpdate(BaseModel):
    """Request body for updating user balance."""

    amount: float = Field(..., description="Amount to add to balance")


class CoinsUpdate(BaseModel):
    """Request body for updating user coins."""

    amount: float = Field(..., description="Amount to add to coins")


class LanguageUpdate(BaseModel):
    """Request body for updating user language."""

    language: str = Field(
        ..., min_length=2, max_length=5, description="Language code (e.g., 'vi', 'en')"
    )


class TicketUpdate(BaseModel):
    """Request body for updating user tickets."""

    ticket: int = Field(..., description="Number of tickets to add (can be negative)")


class UserInfo(BaseModel):
    """User information response."""

    id: Optional[int] = Field(None, description="Internal user ID")
    user_id: int = Field(..., description="Telegram user ID")
    balance: float = Field(default=0, description="Current balance")
    coins: float = Field(default=0, description="Current coins")
    wallet: Optional[str] = Field(default="", description="Wallet/bank info string")
    join_date: str = Field(..., description="Join date in YYYY-MM-DD format")
    language: str = Field(default="vi", description="User language preference")
    ticket: int = Field(default=0, description="Number of tickets")


class UserCreate(BaseModel):
    """Data for creating a new user."""

    user_id: int
    balance: float = 0
    coins: float = 0
    wallet: str = ""
    ticket: int = 0


class MembershipResponse(BaseModel):
    """Membership status response."""

    user_id: int = Field(..., description="Telegram user ID")
    is_joined: bool = Field(..., description="Whether the user has joined the channel")
