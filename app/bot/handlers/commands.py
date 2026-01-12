"""
Command handlers for the Telegram bot.
NO CAPTCHA - Users are automatically verified on /start.
"""

import logging
from aiogram.types import Message
from aiogram.filters import CommandObject

from app.config import get_settings
from app.bot.keyboards import get_webapp_keyboard, get_results_keyboard
from app.bot.utils import get_xsmb_data

logger = logging.getLogger(__name__)


async def handle_start(message: Message, pool):
    """
    Handle /start command.
    NO CAPTCHA REQUIRED - User is automatically verified and registered.
    """
    user_id = message.from_user.id
    settings = get_settings()
    
    # Extract invite_id from deep link if present
    invite_id = user_id  # default to self
    if message.text and len(message.text.split()) > 1:
        try:
            invite_id = int(message.text.split()[1])
        except ValueError:
            invite_id = user_id

    async with pool.acquire() as conn:
        # 1. Create user if not exists
        await conn.execute(
            """
            INSERT INTO users (user_id, balance, wallet)
            VALUES ($1, $2, $3)
            ON CONFLICT (user_id) DO NOTHING
            """,
            user_id, 0, ""
        )

        # 2. Create verify record and AUTO-VERIFY (no captcha!)
        await conn.execute(
            """
            INSERT INTO verify (user_id, verified, pending_token)
            VALUES ($1, TRUE, NULL)
            ON CONFLICT (user_id) DO UPDATE SET verified = TRUE
            """,
            user_id
        )

        # 3. Record invite relationship
        if invite_id != user_id:
            await conn.execute(
                """
                INSERT INTO invites (invited_user_id, inviter_user_id)
                VALUES ($1, $2)
                ON CONFLICT (invited_user_id) DO NOTHING
                """,
                user_id, invite_id
            )

        # 4. Mark user active today
        await conn.execute(
            """
            INSERT INTO user_activity (user_id, active_date)
            VALUES ($1, (NOW() AT TIME ZONE 'Asia/Ho_Chi_Minh')::date)
            ON CONFLICT (user_id, active_date) DO NOTHING
            """,
            user_id
        )

    logger.info(f"User {user_id} started bot (auto-verified, invite_id={invite_id})")
    
    # Send welcome with WebApp button
    await message.answer(
        "Chao mung ban! Click vao nut ben duoi de tham gia du doan mien phi",
        reply_markup=get_webapp_keyboard(url=settings.webapp_url, text="Mo")
    )


async def handle_xsmb(message: Message, pool):
    """Handle /xsmb command - show lottery results."""
    user_id = message.from_user.id
    
    # Mark user active
    async with pool.acquire() as conn:
        await conn.execute(
            """
            INSERT INTO user_activity (user_id, active_date)
            VALUES ($1, (NOW() AT TIME ZONE 'Asia/Ho_Chi_Minh')::date)
            ON CONFLICT (user_id, active_date) DO NOTHING
            """,
            user_id
        )

    loading = await message.answer(text="Dang tai ket qua...")
    results, date = await get_xsmb_data()

    try:
        if results:
            await loading.edit_text(
                text=f"Ket qua XSMB ngay {date}",
                parse_mode="HTML",
                reply_markup=get_results_keyboard(results),
            )
            logger.info(f"Sent XSMB results to user {user_id}")
        else:
            await loading.edit_text("Khong the lay ket qua. Vui long thu lai sau.")
    except Exception as e:
        logger.error(f"Failed to send results to user {user_id}: {e}")
        await message.answer("Loi khi tai ket qua.")


async def handle_invite(message: Message, pool):
    """Handle /invite command - show invite link."""
    user_id = message.from_user.id
    settings = get_settings()
    
    # Mark user active
    async with pool.acquire() as conn:
        await conn.execute(
            """
            INSERT INTO user_activity (user_id, active_date)
            VALUES ($1, (NOW() AT TIME ZONE 'Asia/Ho_Chi_Minh')::date)
            ON CONFLICT (user_id, active_date) DO NOTHING
            """,
            user_id
        )
    
    invite_link = f"{settings.bot_link}?start={user_id}"
    await message.answer(
        f"Moi ban be cua ban tham gia va nhan thuong!\n\n"
        f"Link moi: {invite_link}",
        parse_mode="HTML"
    )
    logger.info(f"Sent invite link to user {user_id}")
