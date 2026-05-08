"""
Tournament service for tournament business logic.
"""

import random
import json
import logging
from datetime import datetime, timedelta
from typing import Optional, List, Dict, Any
import pytz

from app.repositories.tournament_repository import TournamentRepository
from app.repositories.user_repository import UserRepository
from app.core.exceptions import ValidationError
from app.core.redis import get_redis
from app.services.telegram_service import TelegramService
from app.config import Settings


logger = logging.getLogger(__name__)


class TournamentService:
    """Service for tournament operations."""

    REWARD_COINS = 100.0  # Default reward for winning a tournament
    LOCK_KEY = "tournament_processing_lock"
    CHANNEL_NAME = "tournament_updates"

    def __init__(
        self,
        tournament_repo: TournamentRepository,
        user_repo: UserRepository,
        telegram_service: Optional[TelegramService] = None,
        settings: Optional[Settings] = None,
    ):
        self.tournament_repo = tournament_repo
        self.user_repo = user_repo
        self.telegram = telegram_service
        self.settings = settings
        self.tz = pytz.timezone("Asia/Ho_Chi_Minh")

    async def get_current_tournament(
        self, user_id: Optional[int] = None
    ) -> Dict[str, Any]:
        """Get the currently open tournament and user's prediction if provided."""
        now = datetime.now(self.tz)
        # A tournament starts at the beginning of the hour
        start_time = now.replace(minute=0, second=0, microsecond=0)
        end_time = start_time + timedelta(hours=1)

        # Try to find the tournament for the current hour
        tournament = await self.tournament_repo.get_tournament_by_start_time(start_time)

        # If no tournament exists for this hour, create one
        if not tournament:
            tournament = await self.tournament_repo.create_tournament(
                start_time, end_time
            )

        total_predictions = await self.tournament_repo.get_total_predictions(
            tournament["id"]
        )

        # Check if we are in the "show result" phase (last 15 minutes)
        is_result_phase = now.minute >= 45

        return {
            "id": tournament["id"],
            "start_time": tournament["start_time"],
            "end_time": tournament["end_time"],
            "status": tournament["status"],
            "full_result": tournament.get("full_result"),
            "total_predictions": total_predictions,
            "is_result_phase": is_result_phase,
            "minutes_remaining": 45 - now.minute if now.minute < 45 else 0,
        }

    def _generate_xsmb_results(self) -> Dict[str, Any]:
        """Generate a full set of 27 XSMB-like numbers."""
        return {
            "ĐB": [str(random.randint(0, 99999)).zfill(5)],
            "G1": [str(random.randint(0, 99999)).zfill(5)],
            "G2": [str(random.randint(0, 99999)).zfill(5) for _ in range(2)],
            "G3": [str(random.randint(0, 99999)).zfill(5) for _ in range(6)],
            "G4": [str(random.randint(0, 9999)).zfill(4) for _ in range(4)],
            "G5": [str(random.randint(0, 9999)).zfill(4) for _ in range(6)],
            "G6": [str(random.randint(0, 999)).zfill(3) for _ in range(3)],
            "G7": [str(random.randint(0, 99)).zfill(2) for _ in range(4)],
        }

    async def process_expired_tournaments(self) -> List[int]:
        """Process all tournaments that have passed their prediction phase."""
        # Use Redis lock to ensure only one instance processes tournaments
        redis_client = await get_redis()
        lock = redis_client.lock(self.LOCK_KEY, timeout=300)  # 5 minute timeout

        if not await lock.acquire(blocking=False):
            logger.info("Tournament processing already in progress, skipping...")
            return []

        try:
            now = datetime.now(self.tz)
            logger.info(f"Processing tournaments at {now}")
            to_process = await self.tournament_repo.get_tournaments_to_process(now)
            logger.info(f"Found {len(to_process)} tournaments to process")
            processed_ids = []

            for tournament in to_process:
                tournament_id = tournament["id"]
                try:
                    # Generate full XSMB-like results
                    full_result = self._generate_xsmb_results()

                    logger.info(
                        f"Processing tournament {tournament_id} (start: {tournament['start_time']})"
                    )
                    await self.tournament_repo.set_tournament_processing(
                        tournament_id, full_result
                    )

                    # Extract winning numbers for each category
                    special_prize = full_result["ĐB"][0]
                    res_db_2 = special_prize[-2:]
                    res_db_3 = special_prize[-3:]

                    # Use G1 for Loto primary results
                    res_loto_2 = full_result["G1"][0][-2:]
                    res_loto_3 = full_result["G1"][0][-3:]

                    # Reward winners for each category
                    all_winners = set()
                    # Winners for DB
                    for cat, res in [("db_2", res_db_2), ("db_3", res_db_3)]:
                        winners = await self.tournament_repo.get_winners_by_category(
                            tournament_id, cat, res
                        )
                        for winner_id in winners:
                            await self.user_repo.add_coins(winner_id, self.REWARD_COINS)
                            all_winners.add(winner_id)

                    # Winners for Loto
                    for cat, res in [("loto_2", res_loto_2), ("loto_3", res_loto_3)]:
                        winners = await self.tournament_repo.get_winners_by_category(
                            tournament_id, cat, res
                        )
                        for winner_id in winners:
                            await self.user_repo.add_coins(winner_id, self.REWARD_COINS)
                            all_winners.add(winner_id)

                    # Notify all participants
                    participants = await self.tournament_repo.get_participants(
                        tournament_id
                    )
                    for user_id in participants:
                        is_win = user_id in all_winners
                        await self._notify_result(user_id, is_win, full_result)

                    # Close tournament with all results
                    await self.tournament_repo.close_tournament(
                        tournament_id,
                        res_db_2,
                        res_loto_2,
                        res_db_3,
                        res_loto_3,
                        full_result,
                    )
                    logger.info(f"Successfully closed tournament {tournament_id}")

                    # Publish update to Redis Pub/Sub for WebSockets
                    update_data = {
                        "type": "tournament_closed",
                        "tournament_id": tournament_id,
                        "results": {
                            "db_2": res_db_2,
                            "db_3": res_db_3,
                            "loto_2": res_loto_2,
                            "loto_3": res_loto_3,
                        },
                        "full_result": full_result,
                    }
                    await redis_client.publish(
                        self.CHANNEL_NAME, json.dumps(update_data)
                    )

                    processed_ids.append(tournament_id)
                except Exception as e:
                    logger.error(f"Error processing tournament {tournament_id}: {e}")
                    # Try to reset status to open if it failed during processing
                    try:
                        await self.tournament_repo.execute(
                            "UPDATE tournaments SET status = 'open' WHERE id = $1",
                            tournament_id,
                        )
                    except:
                        pass

            # Ensure a new tournament is created for the current hour
            await self.get_current_tournament()

            return processed_ids
        finally:
            await lock.release()

    async def _notify_result(
        self, user_id: int, is_win: bool, full_result: Dict[str, Any]
    ) -> None:
        """Notify user of tournament result via Telegram."""
        if not self.telegram:
            return

        try:
            user = await self.user_repo.get_by_id(user_id)
            lang = user.get("language") if user else "vi"

            special_prize = full_result["ĐB"][0]

            if is_win:
                if lang != "vi":
                    msg = (
                        f"🎉 <b>Tournament Win!</b>\n\n"
                        f"Congratulations! You won the hourly tournament.\n"
                        f"💰 Reward: {self.REWARD_COINS:,.0f} Coins\n"
                        f"🏆 Special Prize: {special_prize}"
                    )
                else:
                    msg = (
                        f"🎉 <b>Trúng Thưởng Giải Đấu!</b>\n\n"
                        f"Chúc mừng! Bạn đã trúng thưởng giải đấu hàng giờ.\n"
                        f"💰 Phần thưởng: {self.REWARD_COINS:,.0f} Coins\n"
                        f"🏆 Giải Đặc Biệt: {special_prize}"
                    )
            else:
                if lang != "vi":
                    msg = (
                        f"🕒 <b>Tournament Results</b>\n\n"
                        f"The hourly tournament has ended.\n"
                        f"🏆 Special Prize: {special_prize}\n"
                        f"Better luck next time!"
                    )
                else:
                    msg = (
                        f"🕒 <b>Kết Quả Giải Đấu</b>\n\n"
                        f"Giải đấu hàng giờ đã kết thúc.\n"
                        f"🏆 Giải Đặc Biệt: {special_prize}\n"
                        f"Chúc bạn may mắn lần sau!"
                    )

            await self.telegram.send_message(chat_id=user_id, text=msg)
        except Exception as e:
            # Log error but don't stop processing
            print(f"Failed to send tournament notification to {user_id}: {e}")

    async def get_user_history(self, user_id: int) -> List[Dict[str, Any]]:
        """Get tournament history for a user."""
        history = await self.tournament_repo.get_user_history(user_id)
        result = []
        for item in history:
            category = item.get("category")
            guess_number = item.get("guess_number")

            res_key = f"result_{category}" if category else None
            winning_number = item.get(res_key) if res_key else None

            is_win = (
                guess_number == winning_number
                if guess_number and winning_number
                else False
            )

            result.append(
                {
                    "id": item["id"],
                    "start_time": item["start_time"],
                    "end_time": item["end_time"],
                    "category": category,
                    "result": winning_number,
                    "status": item["status"],
                    "guess_number": guess_number,
                    "is_win": is_win,
                    "reward_coins": self.REWARD_COINS if is_win else 0,
                }
            )
        return result
