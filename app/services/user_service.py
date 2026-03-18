"""
User service for user-related business logic.
"""

from typing import Optional

from app.repositories.user_repository import UserRepository
from app.services.telegram_service import TelegramService
from app.core.exceptions import NotFoundError


class UserService:
    """Service for user operations."""

    def __init__(
        self,
        user_repo: UserRepository,
        telegram_service: Optional[TelegramService] = None,
    ):
        self.user_repo = user_repo
        self.telegram = telegram_service

    async def get_user_info(self, user_id: int) -> dict:
        """Get user information by ID."""
        user = await self.user_repo.get_by_id(user_id)
        if not user:
            await self.ensure_user_exists(user_id)
            user = await self.user_repo.get_by_id(user_id)
        return user

    async def get_bank_account(self, user_id: int) -> Optional[dict]:
        """Get parsed bank account info for user."""
        user = await self.user_repo.get_by_id(user_id)
        if not user:
            raise NotFoundError("User not found")

        wallet = user.get("wallet", "")
        return self._parse_bank_info(wallet)

    async def update_bank_account(
        self,
        user_id: int,
        bank_name: str,
        account_name: str,
        account_number: str,
    ) -> dict:
        """Update user's bank account information."""
        wallet_data = f"{account_name} - {account_number} - {bank_name}"
        await self.user_repo.update_wallet(user_id, wallet_data)
        return {
            "accountName": account_name,
            "accountNumber": account_number,
            "bankName": bank_name,
        }

    async def update_balance(
        self,
        user_id: int,
        amount: float,
        channel_id: Optional[int] = None,
    ) -> dict:
        """Add to user's balance and notify if amount > 5000."""
        await self.user_repo.add_balance(user_id, amount)

        # Send notification for large amounts
        if amount > 5000 and self.telegram and channel_id:
            await self.telegram.send_message(
                channel_id,
                f"User {user_id} vừa nhận được {amount} khi tham gia làm nhiệm vụ tại bot @ket_qua_xsmb_bot.",
            )

        user = await self.user_repo.get_by_id(user_id)
        return {
            "user_id": user_id,
            "balance": user["balance"] if user else amount,
        }

    async def update_coins(
        self,
        user_id: int,
        amount: float,
    ) -> dict:
        """Add to user's coins."""
        await self.user_repo.add_coins(user_id, amount)
        user = await self.user_repo.get_by_id(user_id)
        return {
            "user_id": user_id,
            "coins": user["coins"] if user else amount,
        }

    async def update_language(
        self,
        user_id: int,
        language: str,
    ) -> dict:
        """Update user's language preference."""
        user = await self.user_repo.get_by_id(user_id)
        if not user:
            raise NotFoundError(f"User {user_id} not found")

        await self.user_repo.update_language(user_id, language)
        return {
            "user_id": user_id,
            "language": language,
        }

    async def add_ticket(
        self,
        user_id: int,
        ticket: int,
    ) -> dict:
        """Add tickets to user."""
        await self.user_repo.add_ticket(user_id, ticket)
        user = await self.user_repo.get_by_id(user_id)
        return {
            "user_id": user_id,
            "ticket": user["ticket"] if user else ticket,
        }

    async def set_ticket(
        self,
        user_id: int,
        ticket: int,
    ) -> dict:
        """Set user's ticket count."""
        await self.user_repo.set_ticket(user_id, ticket)
        user = await self.user_repo.get_by_id(user_id)
        return {
            "user_id": user_id,
            "ticket": user["ticket"] if user else ticket,
        }

    async def check_membership(self, user_id: int, channel_id: int) -> dict:
        """Check if user is a member of the Telegram channel."""
        if not self.telegram:
            return {"user_id": user_id, "is_joined": False}

        is_joined = await self.telegram.is_user_member(user_id, channel_id)
        return {"user_id": user_id, "is_joined": is_joined}

    async def ensure_user_exists(self, user_id: int) -> None:
        """Ensure user exists in database."""
        await self.user_repo.create(user_id)

    @staticmethod
    def _parse_bank_info(wallet_data: str) -> Optional[dict]:
        """Parse bank info from wallet string format."""
        if not wallet_data or wallet_data.strip() == "":
            return None

        parts = [p.strip() for p in wallet_data.split("-")]
        if len(parts) != 3:
            return None

        return {
            "accountName": parts[0],
            "accountNumber": parts[1],
            "bankName": parts[2],
        }
