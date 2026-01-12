"""
Withdrawal service for withdrawal business logic.
"""

from typing import Optional
import asyncpg

from app.repositories.withdrawal_repository import WithdrawalRepository
from app.core.exceptions import InsufficientBalanceError, NotFoundError


class WithdrawalService:
    """Service for withdrawal operations."""

    def __init__(self, withdrawal_repo: WithdrawalRepository, pool: asyncpg.Pool):
        self.withdrawal_repo = withdrawal_repo
        self.pool = pool

    async def create_withdrawal(
        self,
        user_id: int,
        amount: float,
        bank_account: Optional[dict] = None,
    ) -> dict:
        """
        Create withdrawal request with atomic balance deduction.
        Returns result with request_id and new_balance.
        """
        # Format bank info string
        bank_info = None
        if bank_account:
            account_name = bank_account.get("accountName", "").strip()
            account_number = bank_account.get("accountNumber", "").strip()
            bank_name = bank_account.get("bankName", "").strip()
            if account_name and account_number and bank_name:
                bank_info = f"{account_name} - {account_number} - {bank_name}"

        result = await self.withdrawal_repo.create_with_balance_deduction(
            self.pool, user_id, amount, bank_info
        )

        if not result["success"]:
            if result["error"] == "User not found":
                raise NotFoundError("User not found")
            if result["error"] == "Insufficient balance":
                raise InsufficientBalanceError(
                    "Insufficient balance",
                    current_balance=result.get("current_balance", 0),
                    requested_amount=result.get("requested_amount", amount),
                )
            raise Exception(result["error"])

        return {
            "request_id": result["request_id"],
            "amount": result["amount"],
            "new_balance": result["new_balance"],
        }

    async def get_history(self, user_id: int) -> list[dict]:
        """Get withdrawal history for user."""
        return await self.withdrawal_repo.get_by_user_id(user_id)

    async def mark_as_paid(self, withdraw_id: int) -> bool:
        """Mark withdrawal as paid."""
        return await self.withdrawal_repo.mark_as_paid(withdraw_id)

    async def mark_as_canceled(self, withdraw_id: int) -> bool:
        """Mark withdrawal as canceled."""
        return await self.withdrawal_repo.mark_as_canceled(withdraw_id)
