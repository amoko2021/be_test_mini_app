"""
Tournament repository for tournament-related database operations.
"""

import json
from datetime import datetime
from typing import Optional, List, Dict, Any
from app.repositories.base import BaseRepository


class TournamentRepository(BaseRepository):
    """Repository for tournament data operations."""

    def _parse_json(self, value: Any) -> Any:
        """Parse JSON value if it's a string."""
        if isinstance(value, str):
            try:
                return json.loads(value)
            except json.JSONDecodeError:
                return value
        return value

    async def get_tournament_by_start_time(
        self, start_time: datetime
    ) -> Optional[Dict[str, Any]]:
        """Get a tournament by its start time."""
        row = await self.fetch_one(
            """
            SELECT id, start_time, end_time, result, status, created_at, updated_at,
                   result_db_2, result_loto_2, result_db_3, result_loto_3, full_result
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
                "result_db_2": row["result_db_2"],
                "result_loto_2": row["result_loto_2"],
                "result_db_3": row["result_db_3"],
                "result_loto_3": row["result_loto_3"],
                "full_result": self._parse_json(row["full_result"]),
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
            RETURNING id, start_time, end_time, result, status, created_at, updated_at,
                      result_db_2, result_loto_2, result_db_3, result_loto_3, full_result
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
            "result_db_2": row["result_db_2"],
            "result_loto_2": row["result_loto_2"],
            "result_db_3": row["result_db_3"],
            "result_loto_3": row["result_loto_3"],
            "full_result": self._parse_json(row["full_result"]),
        }

    async def close_tournament(
        self,
        tournament_id: int,
        result_db_2: str,
        result_loto_2: str,
        result_db_3: str,
        result_loto_3: str,
        full_result: Dict[str, Any],
    ) -> None:
        """Close a tournament and set the results for all categories."""
        await self.execute(
            """
            UPDATE tournaments
            SET status = 'closed', 
                result_db_2 = $1, result_loto_2 = $2, 
                result_db_3 = $3, result_loto_3 = $4,
                full_result = $5::jsonb,
                updated_at = NOW()
            WHERE id = $6
            """,
            result_db_2,
            result_loto_2,
            result_db_3,
            result_loto_3,
            json.dumps(full_result),
            tournament_id,
        )

    async def set_tournament_processing(
        self,
        tournament_id: int,
        full_result: Optional[Dict[str, Any]] = None,
    ) -> None:
        """Set tournament status to processing and optionally save results."""
        if full_result:
            await self.execute(
                """
                UPDATE tournaments 
                SET status = 'processing', full_result = $1::jsonb 
                WHERE id = $2
                """,
                json.dumps(full_result),
                tournament_id,
            )
        else:
            await self.execute(
                "UPDATE tournaments SET status = 'processing' WHERE id = $1",
                tournament_id,
            )

    async def get_total_predictions(self, tournament_id: int) -> int:
        """Get total number of predictions for a tournament (Free)."""
        return await self.fetch_value(
            "SELECT COUNT(*) FROM predictions WHERE tournament_id = $1 AND using_ticket = FALSE",
            tournament_id,
        )

    async def get_participants(self, tournament_id: int) -> List[int]:
        """Get user IDs of all participants in a tournament (Free)."""
        rows = await self.fetch_all(
            "SELECT DISTINCT user_id FROM predictions WHERE tournament_id = $1 AND using_ticket = FALSE",
            tournament_id,
        )
        return [row["user_id"] for row in rows]

    async def get_winners_by_category(
        self, tournament_id: int, category: str, result: str
    ) -> List[int]:
        """Get user IDs of winners for a tournament category."""
        rows = await self.fetch_all(
            """
            SELECT user_id
            FROM predictions
            WHERE tournament_id = $1 AND category = $2 AND number = $3 AND using_ticket = FALSE
            """,
            tournament_id,
            category,
            result,
        )
        return [row["user_id"] for row in rows]

    async def get_user_history(
        self, user_id: int, limit: int = 10
    ) -> List[Dict[str, Any]]:
        """Get tournament history for a user."""
        rows = await self.fetch_all(
            """
            SELECT t.id, t.start_time, t.end_time, t.status, 
                   t.result_db_2, t.result_loto_2, t.result_db_3, t.result_loto_3,
                   t.full_result,
                   p.category, p.number as guess_number
            FROM tournaments t
            LEFT JOIN predictions p ON t.id = p.tournament_id AND p.user_id = $1 AND p.using_ticket = FALSE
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
                "status": row["status"],
                "category": row["category"],
                "guess_number": row["guess_number"],
                "result_db_2": row["result_db_2"],
                "result_loto_2": row["result_loto_2"],
                "result_db_3": row["result_db_3"],
                "result_loto_3": row["result_loto_3"],
                "full_result": self._parse_json(row["full_result"]),
            }
            for row in rows
        ]

    async def get_tournaments_to_process(
        self, current_time: datetime
    ) -> List[Dict[str, Any]]:
        """Get open or stuck processing tournaments that have passed their prediction phase (45 mins)."""
        # Use a small buffer (1 minute) to ensure we pick up tournaments that just reached 45 mins
        # Also pick up tournaments stuck in 'processing' for more than 10 minutes
        rows = await self.fetch_all(
            """
            SELECT id, start_time, end_time, result, status, created_at, updated_at, full_result
            FROM tournaments
            WHERE (status = 'open' AND start_time <= $1::TIMESTAMPTZ - interval '44 minutes')
            OR (status = 'processing' AND updated_at <= $1::TIMESTAMPTZ - interval '10 minutes')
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
                "full_result": self._parse_json(row["full_result"]),
            }
            for row in rows
        ]
