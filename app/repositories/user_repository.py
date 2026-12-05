"""
User repository for user-related database operations.
"""

from typing import Optional
from app.repositories.base import BaseRepository


class UserRepository(BaseRepository):
    """Repository for user data operations."""

    async def get_by_id(self, user_id: int) -> Optional[dict]:
        """Get user by ID."""
        row = await self.fetch_one(
            """
            SELECT id, user_id, balance, coins, wallet, join_at, language, ticket
            FROM users WHERE user_id = $1
            """,
            user_id,
        )
        if row:
            return {
                "id": row["id"],
                "user_id": row["user_id"],
                "balance": row["balance"],
                "coins": row["coins"],
                "wallet": row["wallet"],
                "join_date": row["join_at"].strftime("%Y-%m-%d"),
                "language": row["language"],
                "ticket": row["ticket"],
            }
        return None

    async def exists(self, user_id: int) -> bool:
        """Check if user exists."""
        result = await self.fetch_value(
            "SELECT user_id FROM users WHERE user_id = $1", user_id
        )
        return result is not None

    async def create(
        self,
        user_id: int,
        balance: float = 0,
        coins: float = 0,
        wallet: str = "",
        ticket: int = 0,
    ) -> None:
        """Create user if not exists."""
        await self.execute(
            """
            INSERT INTO users (user_id, balance, coins, wallet, ticket)
            VALUES ($1, $2, $3, $4, $5)
            ON CONFLICT (user_id) DO NOTHING
            """,
            user_id,
            balance,
            coins,
            wallet,
            ticket,
        )

    async def get_balance(self, user_id: int) -> Optional[float]:
        """Get user balance."""
        return await self.fetch_value(
            "SELECT balance FROM users WHERE user_id = $1", user_id
        )

    async def add_balance(self, user_id: int, amount: float) -> None:
        """Add to user balance. Creates user if not exists."""
        await self.create(user_id)
        await self.execute(
            "UPDATE users SET balance = balance + $1 WHERE user_id = $2",
            amount,
            user_id,
        )

    async def subtract_balance(self, user_id: int, amount: float) -> None:
        """Subtract from user balance."""
        await self.execute(
            "UPDATE users SET balance = balance - $1 WHERE user_id = $2",
            amount,
            user_id,
        )

    async def get_coins(self, user_id: int) -> Optional[float]:
        """Get user coins."""
        return await self.fetch_value(
            "SELECT coins FROM users WHERE user_id = $1", user_id
        )

    async def add_coins(self, user_id: int, amount: float) -> None:
        """Add to user coins. Creates user if not exists."""
        await self.create(user_id)
        await self.execute(
            "UPDATE users SET coins = coins + $1 WHERE user_id = $2",
            amount,
            user_id,
        )

    async def subtract_coins(self, user_id: int, amount: float) -> None:
        """Subtract from user coins."""
        await self.execute(
            "UPDATE users SET coins = coins - $1 WHERE user_id = $2",
            amount,
            user_id,
        )

    async def update_wallet(self, user_id: int, wallet: str) -> None:
        """Update user wallet info. Creates user if not exists."""
        await self.create(user_id)
        await self.execute(
            "UPDATE users SET wallet = $1 WHERE user_id = $2",
            wallet,
            user_id,
        )

    async def update_language(self, user_id: int, language: str) -> None:
        """Update user language preference."""
        await self.execute(
            "UPDATE users SET language = $1 WHERE user_id = $2",
            language,
            user_id,
        )

    async def add_ticket(self, user_id: int, ticket: int) -> None:
        """Add tickets to user. Creates user if not exists."""
        await self.create(user_id)
        await self.execute(
            "UPDATE users SET ticket = ticket + $1 WHERE user_id = $2",
            ticket,
            user_id,
        )

    async def set_ticket(self, user_id: int, ticket: int) -> None:
        """Set user ticket count. Creates user if not exists."""
        await self.create(user_id)
        await self.execute(
            "UPDATE users SET ticket = $1 WHERE user_id = $2",
            ticket,
            user_id,
        )

    async def consume_ticket(self, user_id: int) -> bool:
        """Atomically decrement ticket by 1 if user has ticket > 0."""
        row = await self.fetch_one(
            """
            UPDATE users
            SET ticket = ticket - 1
            WHERE user_id = $1 AND ticket > 0
            RETURNING ticket
            """,
            user_id,
        )
        return row is not None

    async def get_all_ids(self) -> list[int]:
        """Get all user IDs."""
        rows = await self.fetch_all("SELECT user_id FROM users")
        return [row["user_id"] for row in rows]

    async def get_total_count(self) -> int:
        """Get total user count."""
        return await self.fetch_value("SELECT COUNT(*) FROM users")
