"""
FastAPI application entry point.
Unified backend with:
- FastAPI REST API
- Telegram Bot (webhook mode)
- APScheduler for CRON jobs (XSMB at 18:45)
"""

import asyncio
import logging
from contextlib import asynccontextmanager
from typing import AsyncGenerator

from fastapi import FastAPI, Request
from fastapi.responses import JSONResponse

from aiogram import Bot, Dispatcher
from aiogram.client.default import DefaultBotProperties
from aiogram.enums import ParseMode
from aiogram.filters import CommandStart, Command
from aiogram.types import Update
from aiogram.enums import ChatType
from aiogram import F

from apscheduler.schedulers.asyncio import AsyncIOScheduler
from zoneinfo import ZoneInfo

from app.config import get_settings
from app.core.database import Database, db
from app.core.middleware import setup_cors, setup_exception_handlers
import app.core.database as database_module

from app.bot.handlers.commands import handle_start, handle_xsmb, handle_invite
from app.jobs.xsmb_job import check_xsmb_result_job
from app.bot.handlers.callbacks import (
    check_channel,
    check_join_bonus,
    change_wallet,
    change_page,
    pick_number,
    confirm_guess,
    withdraw_money,
    admin_withdraw_confirm,
    admin_withdraw_decline,
    settings_callback,
    language_callback,
    receive_decline_reason,
    receive_wallet,
)
from app.bot.handlers.texts import (
    handle_text_xsmb_hom_nay,
    handle_text_account,
    handle_text_guess_number,
    handle_text_settings,
)
from app.bot.handlers.admin import (
    handle_admin_manager,
    callback_admin_stats,
    callback_send_message_to_user,
    callback_admin_send_broadcast,
    callback_admin_check_user_info,
    callback_admin_add_balance_to_user,
    callback_admin_send_channel_join_message,
    receive_broadcast_message,
    receive_user_id_for_message,
    send_message_to_user,
    receive_user_id_to_check_info,
    receive_id_to_add_balance,
    receive_amount_to_add,
)
from app.bot.states.states import ChangeWalletState, GuessState
from app.bot.states.admin_states import (
    SendMessageState,
    SendMessageToUserState,
    SendIdToCheckInfo,
    SendAmountToAdd,
    DeclineWithdrawState,
)

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s | %(levelname)s | %(name)s | %(message)s",
)
logger = logging.getLogger(__name__)

VN_TZ = ZoneInfo("Asia/Ho_Chi_Minh")


# Global bot and dispatcher
bot: Bot = None
dp: Dispatcher = None
scheduler: AsyncIOScheduler = None


