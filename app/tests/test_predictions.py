"""
Tests for prediction service.
"""

import pytest
from unittest.mock import AsyncMock, MagicMock

from app.services.prediction_service import PredictionService
from app.repositories.prediction_repository import PredictionRepository
from app.repositories.invite_repository import InviteRepository
from app.repositories.user_repository import UserRepository
from app.core.exceptions import ConflictError, ValidationError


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
        service = PredictionService(
            mock_prediction_repo,
            mock_invite_repo,
            mock_user_repo,
            telegram_service=None,
        )
        service._is_cutoff_closed = MagicMock(return_value=False)
        return service

    @pytest.mark.asyncio
    async def test_add_prediction_success(
        self,
        prediction_service: PredictionService,
        mock_prediction_repo: MagicMock,
        mock_invite_repo: MagicMock,
        mock_user_repo: MagicMock,
    ):
        """Test successful daily XSMB prediction addition."""
        mock_prediction_repo.get_prediction_count = AsyncMock(return_value=0)
        mock_prediction_repo.prediction_exists = AsyncMock(return_value=False)
        mock_user_repo.consume_ticket = AsyncMock(return_value=True)
        mock_prediction_repo.create_prediction = AsyncMock(
            return_value={
                "id": 1,
                "user_id": 123456789,
                "category": "db_2",
                "number": "89",
                "created_at": None,
                "updated_at": None,
            }
        )
        mock_prediction_repo.mark_user_active = AsyncMock()
        mock_invite_repo.get_by_invited_user = AsyncMock(return_value=None)

        result = await prediction_service.add_prediction(
            user_id=123456789,
            category="db_2",
            number="89",
        )

        assert result["user_id"] == 123456789
        assert result["number"] == "89"
        mock_user_repo.consume_ticket.assert_called_once_with(123456789)
        mock_user_repo.add_ticket.assert_not_called()

    @pytest.mark.asyncio
    async def test_add_prediction_no_tickets(
        self,
        prediction_service: PredictionService,
        mock_prediction_repo: MagicMock,
        mock_user_repo: MagicMock,
    ):
        """Test adding prediction fails when user has no prediction turns left."""
        mock_prediction_repo.get_prediction_count = AsyncMock(return_value=0)
        mock_prediction_repo.prediction_exists = AsyncMock(return_value=False)
        mock_user_repo.consume_ticket = AsyncMock(return_value=False)

        with pytest.raises(ValidationError) as exc_info:
            await prediction_service.add_prediction(
                user_id=123456789,
                category="db_2",
                number="89",
            )

        assert "hết lượt dự đoán" in str(exc_info.value)
        mock_prediction_repo.create_prediction.assert_not_called()

    @pytest.mark.asyncio
    async def test_add_prediction_cutoff_closed(
        self,
        prediction_service: PredictionService,
        mock_prediction_repo: MagicMock,
    ):
        """Test adding prediction when daily cutoff (18:00 - 19:00) is closed."""
        prediction_service._is_cutoff_closed = MagicMock(return_value=True)

        with pytest.raises(ValidationError) as exc_info:
            await prediction_service.add_prediction(
                user_id=123456789,
                category="db_2",
                number="89",
            )

        assert "Đã hết thời gian dự đoán" in str(exc_info.value)
        mock_prediction_repo.create_prediction.assert_not_called()

    @pytest.mark.asyncio
    async def test_add_prediction_max_limit(
        self,
        prediction_service: PredictionService,
        mock_prediction_repo: MagicMock,
    ):
        """Test adding prediction when max limit reached."""
        mock_prediction_repo.get_prediction_count = AsyncMock(return_value=10)

        with pytest.raises(ValidationError) as exc_info:
            await prediction_service.add_prediction(
                user_id=123456789,
                category="db_2",
                number="89",
            )

        assert "Tối đa 10 lượt dự đoán" in str(exc_info.value)

    @pytest.mark.asyncio
    async def test_add_prediction_invalid_format(
        self,
        prediction_service: PredictionService,
        mock_prediction_repo: MagicMock,
    ):
        """Test adding prediction with invalid number format for category."""
        # Test 2-digit category with 3-digit number
        with pytest.raises(ValidationError) as exc_info:
            await prediction_service.add_prediction(
                user_id=123456789,
                category="db_2",
                number="123",
            )
        assert "Số dự đoán phải có 2 chữ số" in str(exc_info.value)

        # Test 3-digit category with 2-digit number
        with pytest.raises(ValidationError) as exc_info:
            await prediction_service.add_prediction(
                user_id=123456789,
                category="db_3",
                number="12",
            )
        assert "Số dự đoán phải có 3 chữ số" in str(exc_info.value)

    @pytest.mark.asyncio
    async def test_add_prediction_duplicate(
        self,
        prediction_service: PredictionService,
        mock_prediction_repo: MagicMock,
    ):
        """Test adding duplicate prediction."""
        mock_prediction_repo.get_prediction_count = AsyncMock(return_value=0)
        mock_prediction_repo.prediction_exists = AsyncMock(return_value=True)

        with pytest.raises(ConflictError) as exc_info:
            await prediction_service.add_prediction(
                user_id=123456789,
                category="db_2",
                number="89",
            )

        assert "đã được dự đoán" in str(exc_info.value)

    @pytest.mark.asyncio
    async def test_remove_prediction_success(
        self,
        prediction_service: PredictionService,
        mock_prediction_repo: MagicMock,
    ):
        """Test successful prediction removal."""
        mock_prediction_repo.delete_prediction = AsyncMock(return_value=True)

        result = await prediction_service.remove_prediction(
            prediction_id=1, user_id=123456789
        )

        assert result is True

    @pytest.mark.asyncio
    async def test_get_user_predictions(
        self,
        prediction_service: PredictionService,
        mock_prediction_repo: MagicMock,
    ):
        """Test getting user predictions."""
        mock_prediction_repo.get_predictions_by_category = AsyncMock(return_value=[])
        mock_prediction_repo.get_last_update_time = AsyncMock(return_value="10:00")

        result = await prediction_service.get_user_predictions(123456789)

        assert len(result.categories) == 4
        assert result.categories[0].title == "Giải ĐB 2 số"

    @pytest.mark.asyncio
    async def test_get_category_predictions(
        self,
        prediction_service: PredictionService,
        mock_prediction_repo: MagicMock,
    ):
        """Test getting predictions for specific category."""
        mock_prediction_repo.get_predictions_by_category = AsyncMock(
            return_value=[
                {
                    "id": 1,
                    "user_id": 123456789,
                    "category": "db_2",
                    "number": "89",
                    "using_ticket": False,
                    "created_at": None,
                    "updated_at": None,
                }
            ]
        )
        mock_prediction_repo.get_last_update_time = AsyncMock(return_value="10:00")

        result = await prediction_service.get_category_predictions(123456789, "db_2")

        assert result.title == "Giải ĐB 2 số"
        assert result.count == 1
        assert result.numbers == ["89"]

    @pytest.mark.asyncio
    async def test_get_category_predictions_invalid(
        self,
        prediction_service: PredictionService,
    ):
        """Test getting predictions for invalid category."""
        with pytest.raises(ValidationError) as exc_info:
            await prediction_service.get_category_predictions(123456789, "invalid")

        assert "Danh mục không hợp lệ" in str(exc_info.value)

    @pytest.mark.asyncio
    async def test_clear_category_predictions(
        self,
        prediction_service: PredictionService,
        mock_prediction_repo: MagicMock,
    ):
        """Test clearing category predictions."""
        mock_prediction_repo.clear_category_predictions = AsyncMock(return_value=5)

        result = await prediction_service.clear_category_predictions(123456789, "db_2")

        assert result == 5

    @pytest.mark.asyncio
    async def test_create_prediction_success(
        self,
        prediction_service: PredictionService,
        mock_prediction_repo: MagicMock,
        mock_invite_repo: MagicMock,
    ):
        """Test successful prediction creation (legacy)."""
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
        """Test prediction creation when user already guessed today (legacy)."""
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
        """Test successful loto prediction creation (legacy)."""
        mock_prediction_repo.insert_or_update_loto = AsyncMock(
            return_value={
                "success": True,
                "message": "Loto prediction created successfully",
            }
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
        """Test getting today's prediction (legacy)."""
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
        """Test getting today's prediction when none exists (legacy)."""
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
        mock_prediction_repo.get_prediction_count = AsyncMock(return_value=0)
        mock_prediction_repo.prediction_exists = AsyncMock(return_value=False)
        mock_user_repo.consume_ticket = AsyncMock(return_value=True)
        mock_prediction_repo.create_prediction = AsyncMock(
            return_value={
                "id": 1,
                "user_id": 123456789,
                "category": "db_2",
                "number": "89",
                "created_at": None,
                "updated_at": None,
            }
        )
        mock_prediction_repo.mark_user_active = AsyncMock()
        mock_invite_repo.get_by_invited_user = AsyncMock(
            return_value={
                "inviter_user_id": 987654321,
                "rewarded": False,
            }
        )
        mock_user_repo.add_balance = AsyncMock()
        mock_invite_repo.mark_rewarded = AsyncMock()

        await prediction_service.add_prediction(
            user_id=123456789,
            category="db_2",
            number="89",
        )

        mock_user_repo.add_balance.assert_called_once_with(987654321, 1000)
        mock_invite_repo.mark_rewarded.assert_called_once_with(123456789)

    @pytest.mark.asyncio
    async def test_get_total_predictions_today(
        self,
        prediction_service: PredictionService,
        mock_prediction_repo: MagicMock,
    ):
        """Test getting total predictions today."""
        mock_prediction_repo.get_total_predictions_counts = AsyncMock(
            return_value={"total": 150, "total_free": 100, "total_ticket": 50}
        )

        result = await prediction_service.get_total_predictions_today()

        assert result["total"] == 150
        assert result["total_free"] == 100
        assert result["total_ticket"] == 50
        mock_prediction_repo.get_total_predictions_counts.assert_called_once()

    @pytest.mark.asyncio
    async def test_get_total_predictions_api_success(self):
        """Test GET /total-predictions API success."""
        from app.main import get_app
        from httpx import AsyncClient, ASGITransport
        from app.dependencies import get_prediction_service

        app = get_app()
        mock_service = MagicMock(spec=PredictionService)
        mock_service.get_total_predictions_today = AsyncMock(
            return_value={"total": 150, "total_free": 100, "total_ticket": 50}
        )

        app.dependency_overrides[get_prediction_service] = lambda: mock_service

        async with AsyncClient(
            transport=ASGITransport(app=app), base_url="http://test"
        ) as ac:
            response = await ac.get("/total-predictions")

        assert response.status_code == 200
        data = response.json()
        assert data["ok"] is True
        assert data["data"]["total"] == 150
        assert data["data"]["total_free"] == 100
        assert data["data"]["total_ticket"] == 50

        app.dependency_overrides.clear()
