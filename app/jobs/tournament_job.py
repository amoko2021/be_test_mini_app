"""
Tournament background job to process results every hour.
"""

import asyncio
import logging

from app.repositories.tournament_repository import TournamentRepository
from app.repositories.user_repository import UserRepository
from app.services.tournament_service import TournamentService
from app.services.telegram_service import TelegramService
from app.core.database import get_pool
from app.config import get_settings


logger = logging.getLogger(__name__)


async def process_tournaments():
    """Process expired tournaments and reward winners."""
    logger.info("Starting tournament processing job...")
    pool = await get_pool()
    if not pool:
        logger.error("Failed to get database pool for tournament job")
        return

    settings = get_settings()
    telegram_service = TelegramService(settings)

    tournament_repo = TournamentRepository(pool)
    user_repo = UserRepository(pool)
    tournament_service = TournamentService(
        tournament_repo, user_repo, telegram_service, settings
    )

    try:
        processed_ids = await tournament_service.process_expired_tournaments()
        if processed_ids:
            logger.info(f"Processed tournaments: {processed_ids}")
        else:
            logger.info("No tournaments to process")
    except Exception as e:
        logger.error(f"Error processing tournaments: {e}", exc_info=True)


if __name__ == "__main__":
    # For manual testing
    asyncio.run(process_tournaments())
