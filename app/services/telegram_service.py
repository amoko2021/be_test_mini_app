"""
Telegram service for Telegram Bot API interactions.
"""

import asyncio
from typing import Optional

import httpx

from app.config import Settings


class TelegramService:
    """Service for Telegram Bot API operations."""

    def __init__(self, settings: Settings):
        self.settings = settings
        self.api_url = settings.telegram_api_url
        self.semaphore = asyncio.Semaphore(settings.telegram_rate_limit)

    async def send_message(
        self,
        chat_id: int,
        text: str,
        parse_mode: str = "HTML",
        reply_markup: Optional[dict] = None,
    ) -> bool:
        """
        Send message to Telegram chat.
        Returns True if successful.
        """
        async with self.semaphore:
            try:
                payload = {
                    "chat_id": chat_id,
                    "text": text,
                    "parse_mode": parse_mode,
                }

                if reply_markup:
                    payload["reply_markup"] = reply_markup

                async with httpx.AsyncClient(timeout=10) as client:
                    response = await client.post(
                        f"{self.api_url}/sendMessage",
                        json=payload,
                    )
                    response.raise_for_status()
                    return True

            except Exception as e:
                print(f"Error sending Telegram message: {e}")
                return False

            finally:
                # Rate limiting delay
                await asyncio.sleep(0.04)

    async def send_with_keyboard(
        self,
        chat_id: int,
        text: str,
    ) -> bool:
        """Send message with custom keyboard."""
        reply_markup = {
            "keyboard": [
                ["Tài khoản"],
                ["Xổ số hôm nay", "Dự đoán XSMB"],
                ["Mời bạn bè nhận thưởng"],
            ],
            "resize_keyboard": True,
        }
        return await self.send_message(chat_id, text, reply_markup=reply_markup)

    async def send_with_webapp_button(
        self,
        chat_id: int,
        text: str,
        button_text: str = "Tham gia",
        webapp_url: str = "https://tele-web-app-production-81db.up.railway.app",
    ) -> bool:
        """Send message with inline webapp button."""
        reply_markup = {
            "inline_keyboard": [[{"text": button_text, "web_app": {"url": webapp_url}}]]
        }
        return await self.send_message(chat_id, text, reply_markup=reply_markup)

    async def is_user_member(self, user_id: int, chat_id: int) -> bool:
        """
        Check if user is a member of a chat/channel.
        Returns True if member, administrator, or creator.
        """
        async with self.semaphore:
            try:
                async with httpx.AsyncClient(timeout=10) as client:
                    response = await client.get(
                        f"{self.api_url}/getChatMember",
                        params={"chat_id": chat_id, "user_id": user_id},
                    )
                    response.raise_for_status()
                    data = response.json()

                    if data.get("ok"):
                        status = data.get("result", {}).get("status")
                        return status in ["member", "administrator", "creator"]

                    return False

            except Exception as e:
                print(f"Error checking Telegram membership: {e}")
                return False

            finally:
                # Rate limiting delay
                await asyncio.sleep(0.04)
