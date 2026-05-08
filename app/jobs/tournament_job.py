"""
Tournament background job to process results every hour.
"""

import asyncio
import logging

from app.repositories.tournament_repository import TournamentRepository
from app.repositories.user_repository import UserRepository
from app.services.tournament_service import TournamentService
from app.services.telegram_service import TelegramService
from app.core.database import Database, get_pool
from app.core.redis import RedisManager
import app.core.redis as redis_module
from app.config import get_settings


logger = logging.getLogger(__name__)


async def process_tournaments():
    """Process expired tournaments and reward winners."""
    settings = get_settings()

    # If run as standalone script, we need to initialize DB and Redis
    db_initialized = False
    redis_initialized = False

    pool = None
    try:
        pool = await get_pool()
    except RuntimeError:
        # DB not initialized, do it now
        db = Database(settings)
        await db.connect()
        pool = db.pool
        db_initialized = True

    try:
        await redis_module.get_redis()
    except RuntimeError:
        # Redis not initialized, do it now
        redis_module.redis_manager = RedisManager(settings)
        await redis_module.redis_manager.connect()
        redis_initialized = True

    logger.info("Starting tournament processing job...")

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
    finally:
        if db_initialized and pool:
            await pool.close()
        if redis_initialized and redis_module.redis_manager:
            await redis_module.redis_manager.disconnect()


if __name__ == "__main__":
    # For manual testing
    asyncio.run(process_tournaments())
