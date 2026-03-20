"""
Tests for tournament service.
"""

import pytest
from unittest.mock import AsyncMock, MagicMock
from datetime import datetime, timedelta
import pytz

from app.services.tournament_service import TournamentService
from app.repositories.tournament_repository import TournamentRepository
from app.repositories.user_repository import UserRepository
from app.core.exceptions import ValidationError


class TestTournamentService:
    """Tests for TournamentService."""

    @pytest.fixture
    def mock_tournament_repo(self) -> MagicMock:
        """Create mock TournamentRepository."""
        return MagicMock(spec=TournamentRepository)

    @pytest.fixture
    def mock_user_repo(self) -> MagicMock:
        """Create mock UserRepository."""
        return MagicMock(spec=UserRepository)

    @pytest.fixture
    def tournament_service(
        self,
        mock_tournament_repo: MagicMock,
        mock_user_repo: MagicMock,
    ) -> TournamentService:
        """Create TournamentService with mocked dependencies."""
        return TournamentService(
            mock_tournament_repo,
            mock_user_repo,
        )

    @pytest.mark.asyncio
    async def test_get_current_tournament_exists(
        self,
        tournament_service: TournamentService,
        mock_tournament_repo: MagicMock,
    ):
        """Test getting current tournament when it exists."""
        now = datetime.now(pytz.timezone("Asia/Ho_Chi_Minh"))
        start_time = now.replace(minute=0, second=0, microsecond=0)
        mock_tournament_repo.get_tournament_by_start_time = AsyncMock(
            return_value={
                "id": 1,
                "start_time": start_time,
                "end_time": start_time + timedelta(hours=1),
                "status": "open",
                "result": None,
                "result_db_2": None,
                "result_loto_2": None,
                "result_db_3": None,
                "result_loto_3": None,
                "created_at": now,
                "updated_at": now,
            }
        )
        mock_tournament_repo.get_total_predictions = AsyncMock(return_value=10)

        result = await tournament_service.get_current_tournament(user_id=123)

        assert result["id"] == 1
        assert result["total_predictions"] == 10

    @pytest.mark.asyncio
    async def test_process_expired_tournaments(
        self,
        tournament_service: TournamentService,
        mock_tournament_repo: MagicMock,
        mock_user_repo: MagicMock,
    ):
        """Test processing expired tournaments."""
        now = datetime.now(pytz.timezone("Asia/Ho_Chi_Minh"))
        mock_tournament_repo.get_tournaments_to_process = AsyncMock(
            return_value=[
                {
                    "id": 1,
                    "start_time": now - timedelta(hours=1),
                    "end_time": now,
                    "status": "open",
                }
            ]
        )
        mock_tournament_repo.set_tournament_processing = AsyncMock()
        mock_tournament_repo.get_winners_by_category = AsyncMock(
            return_value=[123, 456]
        )
        mock_user_repo.add_coins = AsyncMock()
        mock_tournament_repo.close_tournament = AsyncMock()
        mock_tournament_repo.get_tournament_by_start_time = AsyncMock(
            return_value={
                "id": 2,
                "status": "open",
                "start_time": now.replace(minute=0, second=0, microsecond=0),
                "end_time": now.replace(minute=0, second=0, microsecond=0)
                + timedelta(hours=1),
                "result": None,
                "created_at": now,
                "updated_at": now,
                "result_db_2": None,
                "result_loto_2": None,
                "result_db_3": None,
                "result_loto_3": None,
            }
        )
        mock_tournament_repo.get_user_prediction = AsyncMock(return_value=None)
        mock_tournament_repo.get_total_predictions = AsyncMock(return_value=0)

        processed_ids = await tournament_service.process_expired_tournaments()

        assert processed_ids == [1]
        # 4 categories * 2 winners each = 8 calls
        assert mock_user_repo.add_coins.call_count == 8
        mock_tournament_repo.close_tournament.assert_called_once()
