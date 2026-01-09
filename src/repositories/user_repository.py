"""User repository for database operations."""

from typing import Optional

from asyncpg import Record

from src.core.database import db
from src.core.logging import logger
from src.repositories.base import BaseRepository


class UserRepository(BaseRepository):
    """Repository for user operations."""

    def __init__(self):
        """Initialize user repository."""
        super().__init__("users")

    async def get_by_user_id(self, user_id: int) -> Optional[Record]:
        """Get user by user_id.

        Args:
            user_id: Telegram user ID

        Returns:
            User record or None
        """
        return await self.get_by_id("user_id", user_id)

    async def create_or_get(self, user_id: int) -> Record:
        """Create user if not exists, or get existing.

        Args:
            user_id: Telegram user ID

        Returns:
            User record
        """
        # Try to get existing
        user = await self.get_by_user_id(user_id)
        if user:
            return user

        # Create new
        return await self.create({
            "user_id": user_id,
            "balance": 0,
            "wallet": "",
        })

    async def add_balance(self, user_id: int, amount: float) -> Optional[Record]:
        """Add balance to user.

        Args:
            user_id: Telegram user ID
            amount: Amount to add

        Returns:
            Updated user record
        """
        # Ensure user exists
        await self.create_or_get(user_id)

        query = (
            "UPDATE users SET balance = balance + $1 "
            "WHERE user_id = $2 RETURNING *"
        )
        user = await db.fetchrow(query, amount, user_id)
        logger.info(f"Added {amount} to user {user_id}, new balance: {user['balance']}")
        return user

    async def subtract_balance(self, user_id: int, amount: float) -> Optional[Record]:
        """Subtract balance from user.

        Args:
            user_id: Telegram user ID
            amount: Amount to subtract

        Returns:
            Updated user record
        """
        query = (
            "UPDATE users SET balance = balance - $1 "
            "WHERE user_id = $2 AND balance >= $1 RETURNING *"
        )
        user = await db.fetchrow(query, amount, user_id)
        if user:
            logger.info(f"Subtracted {amount} from user {user_id}, new balance: {user['balance']}")
        return user

    async def update_wallet(self, user_id: int, wallet_data: str) -> Optional[Record]:
        """Update user's wallet information.

        Args:
            user_id: Telegram user ID
            wallet_data: Bank account string (format: "Name - AccountNumber - BankName")

        Returns:
            Updated user record
        """
        return await self.update("user_id", user_id, {"wallet": wallet_data})

    async def get_balance(self, user_id: int) -> Optional[float]:
        """Get user's current balance.

        Args:
            user_id: Telegram user ID

        Returns:
            Balance amount or None if user not found
        """
        user = await self.get_by_user_id(user_id)
        return user["balance"] if user else None

    async def search_by_partial_id(self, user_id_prefix: str, limit: int = 10) -> list:
        """Search users by partial user ID (for admin).

        Args:
            user_id_prefix: Prefix of user ID
            limit: Max results

        Returns:
            List of matching users
        """
        query = (
            "SELECT * FROM users WHERE CAST(user_id AS TEXT) LIKE $1 "
            "LIMIT $2"
        )
        return await db.fetch(query, f"{user_id_prefix}%", limit)


# Global instance
user_repo = UserRepository()
