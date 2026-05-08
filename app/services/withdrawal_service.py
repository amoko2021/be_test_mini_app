"""
Withdrawal service for withdrawal business logic.
"""

import json
import logging
from typing import Optional
import asyncpg

from app.repositories.withdrawal_repository import WithdrawalRepository
from app.core.exceptions import InsufficientBalanceError, NotFoundError
from app.core.redis import get_redis


logger = logging.getLogger(__name__)


class WithdrawalService:
    """Service for withdrawal operations."""

    LOCK_KEY_PREFIX = "withdrawal_lock:"
    CHANNEL_NAME = "tournament_updates"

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
        Create withdrawal request with atomic balance deduction and distributed lock.
        Returns result with request_id and new_balance.
        """
        # Use Redis lock to prevent race conditions per user
        redis_client = await get_redis()
        lock = redis_client.lock(f"{self.LOCK_KEY_PREFIX}{user_id}", timeout=30)

        async with lock:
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

            # Broadcast update via WebSocket
            update_data = {
                "type": "withdrawal_created",
                "user_id": user_id,
                "amount": amount,
                "new_balance": result["new_balance"]
            }
            await redis_client.publish(self.CHANNEL_NAME, json.dumps(update_data))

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
