"""
Admin handlers for the Telegram bot.
"""

import logging
import asyncio
from aiogram.types import Message, CallbackQuery, InputPaidMediaPhoto
from aiogram.fsm.context import FSMContext
from aiogram.enums import InputMediaType

from app.config import get_settings
from app.bot.keyboards import get_admin_manager_keyboard, get_channel_join_bonus_keyboard
from app.bot.states.admin_states import (
    SendMessageState, SendMessageToUserState, SendIdToCheckInfo,
    SendAmountToAdd, SendPaidContentToUserState, SendPaidContentToAllState
)
from app.bot.utils import _send_message, _send_channel_join_message

logger = logging.getLogger(__name__)
BATCH_SIZE = 30
SLEEP_BETWEEN = 1


async def handle_admin_manager(message: Message):
    """Show admin panel."""
    settings = get_settings()
    if message.from_user.id != settings.admin_id:
        return

    await message.answer(
        "Admin Panel:",
        reply_markup=get_admin_manager_keyboard()
    )


# --- Callbacks ---

async def callback_admin_stats(callback: CallbackQuery, pool):
    """Show stats."""
    settings = get_settings()
    if callback.from_user.id != settings.admin_id:
        return

    async with pool.acquire() as conn:
        total = await conn.fetchval("SELECT COUNT(*) FROM users")
        active = await conn.fetchval(
            "SELECT COUNT(*) FROM user_activity WHERE active_date = (NOW() AT TIME ZONE 'Asia/Ho_Chi_Minh')::date"
        )
        guesses = await conn.fetchval(
            "SELECT COUNT(DISTINCT user_id) FROM minigame WHERE (time_guess AT TIME ZONE 'Asia/Ho_Chi_Minh')::date = (NOW() AT TIME ZONE 'Asia/Ho_Chi_Minh')::date"
        )

    await callback.answer(
        f"Users: {total}\nActive Today: {active}\nGuessed Today: {guesses}",
        show_alert=True
    )


async def callback_send_message_to_user(callback: CallbackQuery, state: FSMContext):
    """Ask for user ID."""
    settings = get_settings()
    if callback.from_user.id != settings.admin_id:
        return
        
    await callback.message.answer("Nhap User ID:")
    await state.set_state(SendMessageToUserState.user_id)
    await callback.answer()


async def callback_admin_send_broadcast(callback: CallbackQuery, state: FSMContext):
    """Ask for broadcast message."""
    settings = get_settings()
    if callback.from_user.id != settings.admin_id:
        return

    await callback.message.answer("Nhap noi dung broadcast:")
    await state.set_state(SendMessageState.message)
    await callback.answer()


async def callback_admin_check_user_info(callback: CallbackQuery, state: FSMContext):
    """Ask for user ID to check."""
    settings = get_settings()
    if callback.from_user.id != settings.admin_id:
        return

    await callback.message.answer("Nhap User ID can kiem tra:")
    await state.set_state(SendIdToCheckInfo.user_id)
    await callback.answer()


async def callback_admin_add_balance_to_user(callback: CallbackQuery, state: FSMContext):
    """Ask for user ID to add balance."""
    settings = get_settings()
    if callback.from_user.id != settings.admin_id:
        return

    await callback.message.answer("Nhap User ID de cong tien:")
    await state.set_state(SendAmountToAdd.user_id)
    await callback.answer()


async def callback_admin_send_channel_join_message(callback: CallbackQuery, pool):
    """Send join channel prompt to all."""
    settings = get_settings()
    if callback.from_user.id != settings.admin_id:
        return

    await callback.message.answer("Dang gui tin nhan join channel...")
    
    async with pool.acquire() as conn:
        rows = await conn.fetch("SELECT user_id FROM users")
        user_ids = [r['user_id'] for r in rows]

    msg = "Tham gia channel de nhan thuong 5000 VND!"
    kb = get_channel_join_bonus_keyboard()
    
    success = 0
    for i in range(0, len(user_ids), BATCH_SIZE):
        batch = user_ids[i:i+BATCH_SIZE]
        results = await asyncio.gather(*[
            _send_channel_join_message(callback.bot, uid, msg, kb) for uid in batch
        ])
        success += sum(results)
        await asyncio.sleep(SLEEP_BETWEEN)

    await callback.message.answer(f"Da gui xong. Thanh cong: {success}")


# --- Message Handlers for Admin States ---

async def receive_broadcast_message(message: Message, state: FSMContext, pool):
    """Send broadcast."""
    text = message.text
    async with pool.acquire() as conn:
        rows = await conn.fetch("SELECT user_id FROM users")
        user_ids = [r['user_id'] for r in rows]

    success = 0
    for i in range(0, len(user_ids), BATCH_SIZE):
        batch = user_ids[i:i+BATCH_SIZE]
        results = await asyncio.gather(*[
            _send_message(message.bot, uid, text) for uid in batch
        ])
        success += sum(results)
        await asyncio.sleep(SLEEP_BETWEEN)

    await message.answer(f"Broadcast xong. Thanh cong: {success}")
    await state.clear()


async def receive_user_id_for_message(message: Message, state: FSMContext):
    try:
        uid = int(message.text)
        await state.update_data(user_id=uid)
        await message.answer("Nhap noi dung tin nhan:")
        await state.set_state(SendMessageToUserState.message)
    except:
        await message.answer("ID khong hop le.")


async def send_message_to_user(message: Message, state: FSMContext):
    data = await state.get_data()
    uid = data.get("user_id")
    
    if await _send_message(message.bot, uid, message.text):
        await message.answer("Da gui.")
    else:
        await message.answer("Gui that bai.")
    await state.clear()


async def receive_user_id_to_check_info(message: Message, state: FSMContext, pool):
    try:
        uid = int(message.text)
        async with pool.acquire() as conn:
            user = await conn.fetchrow("SELECT * FROM users WHERE user_id = $1", uid)
        
        if user:
            info = f"ID: {user['user_id']}\nBalance: {user['balance']}\nWallet: {user['wallet']}\nJoined: {user['join_at']}"
            await message.answer(info)
        else:
            await message.answer("User not found.")
    except:
        await message.answer("ID khong hop le.")
    await state.clear()


async def receive_id_to_add_balance(message: Message, state: FSMContext):
    try:
        uid = int(message.text)
        await state.update_data(user_id=uid)
        await message.answer("Nhap so tien:")
        await state.set_state(SendAmountToAdd.amount)
    except:
        await message.answer("ID khong hop le.")


async def receive_amount_to_add(message: Message, state: FSMContext, pool):
    try:
        amount = float(message.text)
        data = await state.get_data()
        uid = data.get("user_id")
        
        async with pool.acquire() as conn:
            await conn.execute("UPDATE users SET balance = balance + $1 WHERE user_id = $2", amount, uid)
            
        await message.answer(f"Da cong {amount} cho user {uid}")
    except:
        await message.answer("Loi.")
    await state.clear()
