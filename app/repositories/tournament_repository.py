"""
Tournament repository for tournament-related database operations.
"""

from datetime import datetime
from typing import Optional, List, Dict, Any
from app.repositories.base import BaseRepository


class TournamentRepository(BaseRepository):
    """Repository for tournament data operations."""

    async def get_tournament_by_start_time(
        self, start_time: datetime
    ) -> Optional[Dict[str, Any]]:
        """Get a tournament by its start time."""
        row = await self.fetch_one(
            """
            SELECT id, start_time, end_time, result, status, created_at, updated_at
            FROM tournaments
            WHERE start_time = $1
            """,
            start_time,
        )
        if row:
            return {
                "id": row["id"],
                "start_time": row["start_time"],
                "end_time": row["end_time"],
                "result": row["result"],
                "status": row["status"],
                "created_at": row["created_at"],
                "updated_at": row["updated_at"],
            }
        return None

    async def create_tournament(
        self, start_time: datetime, end_time: datetime
    ) -> Dict[str, Any]:
        """Create a new tournament."""
        row = await self.fetch_one(
            """
            INSERT INTO tournaments (start_time, end_time, status)
            VALUES ($1, $2, 'open')
            RETURNING id, start_time, end_time, result, status, created_at, updated_at
            """,
            start_time,
            end_time,
        )
        if not row:
            raise ValueError("Failed to create tournament")
        return {
            "id": row["id"],
            "start_time": row["start_time"],
            "end_time": row["end_time"],
            "result": row["result"],
            "status": row["status"],
            "created_at": row["created_at"],
            "updated_at": row["updated_at"],
        }

    async def close_tournament(self, tournament_id: int, result: str) -> None:
        """Close a tournament and set the result."""
        await self.execute(
            """
            UPDATE tournaments
            SET status = 'closed', result = $1, updated_at = NOW()
            WHERE id = $2
            """,
            result,
            tournament_id,
        )

    async def set_tournament_processing(self, tournament_id: int) -> None:
        """Set tournament status to processing."""
        await self.execute(
            "UPDATE tournaments SET status = 'processing' WHERE id = $1",
            tournament_id,
        )

    async def add_prediction(
        self, tournament_id: int, user_id: int, guess_number: str
    ) -> Dict[str, Any]:
        """Add a user's prediction for a tournament."""
        row = await self.fetch_one(
            """
            INSERT INTO tournament_predictions (tournament_id, user_id, guess_number)
            VALUES ($1, $2, $3)
            ON CONFLICT (tournament_id, user_id) DO UPDATE
            SET guess_number = EXCLUDED.guess_number
            RETURNING id, tournament_id, user_id, guess_number, created_at
            """,
            tournament_id,
            user_id,
            guess_number,
        )
        if not row:
            raise ValueError("Failed to add prediction")
        return {
            "id": row["id"],
            "tournament_id": row["tournament_id"],
            "user_id": row["user_id"],
            "guess_number": row["guess_number"],
            "created_at": row["created_at"],
        }

    async def get_user_prediction(
        self, tournament_id: int, user_id: int
    ) -> Optional[Dict[str, Any]]:
        """Get a user's prediction for a specific tournament."""
        row = await self.fetch_one(
            """
            SELECT id, tournament_id, user_id, guess_number, created_at
            FROM tournament_predictions
            WHERE tournament_id = $1 AND user_id = $2
            """,
            tournament_id,
            user_id,
        )
        if row:
            return {
                "id": row["id"],
                "tournament_id": row["tournament_id"],
                "user_id": row["user_id"],
                "guess_number": row["guess_number"],
                "created_at": row["created_at"],
            }
        return None

    async def get_total_predictions(self, tournament_id: int) -> int:
        """Get total number of predictions for a tournament."""
        return await self.fetch_value(
            "SELECT COUNT(*) FROM tournament_predictions WHERE tournament_id = $1",
            tournament_id,
        )

    async def get_winners(self, tournament_id: int, result: str) -> List[int]:
        """Get user IDs of winners for a tournament."""
        rows = await self.fetch_all(
            """
            SELECT user_id
            FROM tournament_predictions
            WHERE tournament_id = $1 AND guess_number = $2
            """,
            tournament_id,
            result,
        )
        return [row["user_id"] for row in rows]

    async def get_user_history(
        self, user_id: int, limit: int = 10
    ) -> List[Dict[str, Any]]:
        """Get tournament history for a user."""
        rows = await self.fetch_all(
            """
            SELECT t.id, t.start_time, t.end_time, t.result, t.status, tp.guess_number
            FROM tournaments t
            LEFT JOIN tournament_predictions tp ON t.id = tp.tournament_id AND tp.user_id = $1
            WHERE t.status = 'closed'
            ORDER BY t.end_time DESC
            LIMIT $2
            """,
            user_id,
            limit,
        )
        return [
            {
                "id": row["id"],
                "start_time": row["start_time"],
                "end_time": row["end_time"],
                "result": row["result"],
                "status": row["status"],
                "guess_number": row["guess_number"],
            }
            for row in rows
        ]

    async def get_tournaments_to_process(
        self, current_time: datetime
    ) -> List[Dict[str, Any]]:
        """Get open tournaments that have passed their prediction phase (45 mins)."""
        rows = await self.fetch_all(
            """
            SELECT id, start_time, end_time, result, status, created_at, updated_at
            FROM tournaments
            WHERE status = 'open' AND start_time + interval '45 minutes' <= $1
            """,
            current_time,
        )
        return [
            {
                "id": row["id"],
                "start_time": row["start_time"],
                "end_time": row["end_time"],
                "result": row["result"],
                "status": row["status"],
                "created_at": row["created_at"],
                "updated_at": row["updated_at"],
            }
            for row in rows
        ]
