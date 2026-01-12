"""
Callback handlers for the Telegram bot.
"""

import logging
from datetime import datetime, timezone

from aiogram.types import CallbackQuery
from aiogram.fsm.context import FSMContext
from aiogram.exceptions import TelegramBadRequest
from asyncpg.exceptions import UniqueViolationError

from app.config import get_settings
from app.bot.keyboards import (
    get_reply_keyboard,
    get_guess_number_keyboard,
    get_amount_withdraw_keyboard,
    get_settings_keyboard,
    get_language_keyboard,
    get_webapp_keyboard,
    get_admin_confirm_pay_keyboard
)
from app.bot.utils import (
    is_guess_time_over, 
    validate_wallet_input, 
    parse_withdraw_callback
)
from app.bot.states.states import ChangeWalletState, AmountState, GuessState
from app.bot.states.admin_states import DeclineWithdrawState

logger = logging.getLogger(__name__)


async def check_channel(callback: CallbackQuery, pool):
    """Check if user joined channel."""
    user_id = callback.from_user.id
    settings = get_settings()
    bot = callback.bot

    try:
        member = await bot.get_chat_member(chat_id=settings.channel_id, user_id=user_id)
        if member.status in ["member", "administrator", "creator"]:
            # Auto-add user logic is handled in /start, but good to ensure
            async with pool.acquire() as conn:
                await conn.execute(
                    "INSERT INTO users (user_id, balance, wallet) VALUES ($1, 0, '') ON CONFLICT (user_id) DO NOTHING",
                    user_id
                )
            
            await callback.answer("Ban da tham gia channel!")
            await callback.message.delete()
            await callback.message.answer(
                "Chao mung ban quay lai!", reply_markup=get_reply_keyboard()
            )
        else:
            await callback.answer("Ban chua tham gia channel!", show_alert=True)
    except Exception as e:
        logger.error(f"Error checking channel: {e}")
        await callback.answer("Loi kiem tra channel.", show_alert=True)


async def check_join_bonus(callback: CallbackQuery, pool):
    """Check channel join for bonus."""
    user_id = callback.from_user.id
    settings = get_settings()
    bot = callback.bot

    try:
        member = await bot.get_chat_member(chat_id=settings.channel_id, user_id=user_id)
        if member.status in ["member", "administrator", "creator"]:
            async with pool.acquire() as conn:
                # Add 5000 bonus
                await conn.execute(
                    "UPDATE users SET balance = balance + 5000 WHERE user_id = $1",
                    user_id
                )
            
            await callback.answer("Da nhan 5,000 VND thuong!", show_alert=True)
            await callback.message.delete()
        else:
            await callback.answer("Ban chua tham gia channel!", show_alert=True)
    except Exception as e:
        logger.error(f"Error checking bonus: {e}")
        await callback.answer("Loi kiem tra.", show_alert=True)


async def change_wallet(callback: CallbackQuery, state: FSMContext):
    """Initiate wallet change."""
    await callback.answer()
    await callback.message.answer("Nhap thong tin vi (Ten - STK - Ngan hang):")
    await state.set_state(ChangeWalletState.waiting_for_wallet)


async def receive_wallet(message, state: FSMContext, pool):
    """Process wallet input."""
    wallet_info = message.text.strip()
    user_id = message.from_user.id

    if not await validate_wallet_input(wallet_info):
        await message.answer("Dinh dang sai. Vui long nhap lai: Ten - STK - Ngan hang")
        return

    async with pool.acquire() as conn:
        await conn.execute(
            "UPDATE users SET wallet = $1 WHERE user_id = $2",
            wallet_info, user_id
        )

    await message.answer("Cap nhat vi thanh cong!")
    await state.clear()


async def change_page(callback: CallbackQuery, state: FSMContext):
    """Change pagination page."""
    try:
        page = int(callback.data.split("_")[-1])
        data = await state.get_data()
        
        if data.get("page") == page:
            await callback.answer()
            return

        await state.update_data(page=page)
        await callback.message.edit_reply_markup(
            reply_markup=get_guess_number_keyboard(page=page, selected=data.get("selected"))
        )
        await callback.answer()
    except Exception as e:
        logger.error(f"Error changing page: {e}")
        await callback.answer()


async def pick_number(callback: CallbackQuery, state: FSMContext):
    """Select a number to guess."""
    number = callback.data.split("_")[-1]
    data = await state.get_data()
    page = data.get("page", 0)
    
    if data.get("selected") == number:
        await callback.answer(f"Da chon so {number}")
        return

    await state.update_data(selected=number)
    
    try:
        await callback.message.edit_reply_markup(
            reply_markup=get_guess_number_keyboard(page=page, selected=number)
        )
    except TelegramBadRequest:
        pass
        
    await callback.answer(f"Chon so {number}")


