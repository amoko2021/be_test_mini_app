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
from app.services.lottery_service import LotteryService
from app.services.tournament_service import TournamentService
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
        PredictionCategory.TOURNAMENT: {
            "id": 5,
            "title": "Giải Đấu 1H",
            "subtitle": "Dự đoán miễn phí mỗi giờ",
            "color": "green",
            "icon": "emoji_events",
        },
    }

    def __init__(
        self,
        prediction_repo: PredictionRepository,
        invite_repo: InviteRepository,
        user_repo: UserRepository,
        telegram_service: Optional[TelegramService] = None,
        lottery_service: Optional[LotteryService] = None,
        tournament_service: Optional[TournamentService] = None,
    ):
        self.prediction_repo = prediction_repo
        self.invite_repo = invite_repo
        self.user_repo = user_repo
        self.telegram = telegram_service
        self.lottery = lottery_service
        self.tournament = tournament_service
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

        # Special handling for tournament
        if category_enum == PredictionCategory.TOURNAMENT:
            if not self.tournament:
                raise ValidationError("Tournament service not available")
            return await self.tournament.add_prediction(user_id, number)

        # Validate number format based on category
        if category_enum in [PredictionCategory.DB_2, PredictionCategory.LOTO_2]:
            if len(number) != 2 or not number.isdigit():
                raise ValidationError("Number must be 2 digits for this category")
        elif category_enum in [PredictionCategory.DB_3, PredictionCategory.LOTO_3]:
            if len(number) != 3 or not number.isdigit():
                raise ValidationError("Number must be 3 digits for this category")

        count = await self.prediction_repo.get_prediction_count(
            user_id, category, using_ticket=False
        )
        if count >= self.MAX_PREDICTIONS_PER_CATEGORY:
            raise ValidationError(
                f"Maximum {self.MAX_PREDICTIONS_PER_CATEGORY} predictions allowed for this category"
            )

        exists = await self.prediction_repo.prediction_exists(
            user_id, category, number, using_ticket=False
        )
        if exists:
            raise ConflictError(
                "This prediction already exists",
                details={"category": category, "number": number},
            )

        result = await self.prediction_repo.create_prediction(
            user_id, category, number, using_ticket=False
        )
        if not result:
            raise ValidationError("Failed to create prediction")

        # Mark user active
        await self.prediction_repo.mark_user_active(user_id)

        # Handle invite reward on first prediction
        if count == 0:
            await self._process_invite_reward(user_id)

        return result

    async def add_ticket_prediction(
        self, user_id: int, category: str, number: str
    ) -> dict:
        """
        Add a new paid prediction (using ticket) for a user in a category.
        Validates max count, duplicates, and ticket balance.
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

        count = await self.prediction_repo.get_prediction_count(
            user_id, category, using_ticket=True
        )
        if count >= self.MAX_PREDICTIONS_PER_CATEGORY:
            raise ValidationError(
                f"Maximum {self.MAX_PREDICTIONS_PER_CATEGORY} predictions allowed for this category"
            )

        exists = await self.prediction_repo.prediction_exists(
            user_id, category, number, using_ticket=True
        )
        if exists:
            raise ConflictError(
                "This prediction already exists",
                details={"category": category, "number": number},
            )

        # Check ticket balance
        user = await self.user_repo.get_by_id(user_id)
        if not user or user.get("ticket", 0) < 1:
            raise ValidationError("Insufficient tickets")

        # Deduct ticket
        await self.user_repo.add_ticket(user_id, -1)

        try:
            result = await self.prediction_repo.create_prediction(
                user_id, category, number, using_ticket=True
            )
            if not result:
                raise ValidationError("Failed to create prediction")
        except Exception:
            # Refund ticket on any error
            await self.user_repo.add_ticket(user_id, 1)
            raise

        # Mark user active
        await self.prediction_repo.mark_user_active(user_id)

        # Handle invite reward on first prediction
        if count == 0:
            await self._process_invite_reward(user_id)

        return result

    async def remove_prediction(self, prediction_id: int, user_id: int) -> bool:
        """Remove a prediction by ID."""
        return await self.prediction_repo.delete_prediction(prediction_id, user_id)

    async def get_user_predictions(
        self, user_id: int, using_ticket: Optional[bool] = None
    ) -> PredictionCategoriesResponse:
        """Get all predictions for a user grouped by category."""
        categories_data = []

        for category, info in self.CATEGORY_INFO.items():
            if category == PredictionCategory.TOURNAMENT:
                if not self.tournament:
                    continue
                tournament_data = await self.tournament.get_current_tournament(user_id)
                numbers = (
                    [tournament_data["my_prediction"]]
                    if tournament_data["my_prediction"]
                    else []
                )
                count = len(numbers)
                max_count = 1
                update_time = "--:--"  # Could be improved
                prediction_ids = (
                    [0] if numbers else []
                )  # Tournament doesn't have prediction_id in this context
            else:
                predictions = await self.prediction_repo.get_predictions_by_category(
                    user_id, category, using_ticket
                )
                count = len(predictions)
                max_count = self.MAX_PREDICTIONS_PER_CATEGORY
                last_update = await self.prediction_repo.get_last_update_time(
                    user_id, category, using_ticket
                )
                update_time = last_update or "--:--"
                numbers = [p["number"] for p in predictions]
                prediction_ids = [p["id"] for p in predictions]

            category_data = CategoryPredictions(
                id=info["id"],
                title=info["title"],
                subtitle=info["subtitle"],
                count=count,
                max_count=max_count,
                color=info["color"],
                icon=info["icon"],
                numbers=numbers,
                prediction_ids=prediction_ids,
                update_time=update_time,
            )
            categories_data.append(category_data)

        return PredictionCategoriesResponse(categories=categories_data)

    async def get_user_predictions_with_status(
        self, user_id: int, using_ticket: Optional[bool] = None
    ) -> PredictionCategoriesResponse:
        """Get all predictions for a user grouped by category with win status."""
        # Fetch XSMB results to check win status
        xsmb_results = {}
        if self.lottery:
            try:
                data = await self.lottery.fetch_xsmb_result()
                results = data.get("results", {})
                if results:
                    special_prize = results.get("ĐB", [""])[0]
                    if special_prize:
                        xsmb_results["db_2"] = special_prize[-2:]
                        xsmb_results["db_3"] = special_prize[-3:]

                        all_prizes = []
                        for prize_list in results.values():
                            all_prizes.extend(prize_list)
                        xsmb_results["loto_2"] = [p[-2:] for p in all_prizes]
                        xsmb_results["loto_3"] = [p[-3:] for p in all_prizes]
            except Exception:
                pass  # If fetching fails, continue without win status

        categories_data = []

        for category, info in self.CATEGORY_INFO.items():
            is_win = []
            if category == PredictionCategory.TOURNAMENT:
                if not self.tournament:
                    continue
                tournament_data = await self.tournament.get_current_tournament(user_id)
                numbers = (
                    [tournament_data["my_prediction"]]
                    if tournament_data["my_prediction"]
                    else []
                )
                count = len(numbers)
                max_count = 1
                update_time = "--:--"
                prediction_ids = [0] if numbers else []

                if numbers and tournament_data["result"]:
                    is_win = [numbers[0] == tournament_data["result"]]
            else:
                predictions = await self.prediction_repo.get_predictions_by_category(
                    user_id, category, using_ticket
                )
                count = len(predictions)
                max_count = self.MAX_PREDICTIONS_PER_CATEGORY
                last_update = await self.prediction_repo.get_last_update_time(
                    user_id, category, using_ticket
                )
                update_time = last_update or "--:--"
                numbers = [p["number"] for p in predictions]
                prediction_ids = [p["id"] for p in predictions]

                if xsmb_results:
                    for number in numbers:
                        won = False
                        if category == PredictionCategory.DB_2:
                            won = number == xsmb_results.get("db_2")
                        elif category == PredictionCategory.DB_3:
                            won = number == xsmb_results.get("db_3")
                        elif category == PredictionCategory.LOTO_2:
                            won = number in xsmb_results.get("loto_2", [])
                        elif category == PredictionCategory.LOTO_3:
                            won = number in xsmb_results.get("loto_3", [])
                        is_win.append(won)

            category_data = CategoryPredictions(
                id=info["id"],
                title=info["title"],
                subtitle=info["subtitle"],
                count=count,
                max_count=max_count,
                color=info["color"],
                icon=info["icon"],
                numbers=numbers,
                is_win=is_win,
                prediction_ids=prediction_ids,
                update_time=update_time,
            )
            categories_data.append(category_data)

        return PredictionCategoriesResponse(categories=categories_data)

    async def get_category_predictions(
        self, user_id: int, category: str, using_ticket: Optional[bool] = None
    ) -> CategoryPredictions:
        """Get predictions for a specific category."""
        try:
            category_enum = PredictionCategory(category)
            info = self.CATEGORY_INFO[category_enum]
        except ValueError:
            raise ValidationError(f"Invalid category: {category}")

        if category_enum == PredictionCategory.TOURNAMENT:
            if not self.tournament:
                raise ValidationError("Tournament service not available")
            tournament_data = await self.tournament.get_current_tournament(user_id)
            numbers = (
                [tournament_data["my_prediction"]]
                if tournament_data["my_prediction"]
                else []
            )
            count = len(numbers)
            max_count = 1
            update_time = "--:--"
            prediction_ids = [0] if numbers else []
        else:
            predictions = await self.prediction_repo.get_predictions_by_category(
                user_id, category, using_ticket
            )
            count = len(predictions)
            max_count = self.MAX_PREDICTIONS_PER_CATEGORY
            last_update = await self.prediction_repo.get_last_update_time(
                user_id, category, using_ticket
            )
            update_time = last_update or "--:--"
            numbers = [p["number"] for p in predictions]
            prediction_ids = [p["id"] for p in predictions]

        return CategoryPredictions(
            id=info["id"],
            title=info["title"],
            subtitle=info["subtitle"],
            count=count,
            max_count=max_count,
            color=info["color"],
            icon=info["icon"],
            numbers=numbers,
            prediction_ids=prediction_ids,
            update_time=update_time,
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

    async def get_total_predictions_today(self) -> int:
        """Get total number of predictions today across all categories."""
        return await self.prediction_repo.get_total_predictions_count()

    async def _process_invite_reward(self, user_id: int) -> None:
        """Process invite reward if applicable."""
        invite = await self.invite_repo.get_by_invited_user(user_id)

        if invite and not invite.get("rewarded"):
            inviter_id = invite["inviter_user_id"]

            if inviter_id != user_id:
                await self.user_repo.add_balance(inviter_id, 1000)
                await self.invite_repo.mark_rewarded(user_id)

                if self.telegram:
                    inviter = await self.user_repo.get_by_id(inviter_id)
                    lang = inviter.get("language") if inviter else "vi"
                    if lang != "vi":
                        msg = f"You have just received <b>1,000 d</b> for inviting {user_id} to join the bot and successfully verifying!"
                    else:
                        msg = f"Bạn vừa nhận được <b>1,000 VND</b> từ việc mời {user_id} tham gia bot và xác thực thành công!"
                    await self.telegram.send_message(inviter_id, msg)
