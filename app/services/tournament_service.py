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

    REWARDS = {
        "db_2": 10000.0,
        "db_3": 100000.0,
        "loto_2": 3000.0,
        "loto_3": 30000.0,
    }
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

            # Ensure a tournament exists for the current hour
            # This handles cases where no one accessed the tournament early in the hour
            await self.get_current_tournament()

            to_process = await self.tournament_repo.get_tournaments_to_process(now)
            logger.info(f"Found {len(to_process)} tournaments to process")
            processed_ids = []

            for tournament in to_process:
                tournament_id = tournament["id"]
                try:
                    logger.info(
                        f"--- Starting processing for tournament {tournament_id} (status: {tournament.get('status')}) ---"
                    )

                    # If tournament was stuck in processing, use existing result if available
                    full_result = tournament.get("full_result")
                    if (
                        full_result
                        and isinstance(full_result, dict)
                        and "ĐB" in full_result
                    ):
                        logger.info(
                            f"Using existing results for stuck tournament {tournament_id}"
                        )
                    else:
                        # Generate full XSMB-like results
                        full_result = self._generate_xsmb_results()
                        logger.info(
                            f"Generated random results for tournament {tournament_id}: {full_result}"
                        )

                        logger.info(
                            f"Saving results to database and setting status to 'processing' for tournament {tournament_id}"
                        )
                        await self.tournament_repo.set_tournament_processing(
                            tournament_id, full_result
                        )

                    # Extract winning numbers for each category
                    special_prize = full_result["ĐB"][0]
                    res_db_2 = special_prize[-2:]
                    res_db_3 = special_prize[-3:]

                    # Flatten all prizes for Loto check
                    all_prizes = []
                    for prize_list in full_result.values():
                        all_prizes.extend(prize_list)

                    loto_2_results = [p[-2:] for p in all_prizes]
                    loto_3_results = [p[-3:] for p in all_prizes]

                    # Use G1 for Loto primary results (for display/storage)
                    res_loto_2 = full_result["G1"][0][-2:]
                    res_loto_3 = full_result["G1"][0][-3:]

                    logger.info(f"Winning numbers for tournament {tournament_id}:")
                    logger.info(f"  - DB 2: {res_db_2}")
                    logger.info(f"  - DB 3: {res_db_3}")
                    logger.info(f"  - Loto 2 (Primary): {res_loto_2}")
                    logger.info(f"  - Loto 3 (Primary): {res_loto_3}")

                    # Reward winners for each category
                    user_total_rewards = {}
                    # Winners for DB
                    for cat, res in [("db_2", res_db_2), ("db_3", res_db_3)]:
                        winners = await self.tournament_repo.get_winners_by_category(
                            tournament_id, cat, res
                        )
                        reward_amount = self.REWARDS.get(cat, 0)
                        logger.info(
                            f"Found {len(winners)} winners for category {cat} with result {res}"
                        )
                        for winner_id in winners:
                            logger.info(
                                f"Rewarding user {winner_id} with {reward_amount} coins for category {cat}"
                            )
                            await self.user_repo.add_coins(winner_id, reward_amount)
                            user_total_rewards[winner_id] = (
                                user_total_rewards.get(winner_id, 0) + reward_amount
                            )

                    # Winners for Loto (Check all prizes and support "nháy")
                    for cat, results_list in [
                        ("loto_2", loto_2_results),
                        ("loto_3", loto_3_results),
                    ]:
                        # Get all participants who made a prediction in this category
                        participants_data = await self.tournament_repo.fetch_all(
                            """
                            SELECT DISTINCT user_id, number
                            FROM predictions
                            WHERE tournament_id = $1 AND category = $2 AND using_ticket = FALSE
                            """,
                            tournament_id,
                            cat,
                        )

                        reward_per_hit = self.REWARDS.get(cat, 0)
                        for p in participants_data:
                            user_id = p["user_id"]
                            number = p["number"]
                            count = results_list.count(number)
                            if count > 0:
                                reward = count * reward_per_hit
                                logger.info(
                                    f"Rewarding user {user_id} with {reward} coins for category {cat} (number {number}, {count} hits)"
                                )
                                await self.user_repo.add_coins(user_id, reward)
                                user_total_rewards[user_id] = (
                                    user_total_rewards.get(user_id, 0) + reward
                                )

                    # Notify all participants
                    participants = await self.tournament_repo.get_participants(
                        tournament_id
                    )
                    logger.info(
                        f"Notifying {len(participants)} participants for tournament {tournament_id}"
                    )
                    for user_id in participants:
                        total_reward = user_total_rewards.get(user_id, 0)
                        await self._notify_result(
                            user_id,
                            total_reward > 0,
                            full_result,
                            total_reward,
                            tournament_id,
                        )

                    # Close tournament with all results
                    logger.info(f"Closing tournament {tournament_id} and saving final results")
                    await self.tournament_repo.close_tournament(
                        tournament_id,
                        res_db_2,
                        res_loto_2,
                        res_db_3,
                        res_loto_3,
                        full_result,
                    )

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

                    logger.info(f"Successfully closed tournament {tournament_id}")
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
        self,
        user_id: int,
        is_win: bool,
        full_result: Dict[str, Any],
        reward_amount: float = 0,
        tournament_id: Optional[int] = None,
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
                        f"🎉 <b>Tournament Win! (ID: {tournament_id})</b>\n\n"
                        f"Congratulations! You won the hourly tournament.\n"
                        f"💰 Reward: {reward_amount:,.0f} Coins\n"
                        f"🏆 Special Prize: {special_prize}"
                    )
                else:
                    msg = (
                        f"🎉 <b>Trúng Thưởng Giải Đấu! (ID: {tournament_id})</b>\n\n"
                        f"Chúc mừng! Bạn đã trúng thưởng giải đấu hàng giờ.\n"
                        f"💰 Phần thưởng: {reward_amount:,.0f} Coins\n"
                        f"🏆 Giải Đặc Biệt: {special_prize}"
                    )
            else:
                if lang != "vi":
                    msg = (
                        f"🕒 <b>Tournament Results (ID: {tournament_id})</b>\n\n"
                        f"The hourly tournament has ended.\n"
                        f"🏆 Special Prize: {special_prize}\n"
                        f"Better luck next time!"
                    )
                else:
                    msg = (
                        f"🕒 <b>Kết Quả Giải Đấu (ID: {tournament_id})</b>\n\n"
                        f"Giải đấu hàng giờ đã kết thúc.\n"
                        f"🏆 Giải Đặc Biệt: {special_prize}\n"
                        f"Chúc bạn may mắn lần sau!"
                    )

            await self.telegram.send_message(chat_id=user_id, text=msg)
        except Exception as e:
            # Log error but don't stop processing
            logger.error(f"Failed to send tournament notification to {user_id}: {e}")

    async def get_user_history(self, user_id: int) -> List[Dict[str, Any]]:
        """Get tournament history for a user."""
        history = await self.tournament_repo.get_user_history(user_id)
        result = []
        for item in history:
            category = item.get("category")
            guess_number = item.get("guess_number")
            full_result = item.get("full_result")

            is_win = False
            winning_number = None
            reward_coins = 0

            if category and guess_number and full_result:
                reward_per_hit = self.REWARDS.get(category, 0)
                if category == "db_2":
                    winning_number = full_result.get("ĐB", [""])[0][-2:]
                    is_win = guess_number == winning_number
                    reward_coins = reward_per_hit if is_win else 0
                elif category == "db_3":
                    winning_number = full_result.get("ĐB", [""])[0][-3:]
                    is_win = guess_number == winning_number
                    reward_coins = reward_per_hit if is_win else 0
                elif category == "loto_2":
                    all_prizes = []
                    for prize_list in full_result.values():
                        all_prizes.extend(prize_list)
                    loto_2_results = [p[-2:] for p in all_prizes]
                    count = loto_2_results.count(guess_number)
                    is_win = count > 0
                    reward_coins = count * reward_per_hit
                    winning_number = full_result.get("G1", [""])[0][-2:]
                elif category == "loto_3":
                    all_prizes = []
                    for prize_list in full_result.values():
                        all_prizes.extend(prize_list)
                    loto_3_results = [p[-3:] for p in all_prizes]
                    count = loto_3_results.count(guess_number)
                    is_win = count > 0
                    reward_coins = count * reward_per_hit
                    winning_number = full_result.get("G1", [""])[0][-3:]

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
                    "reward_coins": reward_coins,
                }
            )
        return result
