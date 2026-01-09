"""Transaction repository for payment tracking."""

from typing import List, Optional

from asyncpg import Record

from src.core.database import db
from src.core.logging import logger
from src.repositories.base import BaseRepository


class TransactionRepository(BaseRepository):
    """Repository for transaction operations."""

    def __init__(self):
        """Initialize transaction repository."""
        super().__init__("transactions")

    async def get_by_trans_id(self, trans_id: str) -> Optional[Record]:
        """Get transaction by transaction ID.

        Args:
            trans_id: External transaction ID

        Returns:
            Transaction record or None
        """
        query = "SELECT * FROM transactions WHERE trans_id = $1"
        return await db.fetchrow(query, trans_id)

    async def create_transaction(
        self,
        trans_id: str,
        user_id: int,
        amount: float,
        amount_usd: float = 0,
        status: int = 1,
        trans_type: str = "complete",
    ) -> Record:
        """Create a new transaction record.

        Args:
            trans_id: External transaction ID
            user_id: Telegram user ID
            amount: Amount in VNĐ
            amount_usd: Amount in USD
            status: Transaction status (1=completed, 2=reversed)
            trans_type: Type of transaction (complete, out, bonus)

        Returns:
            Created transaction record
        """
        query = (
            "INSERT INTO transactions (trans_id, user_id, amount, amount_usd, status, type) "
            "VALUES ($1, $2, $3, $4, $5, $6) RETURNING *"
        )
        result = await db.fetchrow(query, trans_id, user_id, amount, amount_usd, status, trans_type)
        logger.info(
            f"Created transaction {trans_id} for user {user_id}: "
            f"{amount} VNĐ ({amount_usd} USD), status={status}"
        )
        return result

    async def update_status(self, trans_id: str, status: int) -> Optional[Record]:
        """Update transaction status.

        Args:
            trans_id: External transaction ID
            status: New status

        Returns:
            Updated transaction record
        """
        query = "UPDATE transactions SET status = $1 WHERE trans_id = $2 RETURNING *"
        result = await db.fetchrow(query, status, trans_id)
        if result:
            logger.info(f"Updated transaction {trans_id} status to {status}")
        return result

    async def get_user_transactions(
        self,
        user_id: int,
        limit: int = 50,
    ) -> List[Record]:
        """Get user's transactions.

        Args:
            user_id: Telegram user ID
            limit: Maximum transactions to return

        Returns:
            List of transactions
        """
        query = (
            "SELECT * FROM transactions WHERE user_id = $1 "
            "ORDER BY created_at DESC LIMIT $2"
        )
        return await db.fetch(query, user_id, limit)

    async def get_completed_transactions(self, user_id: int) -> List[Record]:
        """Get user's completed transactions.

        Args:
            user_id: Telegram user ID

        Returns:
            List of completed transactions
        """
        query = (
            "SELECT * FROM transactions WHERE user_id = $1 AND status = 1 "
            "ORDER BY created_at DESC"
        )
        return await db.fetch(query, user_id)

    async def get_total_earned(self, user_id: int) -> float:
        """Get total amount earned by user.

        Args:
            user_id: Telegram user ID

        Returns:
            Total earned amount
        """
        query = (
            "SELECT COALESCE(SUM(amount), 0) as total FROM transactions "
            "WHERE user_id = $1 AND status = 1"
        )
        result = await db.fetchval(query, user_id)
        return result or 0

    async def get_transactions_by_type(
        self,
        user_id: int,
        trans_type: str,
    ) -> List[Record]:
        """Get transactions of a specific type.

        Args:
            user_id: Telegram user ID
            trans_type: Transaction type (complete, out, bonus)

        Returns:
            List of matching transactions
        """
        query = (
            "SELECT * FROM transactions WHERE user_id = $1 AND type = $2 "
            "ORDER BY created_at DESC"
        )
        return await db.fetch(query, user_id, trans_type)


# Global instance
transaction_repo = TransactionRepository()
