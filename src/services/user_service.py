"""User service with business logic."""

from typing import Optional

from asyncpg import Record

from src.core.cache import cache
from src.core.config import settings
from src.core.exceptions import NotFoundError
from src.core.logging import logger
from src.repositories.user_repository import user_repo
from src.utils.parsers import parse_bank_info


class UserService:
    """Service for user operations."""

    async def get_user(self, user_id: int) -> Optional[Record]:
        """Get user with caching.

        Args:
            user_id: Telegram user ID

        Returns:
            User record or None
        """
        # Try cache first
        cache_key = f"user:{user_id}"
        cached_user = await cache.get(cache_key)
        if cached_user:
            logger.debug(f"User {user_id} retrieved from cache")
            return cached_user

        # Get from database
        user = await user_repo.get_by_user_id(user_id)
        if user:
            # Cache it
            await cache.set(
                cache_key,
                dict(user),
                ttl=settings.cache_ttl_user,
            )
        return user

    async def create_or_get_user(self, user_id: int) -> Record:
        """Create user if not exists, or get existing.

        Args:
            user_id: Telegram user ID

        Returns:
            User record
        """
        user = await self.get_user(user_id)
        if user:
            return user

        # Create new user
        user = await user_repo.create_or_get(user_id)

        # Cache it
        cache_key = f"user:{user_id}"
        await cache.set(
            cache_key,
            dict(user),
            ttl=settings.cache_ttl_user,
        )

        logger.info(f"Created new user: {user_id}")
        return user

    async def get_balance(self, user_id: int) -> float:
        """Get user balance.

        Args:
            user_id: Telegram user ID

        Returns:
            User balance or 0 if not found

        Raises:
            NotFoundError: If user not found
        """
        user = await self.get_user(user_id)
        if not user:
            raise NotFoundError("User", user_id)
        return user["balance"]

    async def add_balance(self, user_id: int, amount: float) -> Record:
        """Add balance to user.

        Args:
            user_id: Telegram user ID
            amount: Amount to add

        Returns:
            Updated user record
        """
        user = await user_repo.add_balance(user_id, amount)

        # Invalidate cache
        cache_key = f"user:{user_id}"
        await cache.delete(cache_key)

        logger.info(f"Added {amount} VNĐ to user {user_id}")
        return user

    async def subtract_balance(self, user_id: int, amount: float) -> Record:
        """Subtract balance from user.

        Args:
            user_id: Telegram user ID
            amount: Amount to subtract

        Returns:
            Updated user record

        Raises:
            NotFoundError: If user not found or has insufficient balance
        """
        user = await user_repo.subtract_balance(user_id, amount)

        if not user:
            current_balance = await self.get_balance(user_id)
            raise NotFoundError(
                f"Insufficient balance. Have {current_balance}, need {amount}"
            )

        # Invalidate cache
        cache_key = f"user:{user_id}"
        await cache.delete(cache_key)

        logger.info(f"Subtracted {amount} VNĐ from user {user_id}")
        return user

    async def update_bank_account(
        self,
        user_id: int,
        account_name: str,
        account_number: str,
        bank_name: str,
    ) -> dict:
        """Update user's bank account.

        Args:
            user_id: Telegram user ID
            account_name: Account holder name
            account_number: Account number
            bank_name: Bank name

        Returns:
            Updated bank account info
        """
        wallet_data = f"{account_name} - {account_number} - {bank_name}"

        user = await user_repo.update_wallet(user_id, wallet_data)

        # Invalidate cache
        cache_key = f"user:{user_id}"
        await cache.delete(cache_key)

        logger.info(f"Updated bank account for user {user_id}")

        return {
            "accountName": account_name,
            "accountNumber": account_number,
            "bankName": bank_name,
        }

    async def get_bank_account(self, user_id: int) -> Optional[dict]:
        """Get user's bank account info.

        Args:
            user_id: Telegram user ID

        Returns:
            Bank account info or None
        """
        user = await self.get_user(user_id)
        if not user or not user.get("wallet"):
            return None

        return parse_bank_info(user["wallet"])


# Global instance
user_service = UserService()
