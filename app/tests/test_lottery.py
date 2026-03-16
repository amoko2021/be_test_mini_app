"""
Tests for lottery service.
"""

import pytest
from unittest.mock import AsyncMock, MagicMock

from app.services.lottery_service import LotteryService
from app.repositories.prediction_repository import PredictionRepository
from app.repositories.user_repository import UserRepository
from app.repositories.transaction_repository import TransactionRepository
from app.services.telegram_service import TelegramService
from app.config import Settings


class TestLotteryService:
    """Tests for LotteryService."""

    @pytest.fixture
    def settings(self) -> Settings:
        """Create test settings."""
        return Settings(
            bot_token="test_bot_token",
            database_url="postgresql://test:test@localhost/test",
            app_secure_hash="test_secure_hash",
            channel_id=-100123456789,
        )

    @pytest.fixture
    def mock_prediction_repo(self) -> MagicMock:
        """Create mock PredictionRepository."""
        return MagicMock(spec=PredictionRepository)

    @pytest.fixture
    def mock_user_repo(self) -> MagicMock:
        """Create mock UserRepository."""
        return MagicMock(spec=UserRepository)

    @pytest.fixture
    def mock_transaction_repo(self) -> MagicMock:
        """Create mock TransactionRepository."""
        return MagicMock(spec=TransactionRepository)

    @pytest.fixture
    def mock_telegram_service(self) -> MagicMock:
        """Create mock TelegramService."""
        return MagicMock(spec=TelegramService)

    @pytest.fixture
    def lottery_service(
        self,
        mock_prediction_repo: MagicMock,
        mock_user_repo: MagicMock,
        mock_transaction_repo: MagicMock,
        settings: Settings,
        mock_telegram_service: MagicMock,
    ) -> LotteryService:
        """Create LotteryService with mocked dependencies."""
        return LotteryService(
            mock_prediction_repo,
            mock_user_repo,
            mock_transaction_repo,
            settings,
            mock_telegram_service,
        )

    @pytest.mark.asyncio
    async def test_award_user_large_win_notification(
        self,
        lottery_service: LotteryService,
        mock_user_repo: MagicMock,
        mock_transaction_repo: MagicMock,
        mock_telegram_service: MagicMock,
    ):
        """Test notification for large lottery win."""
        user_id = 123456789
        amount = 2000000.0
        date_str = "14-1-2026"

        mock_user_repo.get_by_id = AsyncMock(return_value={"language": "vi"})
        mock_user_repo.add_balance = AsyncMock()
        mock_transaction_repo.upsert = AsyncMock()
        mock_telegram_service.send_message = AsyncMock()

        await lottery_service._award_user(user_id, amount, date_str)

        # Should send 2 messages: 1 to user, 1 to admin channel
        assert mock_telegram_service.send_message.call_count == 2

        # Check admin notification
        calls = mock_telegram_service.send_message.call_args_list
        admin_call = calls[1]  # Second call should be to admin
        assert admin_call.kwargs["chat_id"] == -100123456789
        assert "2,000,000" in admin_call.kwargs["text"]
        assert "Lottery Win Alert" in admin_call.kwargs["text"]

    @pytest.mark.asyncio
    async def test_award_user_small_win_no_admin_notification(
        self,
        lottery_service: LotteryService,
        mock_user_repo: MagicMock,
        mock_transaction_repo: MagicMock,
        mock_telegram_service: MagicMock,
    ):
        """Test no admin notification for small lottery win."""
        user_id = 123456789
        amount = 5000.0
        date_str = "14-1-2026"

        mock_user_repo.get_by_id = AsyncMock(return_value={"language": "vi"})
        mock_user_repo.add_balance = AsyncMock()
        mock_transaction_repo.upsert = AsyncMock()
        mock_telegram_service.send_message = AsyncMock()

        await lottery_service._award_user(user_id, amount, date_str)

        # Should send 1 message: to user only
        assert mock_telegram_service.send_message.call_count == 1

        # Check user notification
        call = mock_telegram_service.send_message.call_args
        assert call.args[0] == user_id

    @pytest.mark.asyncio
    async def test_process_daily_results_summary_notification(
        self,
        lottery_service: LotteryService,
        mock_prediction_repo: MagicMock,
        mock_user_repo: MagicMock,
        mock_transaction_repo: MagicMock,
        mock_telegram_service: MagicMock,
    ):
        """Test summary notification in process_daily_results."""
        # Arrange
        mock_data = {"time": "14-1-2026", "results": {"ĐB": ["12345"]}}
        lottery_service.fetch_xsmb_result = AsyncMock(return_value=mock_data)

        predictions = [
            {"user_id": 1, "category": "db_2", "number": "45", "using_ticket": False},
            {"user_id": 2, "category": "db_2", "number": "45", "using_ticket": True},
            {"user_id": 3, "category": "db_2", "number": "00", "using_ticket": False},
        ]
        mock_prediction_repo.get_all_today_predictions_grouped = AsyncMock(
            return_value=predictions
        )

        mock_user_repo.get_by_id = AsyncMock(return_value={"language": "vi"})
        mock_user_repo.add_balance = AsyncMock()
        mock_transaction_repo.upsert = AsyncMock()
        mock_telegram_service.send_message = AsyncMock()

        # Act
        await lottery_service.process_daily_results()

        # Assert
        # Calls expected:
        # 1. User 1 win notification
        # 2. User 2 win notification
        # 3. Admin notification for User 2 (amount > 10000)
        # 4. User 3 loss notification (newly added)
        # 5. Summary notification
        assert mock_telegram_service.send_message.call_count == 5

        calls = mock_telegram_service.send_message.call_args_list
        summary_call = calls[-1]
        assert summary_call.kwargs["chat_id"] == -100123456789
        assert "Tổng kết XSMB ngày" in summary_call.kwargs["text"]
        assert "Tổng lượt tham gia: 3" in summary_call.kwargs["text"]
        assert "Miễn phí:" in summary_call.kwargs["text"]
        assert "Vé:" in summary_call.kwargs["text"]
        assert "1" in summary_call.kwargs["text"]  # User 1 is a free winner
        assert "2" in summary_call.kwargs["text"]  # User 2 is a ticket winner

        # Check loss notification for User 3
        loss_call = calls[3]
        assert loss_call.args[0] == 3
        assert "Rất tiếc" in loss_call.args[1] or "Unfortunately" in loss_call.args[1]
