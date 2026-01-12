"""
Prediction repository for minigame-related database operations.
"""

from datetime import datetime
from typing import Optional
from app.repositories.base import BaseRepository


class PredictionRepository(BaseRepository):
    """Repository for prediction/minigame operations."""

    async def get_today_guess(self, user_id: int) -> Optional[dict]:
        """Get today's guess for user."""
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
        """Insert or update guess number for today."""
        async with self.pool.acquire() as conn:
            # Try update first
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

            # If no rows updated, insert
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
        """Insert or update loto guess for today."""
        async with self.pool.acquire() as conn:
            # Try update first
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
