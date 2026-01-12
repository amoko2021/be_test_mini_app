"""
Withdrawal repository for withdrawal-related database operations.
"""

from typing import Optional
import asyncpg
from app.repositories.base import BaseRepository


class WithdrawalRepository(BaseRepository):
    """Repository for withdrawal operations."""

    async def create(
        self,
        user_id: int,
        amount: float,
        bank_info: Optional[str] = None,
    ) -> int:
        """Create withdrawal request and return ID."""
        return await self.fetch_value(
            """
            INSERT INTO withdraw_requests (user_id, amount, status, bank_info)
            VALUES ($1, $2, 'pending', $3)
            RETURNING id
            """,
            user_id,
            amount,
            bank_info,
        )

    async def create_with_balance_deduction(
        self,
        pool: asyncpg.Pool,
        user_id: int,
        amount: float,
        bank_info: Optional[str] = None,
    ) -> dict:
        """
        Create withdrawal request with atomic balance deduction.
        Returns result dict with success status.
        """
        async with pool.acquire() as conn:
            # Check balance
            user_data = await conn.fetchrow(
                "SELECT balance FROM users WHERE user_id = $1", user_id
            )

            if not user_data:
                return {"success": False, "error": "User not found"}

            current_balance = float(user_data["balance"])

            if current_balance < amount:
                return {
                    "success": False,
                    "error": "Insufficient balance",
                    "current_balance": current_balance,
                    "requested_amount": amount,
                }

            # Atomic transaction
            async with conn.transaction():
                await conn.execute(
                    "UPDATE users SET balance = balance - $1 WHERE user_id = $2",
                    amount,
                    user_id,
                )

                request_id = await conn.fetchval(
                    """
                    INSERT INTO withdraw_requests (user_id, amount, status, bank_info)
                    VALUES ($1, $2, 'pending', $3)
                    RETURNING id
                    """,
                    user_id,
                    amount,
                    bank_info,
                )

            return {
                "success": True,
                "request_id": request_id,
                "amount": amount,
                "new_balance": current_balance - amount,
            }

    async def get_by_user_id(self, user_id: int) -> list[dict]:
        """Get withdrawal history for user."""
        rows = await self.fetch_all(
            """
            SELECT id, user_id, amount, status, created_at, updated_at, bank_info
            FROM withdraw_requests
            WHERE user_id = $1
            ORDER BY created_at DESC
            """,
            user_id,
        )

        return [
            {
                "id": row["id"],
                "user_id": row["user_id"],
                "amount": float(row["amount"]),
                "status": row["status"],
                "created_at": row["created_at"].strftime("%Y-%m-%d %H:%M:%S"),
                "updated_at": (
                    row["updated_at"].strftime("%Y-%m-%d %H:%M:%S")
                    if row["updated_at"]
                    else None
                ),
                "bank_info": row["bank_info"],
            }
            for row in rows
        ]

    async def mark_as_paid(self, withdraw_id: int) -> bool:
        """Mark withdrawal as paid. Returns True if updated."""
        result = await self.execute(
            """
            UPDATE withdraw_requests
            SET status = 'paid', updated_at = NOW()
            WHERE id = $1 AND status = 'pending'
            """,
            withdraw_id,
        )
        return result.endswith("1")

    async def mark_as_canceled(self, withdraw_id: int) -> bool:
        """Mark withdrawal as canceled. Returns True if updated."""
        result = await self.execute(
            """
            UPDATE withdraw_requests
            SET status = 'canceled', updated_at = NOW()
            WHERE id = $1 AND status = 'pending'
            """,
            withdraw_id,
        )
        return result.endswith("1")
