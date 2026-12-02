"""
Prediction repository for minigame-related database operations.
"""

from datetime import datetime, timedelta
import pytz
from typing import Optional, List, Dict
from app.repositories.base import BaseRepository
from app.schemas.prediction import PredictionCategory


class PredictionRepository(BaseRepository):
    """Repository for prediction/minigame operations."""

    def _get_today_window(self):
        """Get start and end time for today's prediction window (19h yesterday - 18:30 today VN time)."""
        tz = pytz.timezone("Asia/Ho_Chi_Minh")
        now = datetime.now(tz)

        if now.hour >= 19:
            # We are in the window for TOMORROW's draw
            start = now.replace(hour=19, minute=0, second=0, microsecond=0)
            end = (now + timedelta(days=1)).replace(
                hour=18, minute=30, second=0, microsecond=0
            )
        else:
            # We are in the window for TODAY's draw
            start = (now - timedelta(days=1)).replace(
                hour=19, minute=0, second=0, microsecond=0
            )
            end = now.replace(hour=18, minute=30, second=0, microsecond=0)

        return start, end

    async def create_prediction(
        self,
        user_id: int,
        category: str,
        number: str,
        using_ticket: bool = False,
        tournament_id: Optional[int] = None,
    ) -> Optional[dict]:
        """Create a new prediction."""
        # Check if prediction exists
        if await self.prediction_exists(
            user_id, category, number, using_ticket, tournament_id
        ):
            return None

        async with self.pool.acquire() as conn:
            row = await conn.fetchrow(
                """
                INSERT INTO predictions (user_id, category, number, using_ticket, tournament_id, created_at, updated_at)
                VALUES ($1, $2, $3, $4, $5, NOW(), NOW())
                RETURNING id, user_id, category, number, using_ticket, tournament_id, created_at, updated_at
                """,
                user_id,
                category,
                number,
                using_ticket,
                tournament_id,
            )
            if row:
                vn_tz = pytz.timezone("Asia/Ho_Chi_Minh")
                return {
                    "id": row["id"],
                    "user_id": row["user_id"],
                    "category": row["category"],
                    "number": row["number"],
                    "using_ticket": row["using_ticket"],
                    "tournament_id": row["tournament_id"],
                    "created_at": (
                        row["created_at"].astimezone(vn_tz) if row["created_at"] else None
                    ),
                    "updated_at": (
                        row["updated_at"].astimezone(vn_tz) if row["updated_at"] else None
                    ),
                }
            return None

    async def delete_prediction(self, prediction_id: int, user_id: int) -> bool:
        """Delete a prediction by ID."""
        result = await self.execute(
            """
            DELETE FROM predictions
            WHERE id = $1 AND user_id = $2
            """,
            prediction_id,
            user_id,
        )
        return result == "DELETE 1"

    async def get_predictions_by_category(
        self,
        user_id: int,
        category: str,
        using_ticket: Optional[bool] = None,
        tournament_id: Optional[int] = None,
    ) -> List[dict]:
        """Get all predictions for a user in a specific category."""
        if tournament_id:
            query = """
                SELECT id, user_id, category, number, using_ticket, tournament_id, created_at, updated_at
                FROM predictions
                WHERE user_id = $1 
                AND category = $2
                AND tournament_id = $3
            """
            args = [user_id, category, tournament_id]
        else:
            start, end = self._get_today_window()
            query = """
                SELECT id, user_id, category, number, using_ticket, tournament_id, created_at, updated_at
                FROM predictions
                WHERE user_id = $1 
                AND category = $2
                AND created_at >= $3
                AND created_at <= $4
                AND tournament_id IS NULL
            """
            args = [user_id, category, start, end]

        if using_ticket is not None:
            query += f" AND using_ticket = ${len(args) + 1}"
            args.append(using_ticket)

        query += " ORDER BY created_at ASC"

        rows = await self.fetch_all(query, *args)

        vn_tz = pytz.timezone("Asia/Ho_Chi_Minh")
        return [
            {
                "id": row["id"],
                "user_id": row["user_id"],
                "category": row["category"],
                "number": row["number"],
                "using_ticket": row["using_ticket"],
                "tournament_id": row["tournament_id"],
                "created_at": (
                    row["created_at"].astimezone(vn_tz) if row["created_at"] else None
                ),
                "updated_at": (
                    row["updated_at"].astimezone(vn_tz) if row["updated_at"] else None
                ),
            }
            for row in rows
        ]

    async def get_prediction_count(
        self,
        user_id: int,
        category: str,
        using_ticket: Optional[bool] = None,
        tournament_id: Optional[int] = None,
    ) -> int:
        """Get count of predictions for a user in a category."""
        if tournament_id:
            query = """
                SELECT COUNT(*)
                FROM predictions
                WHERE user_id = $1 
                AND category = $2
                AND tournament_id = $3
            """
            args = [user_id, category, tournament_id]
        else:
            start, end = self._get_today_window()
            query = """
                SELECT COUNT(*)
                FROM predictions
                WHERE user_id = $1 
                AND category = $2
                AND created_at >= $3
                AND created_at <= $4
                AND tournament_id IS NULL
            """
            args = [user_id, category, start, end]

        if using_ticket is not None:
            query += f" AND using_ticket = ${len(args) + 1}"
            args.append(using_ticket)

        return await self.fetch_value(query, *args)

    async def get_all_predictions(
        self, user_id: int, using_ticket: Optional[bool] = None
    ) -> dict:
        """Get all predictions grouped by category."""
        categories = [
            PredictionCategory.DB_2,
            PredictionCategory.LOTO_2,
            PredictionCategory.DB_3,
            PredictionCategory.LOTO_3,
        ]
        result = {}
        for cat in categories:
            predictions = await self.get_predictions_by_category(
                user_id, cat, using_ticket
            )
            result[cat] = predictions
        return result

    async def prediction_exists(
        self,
        user_id: int,
        category: str,
        number: str,
        using_ticket: bool = False,
        tournament_id: Optional[int] = None,
    ) -> bool:
        """Check if a prediction already exists."""
        if tournament_id:
            count = await self.fetch_value(
                """
                SELECT COUNT(*)
                FROM predictions
                WHERE user_id = $1 
                AND category = $2 
                AND number = $3
                AND using_ticket = $4
                AND tournament_id = $5
                """,
                user_id,
                category,
                number,
                using_ticket,
                tournament_id,
            )
        else:
            start, end = self._get_today_window()
            count = await self.fetch_value(
                """
                SELECT COUNT(*)
                FROM predictions
                WHERE user_id = $1 
                AND category = $2 
                AND number = $3
                AND using_ticket = $4
                AND created_at >= $5
                AND created_at <= $6
                AND tournament_id IS NULL
                """,
                user_id,
                category,
                number,
                using_ticket,
                start,
                end,
            )
        return count > 0

    async def get_last_update_time(
        self, user_id: int, category: str, using_ticket: Optional[bool] = None
    ) -> Optional[str]:
        """Get the last update time for a category in the current daily window."""
        start, end = self._get_today_window()
        query = """
            SELECT MAX(updated_at) as last_update
            FROM predictions
            WHERE user_id = $1
            AND category = $2
            AND created_at >= $3
            AND created_at <= $4
            AND tournament_id IS NULL
        """
        args = [user_id, category, start, end]

        if using_ticket is not None:
            query += f" AND using_ticket = ${len(args) + 1}"
            args.append(using_ticket)

        row = await self.fetch_one(query, *args)
        if row and row["last_update"]:
            vn_tz = pytz.timezone("Asia/Ho_Chi_Minh")
            return row["last_update"].astimezone(vn_tz).strftime("%H:%M")
        return None

    async def clear_category_predictions(self, user_id: int, category: str) -> int:
        """Clear all predictions for a user in a category."""
        result = await self.execute(
            """
            DELETE FROM predictions
            WHERE user_id = $1 AND category = $2
            """,
            user_id,
            category,
        )
        return int(result.split()[1]) if result else 0

    async def get_predictions_for_window(
        self, start: datetime, end: datetime
    ) -> List[dict]:
        """Get all daily predictions for a specific time window."""
        rows = await self.fetch_all(
            """
            SELECT user_id, category, number, using_ticket
            FROM predictions
            WHERE created_at >= $1
            AND created_at <= $2
            AND tournament_id IS NULL
            AND using_ticket = FALSE
            """,
            start,
            end,
        )
        return [dict(row) for row in rows]

    async def get_all_today_predictions_grouped(self) -> List[dict]:
        """Get all predictions for today grouped by user and category."""
        start, end = self._get_today_window()
        return await self.get_predictions_for_window(start, end)

    async def get_today_guess(self, user_id: int) -> Optional[dict]:
        """Legacy: Get today's guess for user."""
        row = await self.fetch_one(
            """
            SELECT guess_number, guess_number_loto
            FROM minigame
            WHERE user_id = $1
            AND (time_guess AT TIME ZONE 'Asia/Ho_Chi_Minh')::date =
                (NOW() AT TIME ZONE 'Asia/Ho_Chi_Minh')::date
            LIMIT 1
            """,
            user_id,
        )
        if row:
            return {
                "guess_number": row["guess_number"],
                "guess_number_loto": row["guess_number_loto"],
            }
        return None

    async def insert_or_update_guess(
        self, user_id: int, guess_number: str, time_guess: datetime
    ) -> None:
        """Legacy: Insert or update guess number for today."""
        async with self.pool.acquire() as conn:
            result = await conn.execute(
                """
                UPDATE minigame
                SET guess_number = $1
                WHERE user_id = $2
                AND (time_guess AT TIME ZONE 'Asia/Ho_Chi_Minh')::date =
                    (NOW() AT TIME ZONE 'Asia/Ho_Chi_Minh')::date
                """,
                guess_number,
                user_id,
            )

            if result == "UPDATE 0":
                await conn.execute(
                    """
                    INSERT INTO minigame (user_id, guess_number, time_guess)
                    VALUES ($1, $2, $3)
                    """,
                    user_id,
                    guess_number,
                    time_guess,
                )

    async def insert_or_update_loto(
        self, user_id: int, guess_number_loto: str, time_guess: datetime
    ) -> dict:
        """Legacy: Insert or update loto guess for today."""
        async with self.pool.acquire() as conn:
            result = await conn.execute(
                """
                UPDATE minigame
                SET guess_number_loto = $1
                WHERE user_id = $2
                AND (time_guess AT TIME ZONE 'Asia/Ho_Chi_Minh')::date =
                    (NOW() AT TIME ZONE 'Asia/Ho_Chi_Minh')::date
                """,
                guess_number_loto,
                user_id,
            )

            if result == "UPDATE 0":
                await conn.execute(
                    """
                    INSERT INTO minigame (user_id, guess_number_loto, time_guess)
                    VALUES ($1, $2, $3)
                    """,
                    user_id,
                    guess_number_loto,
                    time_guess,
                )
                return {
                    "success": True,
                    "message": "Loto prediction created successfully",
                }

            return {
                "success": True,
                "message": "Loto prediction updated successfully",
            }

    async def get_today_guess_count(self) -> int:
        """Get count of unique users who guessed today."""
        return await self.fetch_value(
            """
            SELECT COUNT(DISTINCT user_id)
            FROM minigame
            WHERE (time_guess AT TIME ZONE 'Asia/Ho_Chi_Minh')::date =
                (NOW() AT TIME ZONE 'Asia/Ho_Chi_Minh')::date
            """
        )

    async def get_total_predictions_counts(self) -> Dict[str, int]:
        """Get total number of predictions for the current daily XSMB window."""
        start, end = self._get_today_window()

        free_count = await self.fetch_value(
            """
            SELECT COUNT(*) FROM predictions
            WHERE using_ticket = FALSE
            AND tournament_id IS NULL
            AND created_at >= $1 AND created_at <= $2
            """,
            start,
            end,
        )

        total = free_count or 0
        return {
            "total": total,
            "total_free": total,
            "total_ticket": 0,
        }

    async def mark_user_active(self, user_id: int) -> None:
        """Mark user as active today."""
        await self.execute(
            """
            INSERT INTO user_activity (user_id, active_date)
            VALUES ($1, (NOW() AT TIME ZONE 'Asia/Ho_Chi_Minh')::date)
            ON CONFLICT (user_id, active_date) DO NOTHING
            """,
            user_id,
        )

    async def get_today_active_count(self) -> int:
        """Get count of active users today."""
        return await self.fetch_value(
            """
            SELECT COUNT(*)
            FROM user_activity
            WHERE active_date = (NOW() AT TIME ZONE 'Asia/Ho_Chi_Minh')::date
            """
        )

    async def get_active_count_by_date(self, date_str: str) -> int:
        """Get count of active users by date."""
        return await self.fetch_value(
            """
            SELECT COUNT(*)
            FROM user_activity
            WHERE active_date = $1::date
            """,
            date_str,
        )
