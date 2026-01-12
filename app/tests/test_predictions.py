"""
Tests for prediction service.
"""

import pytest
from unittest.mock import AsyncMock, MagicMock

from app.services.prediction_service import PredictionService
from app.repositories.prediction_repository import PredictionRepository
from app.repositories.invite_repository import InviteRepository
from app.repositories.user_repository import UserRepository
from app.core.exceptions import ConflictError


class TestPredictionService:
    """Tests for PredictionService."""

    @pytest.fixture
    def mock_prediction_repo(self) -> MagicMock:
        """Create mock PredictionRepository."""
        return MagicMock(spec=PredictionRepository)

    @pytest.fixture
    def mock_invite_repo(self) -> MagicMock:
        """Create mock InviteRepository."""
        return MagicMock(spec=InviteRepository)

    @pytest.fixture
    def mock_user_repo(self) -> MagicMock:
        """Create mock UserRepository."""
        return MagicMock(spec=UserRepository)

    @pytest.fixture
    def prediction_service(
        self,
        mock_prediction_repo: MagicMock,
        mock_invite_repo: MagicMock,
        mock_user_repo: MagicMock,
    ) -> PredictionService:
        """Create PredictionService with mocked dependencies."""
        return PredictionService(
            mock_prediction_repo,
            mock_invite_repo,
            mock_user_repo,
            telegram_service=None,
        )

    @pytest.mark.asyncio
    async def test_create_prediction_success(
        self,
        prediction_service: PredictionService,
        mock_prediction_repo: MagicMock,
        mock_invite_repo: MagicMock,
    ):
        """Test successful prediction creation."""
        mock_prediction_repo.get_today_guess = AsyncMock(return_value=None)
        mock_prediction_repo.insert_or_update_guess = AsyncMock()
        mock_invite_repo.get_by_invited_user = AsyncMock(return_value=None)

        result = await prediction_service.create_prediction(
            user_id=123456789,
            guess_number="42",
        )

        assert result["user_id"] == 123456789
        assert result["guess_number"] == "42"
        mock_prediction_repo.insert_or_update_guess.assert_called_once()

    @pytest.mark.asyncio
    async def test_create_prediction_already_guessed(
        self,
        prediction_service: PredictionService,
        mock_prediction_repo: MagicMock,
    ):
        """Test prediction creation when user already guessed today."""
        mock_prediction_repo.get_today_guess = AsyncMock(
            return_value={"guess_number": "99", "guess_number_loto": None}
        )

        with pytest.raises(ConflictError) as exc_info:
            await prediction_service.create_prediction(
                user_id=123456789,
                guess_number="42",
            )

        assert "already made a prediction" in str(exc_info.value)
        assert exc_info.value.details["existing_guess"] == "99"

    @pytest.mark.asyncio
    async def test_create_loto_prediction_success(
        self,
        prediction_service: PredictionService,
        mock_prediction_repo: MagicMock,
    ):
        """Test successful loto prediction creation."""
        mock_prediction_repo.insert_or_update_loto = AsyncMock(
            return_value={"success": True, "message": "Loto prediction created successfully"}
        )

        result = await prediction_service.create_loto_prediction(
            user_id=123456789,
            guess_number="77",
        )

        assert result["user_id"] == 123456789
        assert result["guess_number_loto"] == "77"
        mock_prediction_repo.insert_or_update_loto.assert_called_once()

    @pytest.mark.asyncio
    async def test_get_today_prediction(
        self,
        prediction_service: PredictionService,
        mock_prediction_repo: MagicMock,
    ):
        """Test getting today's prediction."""
        mock_prediction_repo.get_today_guess = AsyncMock(
            return_value={"guess_number": "42", "guess_number_loto": "77"}
        )

        result = await prediction_service.get_today_prediction(123456789)

        assert result is not None
        assert result["guess_number"] == "42"
        assert result["guess_number_loto"] == "77"

    @pytest.mark.asyncio
    async def test_get_today_prediction_none(
        self,
        prediction_service: PredictionService,
        mock_prediction_repo: MagicMock,
    ):
        """Test getting today's prediction when none exists."""
        mock_prediction_repo.get_today_guess = AsyncMock(return_value=None)

        result = await prediction_service.get_today_prediction(123456789)

        assert result is None

    @pytest.mark.asyncio
    async def test_invite_reward_processing(
        self,
        prediction_service: PredictionService,
        mock_prediction_repo: MagicMock,
        mock_invite_repo: MagicMock,
        mock_user_repo: MagicMock,
    ):
        """Test that invite rewards are processed on first prediction."""
        mock_prediction_repo.get_today_guess = AsyncMock(return_value=None)
        mock_prediction_repo.insert_or_update_guess = AsyncMock()
        mock_invite_repo.get_by_invited_user = AsyncMock(
            return_value={
                "inviter_user_id": 987654321,
                "rewarded": False,
            }
        )
        mock_user_repo.add_balance = AsyncMock()
        mock_invite_repo.mark_rewarded = AsyncMock()

        await prediction_service.create_prediction(
            user_id=123456789,
            guess_number="42",
        )

        # Verify reward was given
        mock_user_repo.add_balance.assert_called_once_with(987654321, 1000)
        mock_invite_repo.mark_rewarded.assert_called_once_with(123456789)
