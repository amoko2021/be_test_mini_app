"""Prediction service with game logic."""

from datetime import datetime
from typing import Optional

import pytz
from asyncpg import Record

from src.core.cache import cache
from src.core.config import settings
from src.core.exceptions import DuplicateGuessError
from src.core.logging import logger
from src.repositories.prediction_repository import prediction_repo
from src.utils.validators import validate_guess_number


class PredictionService:
    """Service for prediction operations."""

    TZ = pytz.timezone("Asia/Ho_Chi_Minh")

    async def get_today_prediction(self, user_id: int) -> Optional[Record]:
        """Get today's prediction for user.

        Args:
            user_id: Telegram user ID

        Returns:
            Prediction record or None
        """
        # Try cache first
        cache_key = f"prediction:{user_id}:{datetime.now(self.TZ).date()}"
        cached = await cache.get(cache_key)
        if cached:
            logger.debug(f"Prediction for user {user_id} retrieved from cache")
            return cached

        # Get from database
        prediction = await prediction_repo.get_today_guess(user_id)
        if prediction:
            await cache.set(
                cache_key,
                dict(prediction),
                ttl=settings.cache_ttl_prediction,
            )
        return prediction

    async def create_prediction(
        self,
        user_id: int,
        guess_number: str,
    ) -> Record:
        """Create a new prediction.

        Args:
            user_id: Telegram user ID
            guess_number: 2-digit guess (00-99)

        Returns:
            Created prediction record

        Raises:
            DuplicateGuessError: If user already guessed today
            ValidationError: If guess format invalid
        """
        # Validate format
        validate_guess_number(guess_number)

        # Check if already guessed today
        existing = await self.get_today_prediction(user_id)
        if existing and existing.get("guess_number"):
            logger.warning(f"User {user_id} tried to create duplicate prediction")
            raise DuplicateGuessError()

        # Create prediction
        now = datetime.now(self.TZ)
        prediction = await prediction_repo.create_prediction(user_id, guess_number, now)

        # Invalidate cache
        cache_key = f"prediction:{user_id}:{now.date()}"
        await cache.delete(cache_key)

        logger.info(f"Created prediction for user {user_id}: {guess_number}")
        return prediction

    async def update_loto_guess(
        self,
        user_id: int,
        guess_number_loto: str,
    ) -> Record:
        """Update or create loto guess.

        Args:
            user_id: Telegram user ID
            guess_number_loto: 2-digit loto guess

        Returns:
            Updated prediction record

        Raises:
            ValidationError: If guess format invalid
        """
        # Validate format
        validate_guess_number(guess_number_loto)

        # Update or create
        now = datetime.now(self.TZ)
        prediction = await prediction_repo.update_guess_loto(
            user_id,
            guess_number_loto,
            now,
        )

        # Invalidate cache
        cache_key = f"prediction:{user_id}:{now.date()}"
        await cache.delete(cache_key)

        logger.info(f"Updated loto guess for user {user_id}: {guess_number_loto}")
        return prediction

    async def get_user_predictions(
        self,
        user_id: int,
        limit: int = 30,
    ) -> list:
        """Get user's recent predictions.

        Args:
            user_id: Telegram user ID
            limit: Maximum predictions to return

        Returns:
            List of predictions
        """
        predictions = await prediction_repo.get_user_predictions(user_id, limit)
        logger.debug(f"Retrieved {len(predictions)} predictions for user {user_id}")
        return predictions

    async def has_guessed_today(self, user_id: int) -> bool:
        """Check if user has guessed today.

        Args:
            user_id: Telegram user ID

        Returns:
            True if user has guessed
        """
        return await prediction_repo.has_guessed_today(user_id)


# Global instance
prediction_service = PredictionService()
