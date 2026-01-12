"""
Transaction repository for postback transaction operations.
"""

from typing import Optional
from app.repositories.base import BaseRepository


class TransactionRepository(BaseRepository):
    """Repository for transaction operations."""

    async def get_by_id(self, trans_id: str) -> Optional[dict]:
        """Get transaction by ID."""
        row = await self.fetch_one(
            """
            SELECT trans_id, user_id, amount, amount_usd, status, type, created_at, updated_at
            FROM transactions WHERE trans_id = $1
            """,
            trans_id,
        )
        if row:
            return {
                "trans_id": row["trans_id"],
                "user_id": row["user_id"],
                "amount": float(row["amount"]),
                "amount_usd": float(row["amount_usd"]) if row["amount_usd"] else None,
                "status": row["status"],
                "type": row["type"],
                "created_at": row["created_at"],
                "updated_at": row["updated_at"],
            }
        return None

    async def upsert(
        self,
        trans_id: str,
        user_id: int,
        amount: float,
        amount_usd: float,
        status: int,
        trans_type: Optional[str],
    ) -> None:
        """Insert or update transaction."""
        await self.execute(
            """
            INSERT INTO transactions (trans_id, user_id, amount, amount_usd, status, type, updated_at)
            VALUES ($1, $2, $3, $4, $5, $6, NOW())
            ON CONFLICT (trans_id)
            DO UPDATE SET
                status = EXCLUDED.status,
                updated_at = NOW()
            """,
            trans_id,
            user_id,
            amount,
            amount_usd,
            status,
            trans_type,
        )

    async def get_by_user_id(self, user_id: int, limit: int = 50) -> list[dict]:
        """Get transactions for user."""
        rows = await self.fetch_all(
            """
            SELECT trans_id, user_id, amount, amount_usd, status, type, created_at, updated_at
            FROM transactions
            WHERE user_id = $1
            ORDER BY created_at DESC
            LIMIT $2
            """,
            user_id,
            limit,
        )

        return [
            {
                "trans_id": row["trans_id"],
                "user_id": row["user_id"],
                "amount": float(row["amount"]),
                "amount_usd": float(row["amount_usd"]) if row["amount_usd"] else None,
                "status": row["status"],
                "type": row["type"],
                "created_at": row["created_at"].isoformat(),
                "updated_at": row["updated_at"].isoformat(),
            }
            for row in rows
        ]
