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
from app.core.exceptions import ConflictError, ValidationError
from app.schemas.prediction import (
    PredictionCategory,
    CategoryPredictions,
    PredictionCategoriesResponse,
)


class PredictionService:
    """Service for prediction/minigame operations."""

    MAX_PREDICTIONS_PER_CATEGORY = 10

    CATEGORY_INFO = {
        PredictionCategory.DB_2: {
            "id": 1,
            "title": "Giải ĐB 2 số",
            "subtitle": "Tối đa 10 lượt dự đoán",
            "color": "red",
            "icon": "stars",
        },
        PredictionCategory.LOTO_2: {
            "id": 2,
            "title": "Lô Tô 2 số",
            "subtitle": "Tối đa 10 lượt dự đoán",
            "color": "blue",
            "icon": "filter_2",
        },
        PredictionCategory.DB_3: {
            "id": 3,
            "title": "Đặc Biệt 3 số",
            "subtitle": "Tối đa 10 lượt dự đoán",
            "color": "orange",
            "icon": "workspace_premium",
        },
        PredictionCategory.LOTO_3: {
            "id": 4,
            "title": "Lô Tô 3 số",
            "subtitle": "Tối đa 10 lượt dự đoán",
            "color": "indigo",
            "icon": "filter_3",
        },
    }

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

    async def add_prediction(self, user_id: int, category: str, number: str) -> dict:
        """
        Add a new prediction for a user in a category.
        Validates max count and duplicates.
        """
        try:
            category_enum = PredictionCategory(category)
        except ValueError:
            raise ValidationError(f"Invalid category: {category}")

        # Validate number format based on category
        if category_enum in [PredictionCategory.DB_2, PredictionCategory.LOTO_2]:
            if len(number) != 2 or not number.isdigit():
                raise ValidationError("Number must be 2 digits for this category")
        elif category_enum in [PredictionCategory.DB_3, PredictionCategory.LOTO_3]:
            if len(number) != 3 or not number.isdigit():
                raise ValidationError("Number must be 3 digits for this category")

        count = await self.prediction_repo.get_prediction_count(user_id, category)
        if count >= self.MAX_PREDICTIONS_PER_CATEGORY:
            raise ValidationError(
                f"Maximum {self.MAX_PREDICTIONS_PER_CATEGORY} predictions allowed for this category"
            )

        exists = await self.prediction_repo.prediction_exists(user_id, category, number)
        if exists:
            raise ConflictError(
                "This prediction already exists",
                details={"category": category, "number": number},
            )

        result = await self.prediction_repo.create_prediction(user_id, category, number)
        if not result:
            raise ValidationError("Failed to create prediction")

        # Mark user active
        await self.prediction_repo.mark_user_active(user_id)

        # Handle invite reward on first prediction
        if count == 0:
            await self._process_invite_reward(user_id)

        return result

    async def remove_prediction(self, prediction_id: int, user_id: int) -> bool:
        """Remove a prediction by ID."""
        return await self.prediction_repo.delete_prediction(prediction_id, user_id)

    async def get_user_predictions(self, user_id: int) -> PredictionCategoriesResponse:
        """Get all predictions for a user grouped by category."""
        categories_data = []

        for category, info in self.CATEGORY_INFO.items():
            predictions = await self.prediction_repo.get_predictions_by_category(
                user_id, category
            )
            count = len(predictions)
            last_update = await self.prediction_repo.get_last_update_time(
                user_id, category
            )

            category_data = CategoryPredictions(
                id=info["id"],
                title=info["title"],
                subtitle=info["subtitle"],
                count=count,
                max_count=self.MAX_PREDICTIONS_PER_CATEGORY,
                color=info["color"],
                icon=info["icon"],
                numbers=[p["number"] for p in predictions],
                prediction_ids=[p["id"] for p in predictions],
                update_time=last_update or "--:--",
            )
            categories_data.append(category_data)

        return PredictionCategoriesResponse(categories=categories_data)

    async def get_category_predictions(
        self, user_id: int, category: str
    ) -> CategoryPredictions:
        """Get predictions for a specific category."""
        try:
            category_enum = PredictionCategory(category)
            info = self.CATEGORY_INFO[category_enum]
        except ValueError:
            raise ValidationError(f"Invalid category: {category}")

        predictions = await self.prediction_repo.get_predictions_by_category(
            user_id, category
        )
        count = len(predictions)
        last_update = await self.prediction_repo.get_last_update_time(user_id, category)

        return CategoryPredictions(
            id=info["id"],
            title=info["title"],
            subtitle=info["subtitle"],
            count=count,
            max_count=self.MAX_PREDICTIONS_PER_CATEGORY,
            color=info["color"],
            icon=info["icon"],
            numbers=[p["number"] for p in predictions],
            prediction_ids=[p["id"] for p in predictions],
            update_time=last_update or "--:--",
        )

    async def clear_category_predictions(self, user_id: int, category: str) -> int:
        """Clear all predictions for a user in a category."""
        return await self.prediction_repo.clear_category_predictions(user_id, category)

    async def create_prediction(self, user_id: int, guess_number: str) -> dict:
        """
        Legacy: Create prediction for số đề.
        Checks for existing guess and handles invite rewards.
        """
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

        await self._process_invite_reward(user_id)

        return {
            "user_id": user_id,
            "guess_number": guess_number,
            "time_guess": current_time.strftime("%Y-%m-%d %H:%M:%S"),
        }

    async def create_loto_prediction(self, user_id: int, guess_number: str) -> dict:
        """Legacy: Create or update loto prediction."""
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
        """Legacy: Get today's prediction for user."""
        return await self.prediction_repo.get_today_guess(user_id)

    async def _process_invite_reward(self, user_id: int) -> None:
        """Process invite reward if applicable."""
        invite = await self.invite_repo.get_by_invited_user(user_id)

        if invite and not invite.get("rewarded"):
            inviter_id = invite["inviter_user_id"]

            if inviter_id != user_id:
                await self.user_repo.add_balance(inviter_id, 1000)
                await self.invite_repo.mark_rewarded(user_id)

                if self.telegram:
                    await self.telegram.send_message(
                        inviter_id,
                        "Bạn vừa nhận được <b>1,000 VNĐ</b> từ việc mời bạn bè tham gia bot và xác thực thành công!",
                    )
