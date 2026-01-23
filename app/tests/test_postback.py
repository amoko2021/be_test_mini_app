"""
Tests for postback service.
"""

import hashlib
import pytest
from unittest.mock import AsyncMock, MagicMock

from app.services.postback_service import PostbackService
from app.services.telegram_service import TelegramService
from app.repositories.transaction_repository import TransactionRepository
from app.repositories.user_repository import UserRepository
from app.config import Settings
from app.core.exceptions import InvalidHashError, NotFoundError


class TestPostbackService:
    """Tests for PostbackService."""

    @pytest.fixture
    def settings(self) -> Settings:
        """Create test settings."""
        return Settings(
            bot_token="test_bot_token",
            database_url="postgresql://test:test@localhost/test",
            app_secure_hash="test_secure_hash",
            sub_channel_id=-100123456789,
        )

    @pytest.fixture
    def mock_transaction_repo(self) -> MagicMock:
        """Create mock TransactionRepository."""
        return MagicMock(spec=TransactionRepository)

    @pytest.fixture
    def mock_user_repo(self) -> MagicMock:
        """Create mock UserRepository."""
        return MagicMock(spec=UserRepository)

    @pytest.fixture
    def mock_telegram_service(self) -> MagicMock:
        """Create mock TelegramService."""
        return MagicMock(spec=TelegramService)

    @pytest.fixture
    def postback_service(
        self,
        settings: Settings,
        mock_transaction_repo: MagicMock,
        mock_user_repo: MagicMock,
        mock_telegram_service: MagicMock,
    ) -> PostbackService:
        """Create PostbackService with mocked dependencies."""
        return PostbackService(
            settings, mock_transaction_repo, mock_user_repo, mock_telegram_service
        )

    def create_valid_hash(self, trans_id: str, secure_hash: str) -> str:
        """Create valid secure hash for testing."""
        return hashlib.md5(f"{trans_id}-{secure_hash}".encode()).hexdigest()

    def test_validate_hash_success(self, postback_service: PostbackService):
        """Test valid hash validation."""
        trans_id = "test_trans_123"
        valid_hash = self.create_valid_hash(trans_id, "test_secure_hash")

        assert postback_service.validate_hash(trans_id, valid_hash) is True

    def test_validate_hash_failure(self, postback_service: PostbackService):
        """Test invalid hash validation."""
        assert postback_service.validate_hash("trans_123", "invalid_hash") is False

    @pytest.mark.asyncio
    async def test_process_postback_invalid_hash(
        self,
        postback_service: PostbackService,
    ):
        """Test postback processing with invalid hash."""
        with pytest.raises(InvalidHashError):
            await postback_service.process_postback(
                trans_id="trans_123",
                user_id=123456789,
                amount_local=1000.0,
                status=1,
                postback_type="complete",
                secure_hash="invalid_hash",
            )

    @pytest.mark.asyncio
    async def test_process_postback_complete(
        self,
        postback_service: PostbackService,
        mock_transaction_repo: MagicMock,
        mock_user_repo: MagicMock,
    ):
        """Test processing complete postback."""
        trans_id = "trans_123"
        valid_hash = self.create_valid_hash(trans_id, "test_secure_hash")

        mock_user_repo.add_balance = AsyncMock()
        mock_transaction_repo.upsert = AsyncMock()

        result = await postback_service.process_postback(
            trans_id=trans_id,
            user_id=123456789,
            amount_local=1000.0,
            status=1,
            postback_type="complete",
            secure_hash=valid_hash,
        )

        assert result["ok"] is True
        assert result["amount_added"] == 1000.0
        mock_user_repo.add_balance.assert_called_once_with(123456789, 1000.0)

    @pytest.mark.asyncio
    async def test_process_postback_large_amount_notification(
        self,
        postback_service: PostbackService,
        mock_transaction_repo: MagicMock,
        mock_user_repo: MagicMock,
        mock_telegram_service: MagicMock,
    ):
        """Test notification for large transaction amount."""
        trans_id = "trans_large"
        valid_hash = self.create_valid_hash(trans_id, "test_secure_hash")
        amount = 15000.0

        mock_user_repo.add_balance = AsyncMock()
        mock_transaction_repo.upsert = AsyncMock()
        mock_telegram_service.send_message = AsyncMock()

        await postback_service.process_postback(
            trans_id=trans_id,
            user_id=123456789,
            amount_local=amount,
            status=1,
            postback_type="complete",
            secure_hash=valid_hash,
        )

        mock_telegram_service.send_message.assert_called_once()
        call_args = mock_telegram_service.send_message.call_args
        assert call_args.kwargs["chat_id"] == -100123456789
        assert "15,000" in call_args.kwargs["text"]

    @pytest.mark.asyncio
    async def test_process_postback_screenout_no_bonus(
        self,
        postback_service: PostbackService,
        mock_transaction_repo: MagicMock,
        mock_user_repo: MagicMock,
    ):
        """Test processing screenout with no bonus."""
        trans_id = "trans_456"
        valid_hash = self.create_valid_hash(trans_id, "test_secure_hash")

        mock_transaction_repo.upsert = AsyncMock()

        result = await postback_service.process_postback(
            trans_id=trans_id,
            user_id=123456789,
            amount_local=0,
            status=1,
            postback_type="out",
            secure_hash=valid_hash,
        )

        assert result["ok"] is True
        assert "no balance added" in result["message"].lower()
        mock_user_repo.add_balance.assert_not_called()

    @pytest.mark.asyncio
    async def test_process_postback_reversal(
        self,
        postback_service: PostbackService,
        mock_transaction_repo: MagicMock,
        mock_user_repo: MagicMock,
    ):
        """Test processing transaction reversal."""
        trans_id = "trans_789"
        valid_hash = self.create_valid_hash(trans_id, "test_secure_hash")

        mock_transaction_repo.get_by_id = AsyncMock(
            return_value={
                "trans_id": trans_id,
                "user_id": 123456789,
                "amount": 1000.0,
                "status": 1,
                "type": "complete",
            }
        )
        mock_user_repo.subtract_balance = AsyncMock()
        mock_transaction_repo.upsert = AsyncMock()

        result = await postback_service.process_postback(
            trans_id=trans_id,
            user_id=123456789,
            amount_local=1000.0,
            status=2,
            postback_type="complete",
            secure_hash=valid_hash,
        )

        assert result["ok"] is True
        assert "reversed" in result["message"].lower()
        mock_user_repo.subtract_balance.assert_called_once_with(123456789, 1000.0)

    @pytest.mark.asyncio
    async def test_process_postback_reversal_not_found(
        self,
        postback_service: PostbackService,
        mock_transaction_repo: MagicMock,
    ):
        """Test reversal when original transaction not found."""
        trans_id = "trans_999"
        valid_hash = self.create_valid_hash(trans_id, "test_secure_hash")

        mock_transaction_repo.get_by_id = AsyncMock(return_value=None)

        with pytest.raises(NotFoundError):
            await postback_service.process_postback(
                trans_id=trans_id,
                user_id=123456789,
                amount_local=1000.0,
                status=2,
                postback_type="complete",
                secure_hash=valid_hash,
            )