def setup_bot_handlers(dp: Dispatcher, pool):
    """Register all bot handlers."""

    # --- Commands ---
    @dp.message(CommandStart(), F.chat.type == ChatType.PRIVATE)
    async def start_handler(message):
        await handle_start(message, pool)

    @dp.message(Command("xsmb"))
    async def xsmb_handler(message):
        await handle_xsmb(message, pool)

    @dp.message(Command("invite"), F.chat.type == ChatType.PRIVATE)
    async def invite_handler(message):
        await handle_invite(message, pool)

    @dp.message(Command("admin"), F.chat.type == ChatType.PRIVATE)
    async def admin_handler(message):
        await handle_admin_manager(message)

    # --- Text Handlers ---
    @dp.message(F.text == "Xo so hom nay", F.chat.type == ChatType.PRIVATE)
    async def text_xsmb_handler(message):
        await handle_text_xsmb_hom_nay(message, pool)

    @dp.message(F.text == "Tai khoan", F.chat.type == ChatType.PRIVATE)
    async def account_handler(message):
        await handle_text_account(message, pool)

    @dp.message(F.text == "Du doan XSMB", F.chat.type == ChatType.PRIVATE)
    async def guess_handler(message, state):
        await handle_text_guess_number(message, state, pool)

    @dp.message(F.text == "Moi ban be nhan thuong", F.chat.type == ChatType.PRIVATE)
    async def text_invite_handler(message):
        await handle_invite(message, pool)

    @dp.message(F.text == "Cai dat", F.chat.type == ChatType.PRIVATE)
    async def settings_handler(message):
        await handle_text_settings(message)

    # --- Callback Handlers ---
    @dp.callback_query(F.data.startswith("check_channel:"))
    async def check_channel_handler(callback):
        await check_channel(callback, pool)

    @dp.callback_query(F.data == "check_join_bonus")
    async def bonus_handler(callback):
        await check_join_bonus(callback, pool)

    @dp.callback_query(F.data == "change_wallet")
    async def change_wallet_handler(callback, state):
        await change_wallet(callback, state)

    @dp.callback_query(F.data.startswith("guess_page_"))
    async def page_handler(callback, state):
        await change_page(callback, state)

    @dp.callback_query(F.data.startswith("guess_pick_"))
    async def pick_handler(callback, state):
        await pick_number(callback, state)

    @dp.callback_query(F.data == "guess_confirm")
    async def confirm_guess_handler(callback, state):
        await confirm_guess(callback, state, pool)

    @dp.callback_query(F.data == "withdraw")
    async def withdraw_handler(callback, state):
        await withdraw_money(callback, state)

    @dp.callback_query(F.data.startswith("admin_withdraw_confirm_to_"))
    async def admin_confirm_handler(callback):
        await admin_withdraw_confirm(callback, pool)

    @dp.callback_query(F.data.startswith("admin_withdraw_decline_"))
    async def admin_decline_handler(callback, state):
        await admin_withdraw_decline(callback, state)

    @dp.callback_query(F.data == "settings_language")
    async def settings_cb_handler(callback):
        await settings_callback(callback)

    @dp.callback_query(F.data.startswith("lang_"))
    async def lang_handler(callback):
        await language_callback(callback, pool)

    # --- Admin Callbacks ---
    @dp.callback_query(F.data == "admin_user_statistics")
    async def stats_handler(callback):
        await callback_admin_stats(callback, pool)

    @dp.callback_query(F.data == "admin_send_message_to_user")
    async def msg_user_cb(callback, state):
        await callback_send_message_to_user(callback, state)

    @dp.callback_query(F.data == "admin_broadcast_message")
    async def broadcast_cb(callback, state):
        await callback_admin_send_broadcast(callback, state)

    @dp.callback_query(F.data == "admin_check_user_info")
    async def check_info_cb(callback, state):
        await callback_admin_check_user_info(callback, state)

    @dp.callback_query(F.data == "admin_add_balance_to_user")
    async def add_balance_cb(callback, state):
        await callback_admin_add_balance_to_user(callback, state)

    @dp.callback_query(F.data == "admin_send_channel_join_message")
    async def join_msg_cb(callback):
        await callback_admin_send_channel_join_message(callback, pool)

    # --- Input Handlers ---
    @dp.message(ChangeWalletState.waiting_for_wallet)
    async def wallet_input(message, state):
        await receive_wallet(message, state, pool)

    @dp.message(DeclineWithdrawState.waiting_for_reason)
    async def decline_reason_input(message, state):
        await receive_decline_reason(message, state, pool)

    @dp.message(SendMessageState.message)
    async def broadcast_input(message, state):
        await receive_broadcast_message(message, state, pool)

    @dp.message(SendMessageToUserState.user_id)
    async def msg_user_id_input(message, state):
        await receive_user_id_for_message(message, state)

    @dp.message(SendMessageToUserState.message)
    async def msg_content_input(message, state):
        await send_message_to_user(message, state)

    @dp.message(SendIdToCheckInfo.user_id)
    async def check_id_input(message, state):
        await receive_user_id_to_check_info(message, state, pool)

    @dp.message(SendAmountToAdd.user_id)
    async def add_balance_id_input(message, state):
        await receive_id_to_add_balance(message, state)

    @dp.message(SendAmountToAdd.amount)
    async def add_balance_amount_input(message, state):
        await receive_amount_to_add(message, state, pool)


async def run_scheduled_job():
    """Wrapper for scheduled XSMB job."""
    try:
        pool = database_module.db.pool
        await check_xsmb_result_job(pool)
    except Exception as e:
        logger.error(f"Scheduled job failed: {e}")


