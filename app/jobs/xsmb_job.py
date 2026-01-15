import asyncio
from app.core.database import get_pool
from app.repositories.prediction_repository import PredictionRepository
from app.repositories.user_repository import UserRepository
from app.repositories.transaction_repository import TransactionRepository
from app.services.lottery_service import LotteryService
from app.services.telegram_service import TelegramService
from app.config import get_settings


async def run_lottery_check():
    """
    Job to check lottery results and award users.
    """
    print("Starting XSMB lottery check job...")
    try:
        # Get database pool
        # Note: This relies on the global db being initialized in main.py
        pool = await get_pool()

        # Initialize repositories
        pred_repo = PredictionRepository(pool)
        user_repo = UserRepository(pool)
        trans_repo = TransactionRepository(pool)

        # Initialize Telegram Service
        settings = get_settings()
        telegram_service = TelegramService(settings.bot_token)

        # Initialize Lottery Service
        service = LotteryService(pred_repo, user_repo, trans_repo, telegram_service)

        # Run check
        await service.process_daily_results()
        print("XSMB lottery check job completed.")

    except Exception as e:
        print(f"Error running lottery check job: {e}")
