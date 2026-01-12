"""
Text handlers for the Telegram bot.
"""

import logging
from aiogram.types import Message
from aiogram.fsm.context import FSMContext

from app.bot.keyboards import (
    get_change_wallet_keyboard,
    get_webapp_keyboard,
    get_settings_keyboard,
    get_results_keyboard
)
from app.bot.utils import is_guess_time_over, get_xsmb_data
from app.bot.states.states import GuessState

logger = logging.getLogger(__name__)


async def handle_text_xsmb_hom_nay(message: Message, pool):
    """Show XSMB results."""
    user_id = message.from_user.id
    
    # Mark active
    async with pool.acquire() as conn:
        await conn.execute(
            "INSERT INTO user_activity (user_id, active_date) VALUES ($1, (NOW() AT TIME ZONE 'Asia/Ho_Chi_Minh')::date) ON CONFLICT DO NOTHING",
            user_id
        )

    loading = await message.answer("Dang tai ket qua...")
    results, date = await get_xsmb_data()

    try:
        if results:
            await loading.edit_text(
                f"Ket qua XSMB ngay {date}",
                parse_mode="HTML",
                reply_markup=get_results_keyboard(results)
            )
        else:
            await loading.edit_text("Chua co ket qua hoac loi ket noi.")
    except Exception as e:
        logger.error(f"Error showing results: {e}")
        await message.answer("Loi hien thi ket qua.")


async def handle_text_account(message: Message, pool):
    """Show account info."""
    user_id = message.from_user.id
    
    async with pool.acquire() as conn:
        user = await conn.fetchrow(
            "SELECT balance, wallet, join_at FROM users WHERE user_id = $1",
            user_id
        )
        
        # Mark active
        await conn.execute(
            "INSERT INTO user_activity (user_id, active_date) VALUES ($1, (NOW() AT TIME ZONE 'Asia/Ho_Chi_Minh')::date) ON CONFLICT DO NOTHING",
            user_id
        )

    if not user:
        await message.answer("Tai khoan khong ton tai. Vui long go /start")
        return

    balance = user['balance']
    wallet = user['wallet'] or "Chua cap nhat"
    join_date = user['join_at'].strftime("%Y-%m-%d")

    response = (
        f"👤 Tai khoan: {user_id}\n"
        f"💰 So du: {balance:,.0f} VND\n"
        f"💳 Vi: {wallet}\n"
        f"📅 Tham gia: {join_date}"
    )

    await message.answer(
        response, 
        reply_markup=get_change_wallet_keyboard()
    )


async def handle_text_guess_number(message: Message, state: FSMContext, pool):
    """Start guessing process."""
    user_id = message.from_user.id
    
    # Mark active
    async with pool.acquire() as conn:
        await conn.execute(
            "INSERT INTO user_activity (user_id, active_date) VALUES ($1, (NOW() AT TIME ZONE 'Asia/Ho_Chi_Minh')::date) ON CONFLICT DO NOTHING",
            user_id
        )
        
        # Check verified - always true now but kept for logic consistency
        # Check today guess
        today_guess = await conn.fetchrow(
            """
            SELECT guess_number FROM minigame 
            WHERE user_id = $1 
            AND (time_guess AT TIME ZONE 'Asia/Ho_Chi_Minh')::date = (NOW() AT TIME ZONE 'Asia/Ho_Chi_Minh')::date
            """,
            user_id
        )

    if today_guess:
        await message.answer(f"Ban da du doan so {today_guess['guess_number']} roi!")
        return

    if is_guess_time_over():
        await message.answer("Da het gio du doan (18:00)!")
        return

    await state.set_state(GuessState.choosing)
    await state.update_data(page=0, selected=None)

    # Use WebApp for better UX
    from app.config import get_settings
    settings = get_settings()
    
    await message.answer(
        "Vui long su dung WebApp de chon so du doan:",
        reply_markup=get_webapp_keyboard(url=settings.webapp_url, text="Du doan ngay")
    )


async def handle_text_settings(message: Message):
    """Show settings menu."""
    user_id = message.from_user.id
    await message.answer(
        "Cai dat:",
        reply_markup=get_settings_keyboard(user_id)
    )
