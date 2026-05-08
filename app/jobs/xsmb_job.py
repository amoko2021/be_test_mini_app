import asyncio
import logging
from app.core.database import Database, get_pool
from app.core.redis import RedisManager
import app.core.redis as redis_module
from app.repositories.prediction_repository import PredictionRepository
from app.repositories.user_repository import UserRepository
from app.repositories.transaction_repository import TransactionRepository
from app.services.lottery_service import LotteryService
from app.services.telegram_service import TelegramService
from app.config import get_settings


logger = logging.getLogger(__name__)


async def run_lottery_check():
    """
    Job to check lottery results and award users.
    """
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

    logger.info("Starting XSMB lottery check job...")
    try:
        # Initialize repositories
        pred_repo = PredictionRepository(pool)
        user_repo = UserRepository(pool)
        trans_repo = TransactionRepository(pool)

        # Initialize Telegram Service
        telegram_service = TelegramService(settings)

        # Initialize Lottery Service
        service = LotteryService(
            pred_repo,
            user_repo,
            trans_repo,
            settings,
            telegram_service,
        )

        # Run check
        await service.process_daily_results()
        logger.info("XSMB lottery check job completed.")

    except Exception as e:
        logger.error(f"Error running lottery check job: {e}", exc_info=True)
    finally:
        if db_initialized and pool:
            await pool.close()
        if redis_initialized and redis_module.redis_manager:
            await redis_module.redis_manager.disconnect()


if __name__ == "__main__":
    # For manual testing
    asyncio.run(run_lottery_check())
