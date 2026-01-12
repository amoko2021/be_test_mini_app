"""Bot utility functions."""

import aiohttp
from datetime import datetime
from zoneinfo import ZoneInfo
from aiogram.exceptions import TelegramForbiddenError, TelegramBadRequest

from app.config import get_settings

VN_TZ = ZoneInfo("Asia/Ho_Chi_Minh")


async def get_xsmb_data():
    """Fetch XSMB lottery results from API."""
    settings = get_settings()
    results_url = settings.result_url_v2

    try:
        async with aiohttp.ClientSession() as session:
            async with session.get(results_url, timeout=10) as resp:
                if resp.status != 200:
                    return {}, ""
                data = await resp.json()
                return data.get("results", {}), data.get("time", "")
    except Exception:
        return {}, ""


def is_guess_time_over() -> bool:
    """Check if guessing time is over (after 18:00 VN time)."""
    now_vn = datetime.now(VN_TZ)
    return now_vn.hour >= 18


async def validate_wallet_input(text: str) -> bool:
    """Validate wallet input format: Name - Account Number - Bank."""
    parts = [p.strip() for p in text.split("-")]

    if len(parts) != 3:
        return False

    name, account_number, bank = parts

    if not name or not name.replace(" ", "").isalpha():
        return False

    if not account_number.isdigit():
        return False

    if not bank or not bank.replace(" ", "").isalpha():
        return False

    return True


def parse_withdraw_callback(data: str) -> tuple[int, int]:
    """Parse withdraw callback data to extract user_id and withdraw_id."""
    try:
        parts = data.split("_")
        return int(parts[-2]), int(parts[-1])
    except (ValueError, IndexError):
        raise ValueError("Invalid withdraw callback data")


async def _send_message(bot, uid, text):
    """Send message to user with error handling."""
    try:
        await bot.send_message(chat_id=uid, text=text)
        return True
    except (TelegramForbiddenError, TelegramBadRequest):
        return False
    except Exception:
        return False


async def _send_channel_join_message(bot, uid, text, keyboard):
    """Send channel join message with keyboard."""
    try:
        await bot.send_message(chat_id=uid, text=text, reply_markup=keyboard, parse_mode="HTML")
        return True
    except (TelegramForbiddenError, TelegramBadRequest):
        return False
    except Exception:
        return False
