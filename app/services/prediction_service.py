"""
Prediction service for minigame business logic.
"""

from datetime import datetime
from typing import Optional
import pytz

from app.repositories.prediction_repository import PredictionRepository
from app.repositories.invite_repository import InviteRepository
from app.repositories.user_repository import UserRepository
from app.services.telegram_service import TelegramService
from app.core.exceptions import ConflictError


class PredictionService:
    """Service for prediction/minigame operations."""

    def __init__(
        self,
        prediction_repo: PredictionRepository,
        invite_repo: InviteRepository,
        user_repo: UserRepository,
        telegram_service: Optional[TelegramService] = None,
    ):
        self.prediction_repo = prediction_repo
        self.invite_repo = invite_repo
        self.user_repo = user_repo
        self.telegram = telegram_service
        self.tz = pytz.timezone("Asia/Ho_Chi_Minh")

    async def create_prediction(self, user_id: int, guess_number: str) -> dict:
        """
        Create prediction for số đề.
        Checks for existing guess and handles invite rewards.
        """
        # Check if already guessed today
        existing = await self.prediction_repo.get_today_guess(user_id)
        if existing and existing.get("guess_number"):
            raise ConflictError(
                "You have already made a prediction today",
                details={"existing_guess": existing["guess_number"]},
            )

        current_time = datetime.now(self.tz)
        await self.prediction_repo.insert_or_update_guess(
            user_id, guess_number, current_time
        )

        # Handle invite reward
        await self._process_invite_reward(user_id)

        return {
            "user_id": user_id,
            "guess_number": guess_number,
            "time_guess": current_time.strftime("%Y-%m-%d %H:%M:%S"),
        }

    async def create_loto_prediction(
        self, user_id: int, guess_number: str
    ) -> dict:
        """Create or update loto prediction."""
        current_time = datetime.now(self.tz)
        result = await self.prediction_repo.insert_or_update_loto(
            user_id, guess_number, current_time
        )

        return {
            "user_id": user_id,
            "guess_number_loto": guess_number,
            "time_guess": current_time.strftime("%Y-%m-%d %H:%M:%S"),
            "message": result["message"],
        }

    async def get_today_prediction(self, user_id: int) -> Optional[dict]:
        """Get today's prediction for user."""
        return await self.prediction_repo.get_today_guess(user_id)

    async def _process_invite_reward(self, user_id: int) -> None:
        """Process invite reward if applicable."""
        invite = await self.invite_repo.get_by_invited_user(user_id)

        if invite and not invite.get("rewarded"):
            inviter_id = invite["inviter_user_id"]

            # Don't reward self-invites
            if inviter_id != user_id:
                await self.user_repo.add_balance(inviter_id, 1000)
                await self.invite_repo.mark_rewarded(user_id)

                if self.telegram:
                    await self.telegram.send_message(
                        inviter_id,
                        "Bạn vừa nhận được <b>1,000 VNĐ</b> từ việc mời bạn bè tham gia bot và xác thực thành công!",
                    )
