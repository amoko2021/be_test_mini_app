import uuid
from datetime import datetime, timedelta
from typing import Dict, Any, Optional
import httpx
import pytz

from app.repositories.prediction_repository import PredictionRepository
from app.repositories.user_repository import UserRepository
from app.repositories.transaction_repository import TransactionRepository
from app.schemas.prediction import PredictionCategory
from app.services.telegram_service import TelegramService
from app.config import Settings


class LotteryService:
    XSMB_API_URL = "https://api-xsmb-today.onrender.com/api/v1"

    def __init__(
        self,
        prediction_repo: PredictionRepository,
        user_repo: UserRepository,
        transaction_repo: TransactionRepository,
        settings: Settings,
        telegram_service: Optional[TelegramService] = None,
    ):
        self.prediction_repo = prediction_repo
        self.user_repo = user_repo
        self.transaction_repo = transaction_repo
        self.settings = settings
        self.telegram = telegram_service
        self.tz = pytz.timezone("Asia/Ho_Chi_Minh")

    async def fetch_xsmb_result(self) -> Dict[str, Any]:
        async with httpx.AsyncClient() as client:
            response = await client.get(self.XSMB_API_URL)
            response.raise_for_status()
            return response.json()

    async def process_daily_results(self):
        # 1. Fetch results
        try:
            data = await self.fetch_xsmb_result()
        except Exception as e:
            print(f"Error fetching XSMB results: {e}")
            return

        # Validate date (ensure it's today's result)
        # Prompt says "14-1-2026". Python's %-m removes zero padding on Linux.
        # Let's be careful with date parsing.
        # The API returns "time": "14-1-2026".

        api_time = data.get("time")
        if not api_time:
            api_time = datetime.now(self.tz).strftime("%d-%-m-%Y")

        results = data.get("results", {})
        if not results:
            print("No results found in API response")
            return

        # 2. Parse winning numbers
        special_prize = results.get("ĐB", [""])[0]
        if not special_prize:
            print("No special prize found")
            return

        db_2_result = special_prize[-2:]
        db_3_result = special_prize[-3:]

        # Flatten all numbers for Loto check
        all_prizes = []
        for prize_list in results.values():
            all_prizes.extend(prize_list)

        loto_2_results = [p[-2:] for p in all_prizes]
        loto_3_results = [p[-3:] for p in all_prizes]

        # 3. Get all predictions
        # Calculate window based on draw date (19h previous day to 18h draw date)
        try:
            # Parse api_time (e.g., "14-1-2026")
            draw_date = datetime.strptime(api_time, "%d-%m-%Y")
            # Localize to VN time
            draw_date = self.tz.localize(draw_date)
        except Exception:
            # Fallback to current time if parsing fails
            draw_date = datetime.now(self.tz)

        start = (draw_date - timedelta(days=1)).replace(
            hour=19, minute=0, second=0, microsecond=0
        )
        end = draw_date.replace(hour=18, minute=0, second=0, microsecond=0)

        predictions = await self.prediction_repo.get_predictions_for_window(start, end)

        # Group by user
        user_rewards: Dict[int, float] = {}
        user_coin_rewards: Dict[int, float] = {}
        all_users = set()
        total_joins = len(predictions)
        total_free_reward = 0.0
        total_ticket_reward = 0.0
        free_winners = set()
        ticket_winners = set()

        for pred in predictions:
            user_id = pred["user_id"]
            all_users.add(user_id)
            category = pred["category"]
            number = pred["number"]
            using_ticket = pred.get("using_ticket", False)
            reward = 0

            if category == PredictionCategory.DB_2:
                if number == db_2_result:
                    reward = 2000000 if using_ticket else 10000

            elif category == PredictionCategory.DB_3:
                if number == db_3_result:
                    reward = 12000000 if using_ticket else 50000

            elif category == PredictionCategory.LOTO_2:
                # Count occurrences (nháy)
                count = loto_2_results.count(number)
                if using_ticket:
                    reward = count * 78000
                else:
                    reward = count * 3000

            elif category == PredictionCategory.LOTO_3:
                # Count occurrences
                count = loto_3_results.count(number)
                if using_ticket:
                    reward = count * 500000
                else:
                    reward = count * 10000

            if reward > 0:
                if using_ticket:
                    user_rewards[user_id] = user_rewards.get(user_id, 0) + reward
                    total_ticket_reward += reward
                    ticket_winners.add(user_id)
                else:
                    user_coin_rewards[user_id] = (
                        user_coin_rewards.get(user_id, 0) + reward
                    )
                    total_free_reward += reward
                    free_winners.add(user_id)

        # 4. Distribute rewards
        # 4.1 Distribute balance rewards (tickets)
        for user_id, total_reward in user_rewards.items():
            if total_reward > 0:
                await self._award_user(user_id, total_reward, api_time, is_coin=False)

        # 4.2 Distribute coin rewards (free)
        for user_id, total_reward in user_coin_rewards.items():
            if total_reward > 0:
                await self._award_user(user_id, total_reward, api_time, is_coin=True)

        # 4.3 Notify non-winners
        winners = set(user_rewards.keys()) | set(user_coin_rewards.keys())
        non_winners = all_users - winners
        for user_id in non_winners:
            await self._notify_loss(user_id, api_time)

        # 5. Send summary to sub-channel
        print(
            f"self.telegram: {self.telegram}, self.settings.channel_id: {self.settings.channel_id}"
        )
        if self.telegram and self.settings.channel_id:
            summary_msg = (
                f"📊 <b>Tổng kết XSMB ngày ({api_time})</b>\n\n"
                f"👥 Tổng lượt tham gia: {total_joins}\n\n"
                f"🆓 <b>Miễn phí:</b>\n"
                f"💰 Tổng thưởng: {total_free_reward:,.0f} Coins\n"
                f"🏆 Người trúng: {', '.join(map(str, free_winners)) if free_winners else 'Không có'}\n\n"
                f"🎟 <b>Vé:</b>\n"
                f"💰 Tổng thưởng: {total_ticket_reward:,.0f} VND\n"
                f"🏆 Người trúng: {', '.join(map(str, ticket_winners)) if ticket_winners else 'Không có'}"
            )
            try:
                await self.telegram.send_message(
                    chat_id=self.settings.channel_id,
                    text=summary_msg,
                )
            except Exception as e:
                print(f"Failed to send daily summary: {e}")
        else:
            print(
                "Telegram service or channel ID not configured, skipping summary message."
            )

    async def _award_user(
        self, user_id: int, amount: float, date_str: str, is_coin: bool = False
    ):
        # Add balance or coins
        if is_coin:
            await self.user_repo.add_coins(user_id, amount)
        else:
            await self.user_repo.add_balance(user_id, amount)

        # Log transaction
        trans_id = f"XSMB_{date_str}_{user_id}_{uuid.uuid4().hex[:8]}"
        await self.transaction_repo.upsert(
            trans_id=trans_id,
            user_id=user_id,
            amount=amount,
            amount_usd=0,  # Assuming VND only
            status=1,  # Success
            trans_type="lottery_reward_coin" if is_coin else "lottery_reward",
        )

        # Notify user via Telegram
        if self.telegram:
            # Notify user
            user = await self.user_repo.get_by_id(user_id)
            lang = user.get("language") if user else "vi"
            currency = "Coins" if is_coin else "VND"
            if lang != "vi":
                msg = (
                    f"🎉 Congratulations! You won the XSMB lottery on {date_str}.\n"
                    f"💰 Prize amount: {amount:,.0f} {currency}"
                )
            else:
                msg = (
                    f"🎉 Chúc mừng! Bạn đã trúng thưởng XSMB ngày {date_str}.\n"
                    f"💰 Số tiền thưởng: {amount:,.0f} {currency}"
                )
            try:
                await self.telegram.send_message(user_id, msg)
            except Exception as e:
                print(f"Failed to send telegram message to {user_id}: {e}")

            # Notify sub-channel for large wins
            if amount > 10000:
                try:
                    admin_msg = (
                        f"🎰 <b>Lottery Win Alert</b>\n"
                        f"User: {user_id}\n"
                        f"Amount: {amount:,.0f} {currency}\n"
                        f"Date: {date_str}\n"
                        f"Trans ID: {trans_id}"
                    )
                    await self.telegram.send_message(
                        chat_id=self.settings.channel_id,
                        text=admin_msg,
                    )
                except Exception as e:
                    print(f"Failed to send admin notification: {e}")

            # Notify sub-channel for large wins
            # if amount > 10000:
            #     try:
            #         admin_msg = (
            #             f"🎰 <b>Lottery Win Alert</b>\n"
            #             f"User: {user_id}\n"
            #             f"Amount: {amount:,.0f}\n"
            #             f"Date: {date_str}\n"
            #             f"Trans ID: {trans_id}"
            #         )
            #         await self.telegram.send_message(
            #             chat_id=self.settings.channel_id,
            #             text=admin_msg,
            #         )
            #     except Exception as e:
            #         print(f"Failed to send admin notification: {e}")

    async def _notify_loss(self, user_id: int, date_str: str):
        """Notify user that they didn't win."""
        if self.telegram:
            user = await self.user_repo.get_by_id(user_id)
            lang = user.get("language") if user else "vi"
            if lang != "vi":
                msg = f"😔 Unfortunately, you didn't win the XSMB lottery on {date_str}. Better luck next time!"
            else:
                msg = f"😔 Rất tiếc, bạn không trúng thưởng XSMB ngày {date_str}. Chúc bạn may mắn lần sau!"
            try:
                await self.telegram.send_message(user_id, msg)
            except Exception as e:
                print(f"Failed to send loss notification to {user_id}: {e}")
