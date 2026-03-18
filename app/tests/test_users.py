"""
Tests for user service.
"""

import pytest
from unittest.mock import AsyncMock, MagicMock

from app.services.user_service import UserService
from app.repositories.user_repository import UserRepository
from app.core.exceptions import NotFoundError


class TestUserService:
    """Tests for UserService."""

    @pytest.fixture
    def mock_user_repo(self) -> MagicMock:
        """Create mock UserRepository."""
        repo = MagicMock(spec=UserRepository)
        return repo

    @pytest.fixture
    def mock_telegram_service(self) -> MagicMock:
        """Create mock TelegramService."""
        from app.services.telegram_service import TelegramService

        service = MagicMock(spec=TelegramService)
        return service

    @pytest.fixture
    def user_service(
        self, mock_user_repo: MagicMock, mock_telegram_service: MagicMock
    ) -> UserService:
        """Create UserService with mocked repository and telegram service."""
        return UserService(mock_user_repo, telegram_service=mock_telegram_service)

    @pytest.mark.asyncio
    async def test_get_user_info_success(
        self,
        user_service: UserService,
        mock_user_repo: MagicMock,
    ):
        """Test getting user info successfully."""
        mock_user_repo.get_by_id = AsyncMock(
            return_value={
                "id": 1,
                "user_id": 123456789,
                "balance": 10000.0,
                "wallet": "TEST - 123 - BANK",
                "join_date": "2024-01-01",
                "language": "vi",
                "ticket": 0,
            }
        )

        result = await user_service.get_user_info(123456789)

        assert result["user_id"] == 123456789
        assert result["balance"] == 10000.0
        assert result["ticket"] == 0
        mock_user_repo.get_by_id.assert_called_once_with(123456789)

    @pytest.mark.asyncio
    async def test_get_user_info_not_found(
        self,
        user_service: UserService,
        mock_user_repo: MagicMock,
    ):
        """Test getting user info when user doesn't exist (should create)."""
        # First call returns None, second call returns new user
        new_user = {
            "id": 1,
            "user_id": 999,
            "balance": 0,
            "wallet": "",
            "join_date": "2024-01-01",
            "language": "vi",
            "ticket": 0,
        }
        mock_user_repo.get_by_id = AsyncMock(side_effect=[None, new_user])
        mock_user_repo.create = AsyncMock()

        result = await user_service.get_user_info(999)

        assert result == new_user
        assert mock_user_repo.get_by_id.call_count == 2
        mock_user_repo.create.assert_called_once_with(999)

    @pytest.mark.asyncio
    async def test_get_bank_account_success(
        self,
        user_service: UserService,
        mock_user_repo: MagicMock,
    ):
        """Test getting bank account info."""
        mock_user_repo.get_by_id = AsyncMock(
            return_value={
                "id": 1,
                "user_id": 123456789,
                "balance": 10000.0,
                "wallet": "NGUYEN VAN A - 1234567890 - VIETCOMBANK",
                "join_date": "2024-01-01",
                "language": "vi",
            }
        )

        result = await user_service.get_bank_account(123456789)

        assert result is not None
        assert result["accountName"] == "NGUYEN VAN A"
        assert result["accountNumber"] == "1234567890"
        assert result["bankName"] == "VIETCOMBANK"

    @pytest.mark.asyncio
    async def test_get_bank_account_empty_wallet(
        self,
        user_service: UserService,
        mock_user_repo: MagicMock,
    ):
        """Test getting bank account when wallet is empty."""
        mock_user_repo.get_by_id = AsyncMock(
            return_value={
                "id": 1,
                "user_id": 123456789,
                "balance": 0,
                "wallet": "",
                "join_date": "2024-01-01",
                "language": "vi",
            }
        )

        result = await user_service.get_bank_account(123456789)
        assert result is None

    @pytest.mark.asyncio
    async def test_update_bank_account(
        self,
        user_service: UserService,
        mock_user_repo: MagicMock,
    ):
        """Test updating bank account."""
        mock_user_repo.update_wallet = AsyncMock()

        result = await user_service.update_bank_account(
            user_id=123456789,
            bank_name="VIETCOMBANK",
            account_name="NGUYEN VAN A",
            account_number="1234567890",
        )

        assert result["bankName"] == "VIETCOMBANK"
        assert result["accountName"] == "NGUYEN VAN A"
        assert result["accountNumber"] == "1234567890"
        mock_user_repo.update_wallet.assert_called_once()

    @pytest.mark.asyncio
    async def test_update_balance(
        self,
        user_service: UserService,
        mock_user_repo: MagicMock,
    ):
        """Test updating user balance."""
        mock_user_repo.add_balance = AsyncMock()
        mock_user_repo.get_by_id = AsyncMock(
            return_value={
                "id": 1,
                "user_id": 123456789,
                "balance": 15000.0,
                "wallet": "",
                "join_date": "2024-01-01",
                "language": "vi",
            }
        )

        result = await user_service.update_balance(123456789, 5000.0)

        assert result["user_id"] == 123456789
        assert result["balance"] == 15000.0
        mock_user_repo.add_balance.assert_called_once_with(123456789, 5000.0)

    @pytest.mark.asyncio
    async def test_update_coins(
        self,
        user_service: UserService,
        mock_user_repo: MagicMock,
    ):
        """Test updating user coins."""
        mock_user_repo.add_coins = AsyncMock()
        mock_user_repo.get_by_id = AsyncMock(
            return_value={
                "id": 1,
                "user_id": 123456789,
                "balance": 10000.0,
                "coins": 5000.0,
                "wallet": "",
                "join_date": "2024-01-01",
                "language": "vi",
            }
        )

        result = await user_service.update_coins(123456789, 5000.0)

        assert result["user_id"] == 123456789
        assert result["coins"] == 5000.0
        mock_user_repo.add_coins.assert_called_once_with(123456789, 5000.0)

    def test_parse_bank_info_valid(self, user_service: UserService):
        """Test parsing valid bank info string."""
        wallet = "NGUYEN VAN A - 1234567890 - VIETCOMBANK"
        result = user_service._parse_bank_info(wallet)

        assert result is not None
        assert result["accountName"] == "NGUYEN VAN A"
        assert result["accountNumber"] == "1234567890"
        assert result["bankName"] == "VIETCOMBANK"

    def test_parse_bank_info_invalid(self, user_service: UserService):
        """Test parsing invalid bank info string."""
        result = user_service._parse_bank_info("invalid format")
        assert result is None

    def test_parse_bank_info_empty(self, user_service: UserService):
        """Test parsing empty bank info string."""
        result = user_service._parse_bank_info("")
        assert result is None

    @pytest.mark.asyncio
    async def test_update_language_success(
        self,
        user_service: UserService,
        mock_user_repo: MagicMock,
    ):
        """Test updating user language successfully."""
        mock_user_repo.get_by_id = AsyncMock(
            return_value={
                "id": 1,
                "user_id": 123456789,
                "balance": 10000.0,
                "wallet": "",
                "join_date": "2024-01-01",
                "language": "vi",
            }
        )
        mock_user_repo.update_language = AsyncMock()

        result = await user_service.update_language(123456789, "en")

        assert result["user_id"] == 123456789
        assert result["language"] == "en"
        mock_user_repo.update_language.assert_called_once_with(123456789, "en")

    @pytest.mark.asyncio
    async def test_update_language_user_not_found(
        self,
        user_service: UserService,
        mock_user_repo: MagicMock,
    ):
        """Test updating language when user doesn't exist."""
        mock_user_repo.get_by_id = AsyncMock(return_value=None)

        with pytest.raises(NotFoundError) as exc_info:
            await user_service.update_language(999, "en")

        assert "User 999 not found" in str(exc_info.value)

    @pytest.mark.asyncio
    async def test_add_ticket(
        self,
        user_service: UserService,
        mock_user_repo: MagicMock,
    ):
        """Test adding user tickets."""
        mock_user_repo.add_ticket = AsyncMock()
        mock_user_repo.get_by_id = AsyncMock(
            return_value={
                "id": 1,
                "user_id": 123456789,
                "balance": 10000.0,
                "wallet": "",
                "join_date": "2024-01-01",
                "language": "vi",
                "ticket": 5,
            }
        )

        result = await user_service.add_ticket(123456789, 2)

        assert result["user_id"] == 123456789
        assert result["ticket"] == 5
        mock_user_repo.add_ticket.assert_called_once_with(123456789, 2)

    @pytest.mark.asyncio
    async def test_set_ticket(
        self,
        user_service: UserService,
        mock_user_repo: MagicMock,
    ):
        """Test setting user tickets."""
        mock_user_repo.set_ticket = AsyncMock()
        mock_user_repo.get_by_id = AsyncMock(
            return_value={
                "id": 1,
                "user_id": 123456789,
                "balance": 10000.0,
                "wallet": "",
                "join_date": "2024-01-01",
                "language": "vi",
                "ticket": 10,
            }
        )

        result = await user_service.set_ticket(123456789, 10)

        assert result["user_id"] == 123456789
        assert result["ticket"] == 10
        mock_user_repo.set_ticket.assert_called_once_with(123456789, 10)

    @pytest.mark.asyncio
    async def test_check_membership_success(
        self,
        user_service: UserService,
        mock_telegram_service: MagicMock,
    ):
        """Test checking user membership successfully."""
        mock_telegram_service.is_user_member = AsyncMock(return_value=True)

        result = await user_service.check_membership(123456789, -100123456789)

        assert result["user_id"] == 123456789
        assert result["is_joined"] is True
        mock_telegram_service.is_user_member.assert_called_once_with(
            123456789, -100123456789
        )

    @pytest.mark.asyncio
    async def test_check_membership_custom_channel(
        self,
        user_service: UserService,
        mock_telegram_service: MagicMock,
    ):
        """Test checking user membership with a custom channel ID."""
        custom_channel = -999888777
        mock_telegram_service.is_user_member = AsyncMock(return_value=False)

        result = await user_service.check_membership(123456789, custom_channel)

        assert result["user_id"] == 123456789
        assert result["is_joined"] is False
        mock_telegram_service.is_user_member.assert_called_once_with(
            123456789, custom_channel
        )
