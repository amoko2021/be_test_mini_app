"""
Prediction service for minigame business logic.
"""

from datetime import datetime
from typing import Optional, Dict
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
        Add a new free prediction (Hourly Tournament).
        """
        try:
            category_enum = PredictionCategory(category)
        except ValueError:
            raise ValidationError(f"Invalid category: {category}")

        # Get current tournament
        if not self.tournament:
            raise ValidationError("Tournament service not available")

        tournament_data = await self.tournament.get_current_tournament(user_id)
        if (
            tournament_data.get("is_result_phase")
            or tournament_data.get("status") != "open"
        ):
            raise ValidationError("Current tournament is closed for predictions")

        tournament_id = tournament_data["id"]

        # Validate number format based on category
        if category_enum in [PredictionCategory.DB_2, PredictionCategory.LOTO_2]:
            if len(number) != 2 or not number.isdigit():
                raise ValidationError("Number must be 2 digits for this category")
        elif category_enum in [PredictionCategory.DB_3, PredictionCategory.LOTO_3]:
            if len(number) != 3 or not number.isdigit():
                raise ValidationError("Number must be 3 digits for this category")

        count = await self.prediction_repo.get_prediction_count(
            user_id, category, using_ticket=False, tournament_id=tournament_id
        )
        if count >= self.MAX_PREDICTIONS_PER_CATEGORY:
            raise ValidationError(
                f"Maximum {self.MAX_PREDICTIONS_PER_CATEGORY} predictions allowed for this category"
            )

        exists = await self.prediction_repo.prediction_exists(
            user_id, category, number, using_ticket=False, tournament_id=tournament_id
        )
        if exists:
            raise ConflictError(
                "This prediction already exists",
                details={"category": category, "number": number},
            )

        result = await self.prediction_repo.create_prediction(
            user_id, category, number, using_ticket=False, tournament_id=tournament_id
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
        Add a new paid prediction (Daily XSMB).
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
            user_id, category, using_ticket=True, tournament_id=None
        )
        if count >= self.MAX_PREDICTIONS_PER_CATEGORY:
            raise ValidationError(
                f"Maximum {self.MAX_PREDICTIONS_PER_CATEGORY} predictions allowed for this category"
            )

        exists = await self.prediction_repo.prediction_exists(
            user_id, category, number, using_ticket=True, tournament_id=None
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
                user_id, category, number, using_ticket=True, tournament_id=None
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

        # Get current tournament for free predictions
        tournament_id = None
        if self.tournament and (using_ticket is False or using_ticket is None):
            tournament_data = await self.tournament.get_current_tournament(user_id)
            tournament_id = tournament_data["id"]

        for category, info in self.CATEGORY_INFO.items():
            # Fetch predictions
            # If using_ticket is None, we need to fetch both hourly (free) and daily (ticket)

            predictions = []

            # Fetch free (hourly) predictions if applicable
            if using_ticket is False or using_ticket is None:
                free_preds = await self.prediction_repo.get_predictions_by_category(
                    user_id, category, using_ticket=False, tournament_id=tournament_id
                )
                predictions.extend(free_preds)

            # Fetch ticket (daily) predictions if applicable
            if using_ticket is True or using_ticket is None:
                ticket_preds = await self.prediction_repo.get_predictions_by_category(
                    user_id, category, using_ticket=True, tournament_id=None
                )
                predictions.extend(ticket_preds)

            count = len(predictions)
            last_update = await self.prediction_repo.get_last_update_time(
                user_id, category, using_ticket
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

    async def get_user_predictions_with_status(
        self, user_id: int, using_ticket: Optional[bool] = None
    ) -> PredictionCategoriesResponse:
        """Get all predictions for a user grouped by category with win status."""
        # Fetch XSMB results to check win status for ticket predictions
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

        # Get current tournament for free predictions
        tournament_data = None
        if self.tournament and (using_ticket is False or using_ticket is None):
            tournament_data = await self.tournament.get_current_tournament(user_id)

        categories_data = []

        for category, info in self.CATEGORY_INFO.items():
            # Fetch predictions
            predictions = []

            # Fetch free (hourly) predictions
            if using_ticket is False or using_ticket is None:
                free_preds = await self.prediction_repo.get_predictions_by_category(
                    user_id,
                    category,
                    using_ticket=False,
                    tournament_id=tournament_data["id"] if tournament_data else None,
                )
                predictions.extend(free_preds)

            # Fetch ticket (daily) predictions
            if using_ticket is True or using_ticket is None:
                ticket_preds = await self.prediction_repo.get_predictions_by_category(
                    user_id, category, using_ticket=True, tournament_id=None
                )
                predictions.extend(ticket_preds)

            # Calculate is_win array
            is_win = []
            for p in predictions:
                won = False
                if p["using_ticket"]:
                    # Check against XSMB results
                    if xsmb_results:
                        if category == PredictionCategory.DB_2:
                            won = p["number"] == xsmb_results.get("db_2")
                        elif category == PredictionCategory.DB_3:
                            won = p["number"] == xsmb_results.get("db_3")
                        elif category == PredictionCategory.LOTO_2:
                            won = p["number"] in xsmb_results.get("loto_2", [])
                        elif category == PredictionCategory.LOTO_3:
                            won = p["number"] in xsmb_results.get("loto_3", [])
                else:
                    # Check against tournament results
                    if tournament_data and tournament_data.get("status") == "closed":
                        full_result = tournament_data.get("full_result")
                        if full_result:
                            if category == PredictionCategory.DB_2:
                                winning_number = full_result.get("ĐB", [""])[0][-2:]
                                won = p["number"] == winning_number
                            elif category == PredictionCategory.DB_3:
                                winning_number = full_result.get("ĐB", [""])[0][-3:]
                                won = p["number"] == winning_number
                            elif category == PredictionCategory.LOTO_2:
                                all_prizes = []
                                for prize_list in full_result.values():
                                    all_prizes.extend(prize_list)
                                loto_2_results = [pr[-2:] for pr in all_prizes]
                                won = p["number"] in loto_2_results
                            elif category == PredictionCategory.LOTO_3:
                                all_prizes = []
                                for prize_list in full_result.values():
                                    all_prizes.extend(prize_list)
                                loto_3_results = [pr[-3:] for pr in all_prizes]
                                won = p["number"] in loto_3_results
                        else:
                            # Fallback to legacy columns if full_result is missing
                            res_key = f"result_{category}"
                            won = p["number"] == tournament_data.get(res_key)
                is_win.append(won)

            last_update = await self.prediction_repo.get_last_update_time(
                user_id, category, using_ticket
            )

            category_data = CategoryPredictions(
                id=info["id"],
                title=info["title"],
                subtitle=info["subtitle"],
                count=len(predictions),
                max_count=self.MAX_PREDICTIONS_PER_CATEGORY,
                color=info["color"],
                icon=info["icon"],
                numbers=[p["number"] for p in predictions],
                is_win=is_win,
                prediction_ids=[p["id"] for p in predictions],
                update_time=last_update or "--:--",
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

        # Get current tournament for free predictions
        tournament_id = None
        if self.tournament and (using_ticket is False or using_ticket is None):
            tournament_data = await self.tournament.get_current_tournament(user_id)
            tournament_id = tournament_data["id"]

        # Fetch predictions
        predictions = []

        # Fetch free (hourly) predictions
        if using_ticket is False or using_ticket is None:
            free_preds = await self.prediction_repo.get_predictions_by_category(
                user_id, category, using_ticket=False, tournament_id=tournament_id
            )
            predictions.extend(free_preds)

        # Fetch ticket (daily) predictions
        if using_ticket is True or using_ticket is None:
            ticket_preds = await self.prediction_repo.get_predictions_by_category(
                user_id, category, using_ticket=True, tournament_id=None
            )
            predictions.extend(ticket_preds)

        last_update = await self.prediction_repo.get_last_update_time(
            user_id, category, using_ticket
        )

        return CategoryPredictions(
            id=info["id"],
            title=info["title"],
            subtitle=info["subtitle"],
            count=len(predictions),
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

    async def get_total_predictions_today(self) -> Dict[str, int]:
        """Get total number of predictions today across all categories, separated by type."""
        return await self.prediction_repo.get_total_predictions_counts()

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
