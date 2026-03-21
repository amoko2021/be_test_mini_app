"""
Tests for tournament service fixes.
"""

import pytest
from unittest.mock import AsyncMock, MagicMock
from datetime import datetime, timedelta
import pytz

from app.services.tournament_service import TournamentService
from app.repositories.tournament_repository import TournamentRepository
from app.repositories.user_repository import UserRepository


class TestTournamentServiceFix:
    """Tests for TournamentService fixes."""

    @pytest.fixture
    def mock_tournament_repo(self) -> MagicMock:
        """Create mock TournamentRepository."""
        repo = MagicMock(spec=TournamentRepository)
        # Mock execute to avoid AttributeError
        repo.execute = AsyncMock()
        return repo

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
    async def test_process_expired_tournaments_saves_full_result_early(
        self,
        tournament_service: TournamentService,
        mock_tournament_repo: MagicMock,
        mock_user_repo: MagicMock,
    ):
        """Test that full_result is saved early during processing."""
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
        mock_tournament_repo.get_winners_by_category = AsyncMock(return_value=[])
        mock_tournament_repo.get_participants = AsyncMock(return_value=[])
        mock_tournament_repo.close_tournament = AsyncMock()
        mock_tournament_repo.get_tournament_by_start_time = AsyncMock(return_value=None)
        mock_tournament_repo.create_tournament = AsyncMock(
            return_value={"id": 2, "start_time": now, "end_time": now, "status": "open"}
        )
        mock_tournament_repo.get_total_predictions = AsyncMock(return_value=0)

        await tournament_service.process_expired_tournaments()

        # Check that set_tournament_processing was called with full_result
        args, kwargs = mock_tournament_repo.set_tournament_processing.call_args
        assert args[0] == 1  # tournament_id
        assert isinstance(args[1], dict)  # full_result
        assert "ĐB" in args[1]

    @pytest.mark.asyncio
    async def test_process_expired_tournaments_error_handling_fix(
        self,
        tournament_service: TournamentService,
        mock_tournament_repo: MagicMock,
    ):
        """Test that error handling uses tournament_repo.execute instead of self.execute."""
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
        # Force an error during processing
        mock_tournament_repo.set_tournament_processing = AsyncMock(
            side_effect=Exception("Test error")
        )

        # Mock get_tournament_by_start_time for the cleanup part
        mock_tournament_repo.get_tournament_by_start_time = AsyncMock(return_value=None)
        mock_tournament_repo.create_tournament = AsyncMock(
            return_value={"id": 2, "start_time": now, "end_time": now, "status": "open"}
        )
        mock_tournament_repo.get_total_predictions = AsyncMock(return_value=0)

        # This should not raise AttributeError: 'TournamentService' object has no attribute 'execute'
        await tournament_service.process_expired_tournaments()

        # Check that tournament_repo.execute was called to reset status
        mock_tournament_repo.execute.assert_called_with(
            "UPDATE tournaments SET status = 'open' WHERE id = $1",
            1,
        )
