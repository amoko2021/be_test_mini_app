"""Prediction repository for game predictions."""

from datetime import date, datetime
from typing import List, Optional

from asyncpg import Record

from src.core.database import db
from src.core.logging import logger
from src.repositories.base import BaseRepository


class PredictionRepository(BaseRepository):
    """Repository for prediction operations."""

    def __init__(self):
        """Initialize prediction repository."""
        super().__init__("minigame")

    async def get_today_guess(self, user_id: int, tz: str = "Asia/Ho_Chi_Minh") -> Optional[Record]:
        """Get today's prediction for a user.

        Args:
            user_id: Telegram user ID
            tz: Timezone for date calculation

        Returns:
            Prediction record or None
        """
        query = (
            f"SELECT * FROM {self.table_name} "
            f"WHERE user_id = $1 "
            f"AND DATE(time_guess AT TIME ZONE '{tz}') = "
            f"DATE(NOW() AT TIME ZONE '{tz}') "
            f"LIMIT 1"
        )
        return await db.fetchrow(query, user_id)

    async def create_prediction(
        self,
        user_id: int,
        guess_number: str,
        time_guess: datetime,
    ) -> Record:
        """Create a new prediction.

        Args:
            user_id: Telegram user ID
            guess_number: 2-digit guess (00-99)
            time_guess: Time of prediction

        Returns:
            Created prediction record
        """
        query = (
            "INSERT INTO minigame (user_id, guess_number, time_guess) "
            "VALUES ($1, $2, $3) RETURNING *"
        )
        result = await db.fetchrow(query, user_id, guess_number, time_guess)
        logger.info(f"Created prediction for user {user_id}: {guess_number}")
        return result

    async def update_guess_loto(
        self,
        user_id: int,
        guess_number_loto: str,
        time_guess: datetime,
    ) -> Record:
        """Update or create loto guess for today.

        Args:
            user_id: Telegram user ID
            guess_number_loto: 2-digit loto guess
            time_guess: Time of prediction

        Returns:
            Updated or created prediction record
        """
        # Check if exists
        existing = await self.get_today_guess(user_id)

        if existing:
            # Update
            query = (
                "UPDATE minigame SET guess_number_loto = $1 "
                "WHERE id = $2 RETURNING *"
            )
            result = await db.fetchrow(query, guess_number_loto, existing["id"])
        else:
            # Create
            query = (
                "INSERT INTO minigame (user_id, guess_number_loto, time_guess) "
                "VALUES ($1, $2, $3) RETURNING *"
            )
            result = await db.fetchrow(query, user_id, guess_number_loto, time_guess)

        logger.info(f"Updated loto guess for user {user_id}: {guess_number_loto}")
        return result

    async def get_user_predictions(
        self,
        user_id: int,
        limit: int = 30,
    ) -> List[Record]:
        """Get recent predictions for a user.

        Args:
            user_id: Telegram user ID
            limit: Maximum predictions to return

        Returns:
            List of predictions
        """
        query = (
            "SELECT * FROM minigame WHERE user_id = $1 "
            "ORDER BY time_guess DESC LIMIT $2"
        )
        return await db.fetch(query, user_id, limit)

    async def get_predictions_by_date(self, guess_date: date) -> List[Record]:
        """Get all predictions for a specific date.

        Args:
            guess_date: Date to filter by

        Returns:
            List of predictions for that date
        """
        query = (
            "SELECT * FROM minigame "
            "WHERE DATE(time_guess AT TIME ZONE 'Asia/Ho_Chi_Minh') = $1 "
            "ORDER BY time_guess"
        )
        return await db.fetch(query, guess_date)

    async def has_guessed_today(self, user_id: int) -> bool:
        """Check if user has made a prediction today.

        Args:
            user_id: Telegram user ID

        Returns:
            True if user has guessed today
        """
        prediction = await self.get_today_guess(user_id)
        return prediction is not None and prediction["guess_number"] is not None


# Global instance
prediction_repo = PredictionRepository()