async def confirm_guess(callback: CallbackQuery, state: FSMContext, pool):
    """Confirm number guess."""
    if is_guess_time_over():
        await callback.answer("Da qua gio du doan (18:00)!", show_alert=True)
        return

    user_id = callback.from_user.id
    
    # Check if already guessed today
    async with pool.acquire() as conn:
        today_guess = await conn.fetchrow(
            """
            SELECT guess_number FROM minigame 
            WHERE user_id = $1 
            AND (time_guess AT TIME ZONE 'Asia/Ho_Chi_Minh')::date = (NOW() AT TIME ZONE 'Asia/Ho_Chi_Minh')::date
            """,
            user_id
        )
        
        if today_guess:
            await callback.answer("Ban da du doan hom nay roi!", show_alert=True)
            await callback.message.edit_reply_markup(reply_markup=None)
            await state.clear()
            return

        data = await state.get_data()
        number = data.get("selected")
        
        if not number:
            await callback.answer("Vui long chon 1 so!", show_alert=True)
            return

        try:
            await conn.execute(
                "INSERT INTO minigame (user_id, guess_number, time_guess) VALUES ($1, $2, NOW())",
                user_id, number
            )
            
            await callback.message.edit_text(
                f"Chuc mung! Ban da du doan so: {number}\n"
                f"Ket qua se co sau 18:30."
            )
            await state.clear()
        except UniqueViolationError:
            await callback.answer("Ban da du doan hom nay roi!", show_alert=True)
            await callback.message.edit_reply_markup(reply_markup=None)
            await state.clear()


async def withdraw_money(callback: CallbackQuery, state: FSMContext):
    """Initiate withdrawal."""
    settings = get_settings()
    await callback.message.answer(
        "Vui long su dung WebApp de rut tien:",
        reply_markup=get_webapp_keyboard(url=settings.webapp_url, text="Mo WebApp")
    )
    await callback.answer()


async def admin_withdraw_confirm(callback: CallbackQuery, pool):
    """Admin confirms payment."""
    user_id, withdraw_id = parse_withdraw_callback(callback.data)
    
    async with pool.acquire() as conn:
        result = await conn.execute(
            "UPDATE withdraw_requests SET status = 'paid' WHERE id = $1 AND status = 'pending'",
            withdraw_id
        )
        
        if result.endswith("0"):
            await callback.answer("Yeu cau khong ton tai hoac da xu ly!", show_alert=True)
            return

    await callback.message.edit_text("Da xac nhan thanh toan ✅")
    try:
        await callback.bot.send_message(user_id, "Yeu cau rut tien cua ban da duoc thanh toan! ✅")
    except:
        pass
    await callback.answer()


async def admin_withdraw_decline(callback: CallbackQuery, state: FSMContext):
    """Admin declines payment."""
    user_id, withdraw_id = parse_withdraw_callback(callback.data)
    await state.update_data(user_id=user_id, withdraw_id=withdraw_id)
    
    await callback.message.answer("Nhap ly do tu choi:")
    await state.set_state(DeclineWithdrawState.waiting_for_reason)
    await callback.answer()


async def receive_decline_reason(message, state: FSMContext, pool):
    """Process decline reason."""
    data = await state.get_data()
    user_id = data.get("user_id")
    withdraw_id = data.get("withdraw_id")
    reason = message.text
    
    async with pool.acquire() as conn:
        result = await conn.execute(
            "UPDATE withdraw_requests SET status = 'canceled' WHERE id = $1 AND status = 'pending'",
            withdraw_id
        )
        
        if result.endswith("0"):
            await message.answer("Loi: Yeu cau khong ton tai hoac da xu ly.")
            await state.clear()
            return

    try:
        await message.bot.send_message(user_id, f"Yeu cau rut tien bi tu choi. Ly do: {reason}")
    except:
        pass
        
    await message.answer("Da tu choi yeu cau.")
    await state.clear()


async def settings_callback(callback: CallbackQuery):
    """Open settings."""
    user_id = callback.from_user.id
    await callback.message.edit_reply_markup(
        reply_markup=get_language_keyboard(user_id)
    )
    await callback.answer()


async def language_callback(callback: CallbackQuery, pool):
    """Change language."""
    user_id = callback.from_user.id
    lang = callback.data.split("_")[-1]
    
    async with pool.acquire() as conn:
        await conn.execute(
            "UPDATE users SET language = $1 WHERE user_id = $2",
            lang, user_id
        )
    
    await callback.answer(f"Language changed to {lang}")
    await callback.message.delete()
