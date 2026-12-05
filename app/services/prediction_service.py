"""
Prediction service for minigame business logic.
"""

from datetime import datetime
from typing import Optional, Dict, Any
import pytz

from app.repositories.prediction_repository import PredictionRepository
from app.repositories.invite_repository import InviteRepository
from app.repositories.user_repository import UserRepository
from app.services.telegram_service import TelegramService
from app.services.lottery_service import LotteryService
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
    ):
        self.prediction_repo = prediction_repo
        self.invite_repo = invite_repo
        self.user_repo = user_repo
        self.telegram = telegram_service
        self.lottery = lottery_service
        self.tz = pytz.timezone("Asia/Ho_Chi_Minh")

    def _is_cutoff_closed(self) -> bool:
        """Check if daily predictions are closed (18:00 - 18:59 VN time)."""
        now = datetime.now(self.tz)
        return now.hour == 18

    async def add_prediction(self, user_id: int, category: str, number: str) -> dict:
        """
        Add a new daily XSMB prediction.
        """
        if self._is_cutoff_closed():
            raise ValidationError(
                "Đã hết thời gian dự đoán cho kỳ quay hôm nay (đóng lúc 18:00). Vui lòng quay lại sau 19:00!"
            )

        try:
            category_enum = PredictionCategory(category)
        except ValueError:
            raise ValidationError(f"Danh mục không hợp lệ: {category}")

        # Validate number format based on category
        if category_enum in [PredictionCategory.DB_2, PredictionCategory.LOTO_2]:
            if len(number) != 2 or not number.isdigit():
                raise ValidationError("Số dự đoán phải có 2 chữ số cho danh mục này")
        elif category_enum in [PredictionCategory.DB_3, PredictionCategory.LOTO_3]:
            if len(number) != 3 or not number.isdigit():
                raise ValidationError("Số dự đoán phải có 3 chữ số cho danh mục này")

        count = await self.prediction_repo.get_prediction_count(
            user_id, category, using_ticket=False, tournament_id=None
        )
        if count >= self.MAX_PREDICTIONS_PER_CATEGORY:
            raise ValidationError(
                f"Tối đa {self.MAX_PREDICTIONS_PER_CATEGORY} lượt dự đoán cho mỗi danh mục"
            )

        exists = await self.prediction_repo.prediction_exists(
            user_id, category, number, using_ticket=False, tournament_id=None
        )
        if exists:
            raise ConflictError(
                "Số này đã được dự đoán trước đó",
                details={"category": category, "number": number},
            )

        consumed = await self.user_repo.consume_ticket(user_id)
        if not consumed:
            raise ValidationError(
                "Bạn đã hết lượt dự đoán. Vui lòng xem quảng cáo để nhận thêm lượt!"
            )

        result = await self.prediction_repo.create_prediction(
            user_id, category, number, using_ticket=False, tournament_id=None
        )
        if not result:
            await self.user_repo.add_ticket(user_id, 1)
            raise ValidationError("Không thể tạo dự đoán")

        # Mark user active
        await self.prediction_repo.mark_user_active(user_id)

        # Handle invite reward on first prediction
        if count == 0:
            await self._process_invite_reward(user_id)

        return result

    async def remove_prediction(self, prediction_id: int, user_id: int) -> bool:
        """Remove a prediction by ID."""
        if self._is_cutoff_closed():
            raise ValidationError(
                "Đã hết thời gian chỉnh sửa dự đoán cho kỳ quay hôm nay (đóng lúc 18:00)."
            )
        return await self.prediction_repo.delete_prediction(prediction_id, user_id)

    async def get_user_predictions(
        self, user_id: int, using_ticket: Optional[bool] = None
    ) -> PredictionCategoriesResponse:
        """Get all daily XSMB predictions for a user grouped by category."""
        xsmb_results = await self._get_xsmb_results_for_status()

        categories_data = []

        for category, info in self.CATEGORY_INFO.items():
            predictions = await self.prediction_repo.get_predictions_by_category(
                user_id, category, using_ticket=False, tournament_id=None
            )

            is_win = self._calculate_is_win(predictions, category, xsmb_results)

            count = len(predictions)
            last_update = await self.prediction_repo.get_last_update_time(
                user_id, category, using_ticket=False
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
                is_win=is_win,
                prediction_ids=[p["id"] for p in predictions],
                update_time=last_update or "--:--",
            )
            categories_data.append(category_data)

        return PredictionCategoriesResponse(categories=categories_data)

    async def get_user_predictions_with_status(
        self, user_id: int, using_ticket: Optional[bool] = None
    ) -> PredictionCategoriesResponse:
        """Get all daily predictions for a user grouped by category with win status."""
        return await self.get_user_predictions(user_id, using_ticket)

    async def _get_xsmb_results_for_status(self) -> Dict[str, Any]:
        """Fetch and parse today's XSMB results for win status checking."""
        xsmb_results = {}
        now = datetime.now(self.tz)
        if now.hour >= 19:
            return xsmb_results

        if self.lottery:
            try:
                data = await self.lottery.fetch_xsmb_result()
                api_time = data.get("time")
                if api_time:
                    result_date = datetime.strptime(api_time, "%d-%m-%Y").date()
                    if result_date != now.date():
                        return xsmb_results
                elif not (now.hour == 18 and now.minute >= 45):
                    return xsmb_results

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
        return xsmb_results

    def _calculate_is_win(
        self,
        predictions: list,
        category: str,
        xsmb_results: Dict[str, Any],
    ) -> list[bool]:
        """Calculate win status for a list of daily XSMB predictions."""
        is_win = []
        for p in predictions:
            won = False
            if xsmb_results:
                if category == PredictionCategory.DB_2:
                    won = p["number"] == xsmb_results.get("db_2")
                elif category == PredictionCategory.DB_3:
                    won = p["number"] == xsmb_results.get("db_3")
                elif category == PredictionCategory.LOTO_2:
                    won = p["number"] in xsmb_results.get("loto_2", [])
                elif category == PredictionCategory.LOTO_3:
                    won = p["number"] in xsmb_results.get("loto_3", [])
            is_win.append(won)
        return is_win

    async def get_category_predictions(
        self, user_id: int, category: str, using_ticket: Optional[bool] = None
    ) -> CategoryPredictions:
        """Get daily predictions for a specific category."""
        try:
            category_enum = PredictionCategory(category)
            info = self.CATEGORY_INFO[category_enum]
        except ValueError:
            raise ValidationError(f"Danh mục không hợp lệ: {category}")

        xsmb_results = await self._get_xsmb_results_for_status()

        predictions = await self.prediction_repo.get_predictions_by_category(
            user_id, category, using_ticket=False, tournament_id=None
        )

        is_win = self._calculate_is_win(predictions, category, xsmb_results)

        last_update = await self.prediction_repo.get_last_update_time(
            user_id, category, using_ticket=False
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
            is_win=is_win,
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
