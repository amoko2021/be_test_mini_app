"""
Tournament service for tournament business logic.
"""

import random
from datetime import datetime, timedelta
from typing import Optional, List, Dict, Any
import pytz

from app.repositories.tournament_repository import TournamentRepository
from app.repositories.user_repository import UserRepository
from app.core.exceptions import ValidationError


class TournamentService:
    """Service for tournament operations."""

    REWARD_COINS = 100.0  # Default reward for winning a tournament

    def __init__(
        self,
        tournament_repo: TournamentRepository,
        user_repo: UserRepository,
    ):
        self.tournament_repo = tournament_repo
        self.user_repo = user_repo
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

        my_prediction = None
        if user_id:
            prediction = await self.tournament_repo.get_user_prediction(
                tournament["id"], user_id
            )
            if prediction:
                my_prediction = prediction["guess_number"]

        total_predictions = await self.tournament_repo.get_total_predictions(
            tournament["id"]
        )

        # Check if we are in the "show result" phase (last 15 minutes)
        is_result_phase = now.minute >= 45

        # If it's the result phase but the tournament is still open,
        # it means the job hasn't run yet or we're just about to.
        # We'll return the status as is, but the API can use this info.

        return {
            "id": tournament["id"],
            "start_time": tournament["start_time"],
            "end_time": tournament["end_time"],
            "status": tournament["status"],
            "result": tournament["result"],
            "my_prediction": my_prediction,
            "total_predictions": total_predictions,
            "is_result_phase": is_result_phase,
            "minutes_remaining": 45 - now.minute if now.minute < 45 else 0,
        }

    async def add_prediction(self, user_id: int, guess_number: str) -> Dict[str, Any]:
        """Add a user's prediction for the current tournament."""
        now = datetime.now(self.tz)
        if now.minute >= 45:
            raise ValidationError(
                "Predictions are only allowed during the first 45 minutes of the hour"
            )

        # Validate guess number (e.g., 0-99)
        if not guess_number.isdigit() or not (0 <= int(guess_number) <= 99):
            raise ValidationError("Guess number must be between 00 and 99")

        # Ensure it's 2 digits
        guess_number = guess_number.zfill(2)

        tournament_data = await self.get_current_tournament()
        tournament_id = tournament_data["id"]

        result = await self.tournament_repo.add_prediction(
            tournament_id, user_id, guess_number
        )
        return result

    async def process_expired_tournaments(self) -> List[int]:
        """Process all tournaments that have passed their prediction phase."""
        now = datetime.now(self.tz)
        to_process = await self.tournament_repo.get_tournaments_to_process(now)
        processed_ids = []

        for tournament in to_process:
            tournament_id = tournament["id"]
            await self.tournament_repo.set_tournament_processing(tournament_id)

            # Pick random winning numbers for all 4 categories
            res_db_2 = str(random.randint(0, 99)).zfill(2)
            res_loto_2 = str(random.randint(0, 99)).zfill(2)
            res_db_3 = str(random.randint(0, 999)).zfill(3)
            res_loto_3 = str(random.randint(0, 999)).zfill(3)

            # Reward winners for each category
            categories = {
                "db_2": res_db_2,
                "loto_2": res_loto_2,
                "db_3": res_db_3,
                "loto_3": res_loto_3,
            }

            for category, result in categories.items():
                winners = await self.tournament_repo.get_winners_by_category(
                    tournament_id, category, result
                )
                for winner_id in winners:
                    await self.user_repo.add_coins(winner_id, self.REWARD_COINS)

            # Close tournament with all results
            await self.tournament_repo.close_tournament(
                tournament_id, res_db_2, res_loto_2, res_db_3, res_loto_3
            )
            processed_ids.append(tournament_id)

        # Ensure a new tournament is created for the current hour
        await self.get_current_tournament()

        return processed_ids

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