@asynccontextmanager
async def lifespan(app: FastAPI) -> AsyncGenerator[None, None]:
    """Application lifespan manager for startup and shutdown events."""
    global bot, dp, scheduler

    settings = get_settings()

    # 1. Initialize database connection
    database_module.db = Database(settings)
    await database_module.db.connect()
    app.state.db = database_module.db
    app.state.pool = database_module.db.pool
    app.state.settings = settings

    logger.info("Database connected")

    # 2. Initialize Telegram bot
    bot = Bot(
        token=settings.bot_token,
        default=DefaultBotProperties(parse_mode=ParseMode.HTML),
    )
    dp = Dispatcher()

    # Register handlers
    setup_bot_handlers(dp, database_module.db.pool)

    # Set webhook if domain is configured
    if settings.webhook_url:
        await bot.delete_webhook(drop_pending_updates=True)
        await bot.set_webhook(
            url=settings.webhook_url,
            secret_token=settings.webhook_secret,
        )
        logger.info(f"Webhook set to {settings.webhook_url}")

    app.state.bot = bot
    app.state.dp = dp

    # 3. Initialize scheduler
    scheduler = AsyncIOScheduler(timezone=VN_TZ)
    scheduler.add_job(
        run_scheduled_job,
        trigger="cron",
        hour=18,
        minute=45,
        id="xsmb_job",
    )
    scheduler.start()
    logger.info("Scheduler started - XSMB job at 18:45 VN time")

    yield

    # Shutdown
    logger.info("Shutting down...")

    if scheduler:
        scheduler.shutdown()

    if bot:
        await bot.delete_webhook()
        await bot.session.close()

    if database_module.db:
        await database_module.db.disconnect()


def create_app() -> FastAPI:
    """Create and configure the FastAPI application."""
    settings = get_settings()

    app = FastAPI(
        title="Telegram Mini App API - Unified Backend",
        description="Backend API with Telegram Bot, Mini App support, and scheduled jobs.",
        version="3.0.0",
        docs_url="/docs" if settings.debug else None,
        redoc_url="/redoc" if settings.debug else None,
        lifespan=lifespan,
    )

    # Setup middleware
    setup_cors(app)
    setup_exception_handlers(app)

    # Add security scheme to OpenAPI schema
    original_openapi = app.openapi

    def custom_openapi():
        if app.openapi_schema:
            return app.openapi_schema
        openapi_schema = original_openapi()
        openapi_schema["components"]["securitySchemes"] = {
            "TelegramAuth": {
                "type": "apiKey",
                "in": "header",
                "name": "Authorization",
                "description": 'Telegram WebApp auth. Format: "tma <initData>"',
            }
        }
        app.openapi_schema = openapi_schema
        return app.openapi_schema

    app.openapi = custom_openapi

    # Health check endpoint
    @app.get("/health")
    async def health_check():
        return {"ok": True, "status": "healthy", "version": "3.0.0"}

    # Telegram webhook endpoint
    @app.post(settings.webhook_path)
    async def telegram_webhook(request: Request):
        """Handle incoming Telegram updates via webhook."""
        # Verify secret token
        secret = request.headers.get("X-Telegram-Bot-Api-Secret-Token")
        if secret != settings.webhook_secret:
            return JSONResponse({"error": "Unauthorized"}, status_code=401)

        try:
            data = await request.json()
            update = Update(**data)
            await dp.feed_update(bot, update)
            return JSONResponse({"ok": True})
        except Exception as e:
            logger.error(f"Webhook error: {e}")
            return JSONResponse({"ok": True})  # Always return 200 to Telegram

    # Include API routers
    from app.api.router import api_router

    app.include_router(api_router)

    return app


# Lazy app creation
_app = None


def get_app() -> FastAPI:
    """Get or create the FastAPI application instance."""
    global _app
    if _app is None:
        _app = create_app()
    return _app


# Module-level app for uvicorn
app = None


def __getattr__(name: str):
    """Lazy module attribute access for 'app'."""
    if name == "app":
        return get_app()
    raise AttributeError(f"module {__name__!r} has no attribute {name!r}")


if __name__ == "__main__":
    import uvicorn

    settings = get_settings()
    uvicorn.run(
        "app.main:get_app",
        host=settings.host,
        port=settings.port,
        reload=settings.debug,
        factory=True,
    )
