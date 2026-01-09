"""
Telegram integration service for notifications and messaging.

Handles:
- Sending messages to users via Telegram Bot API
- Batch message operations with rate limiting
- Retry logic with exponential backoff
- Channel notifications for broadcast messages
- Error handling and logging
"""

import asyncio
import logging
from typing import Optional

import aiohttp

from src.core.cache import cache
from src.core.config import settings
from src.core.exceptions import TelegramError, ExternalServiceError

logger = logging.getLogger(__name__)


class TelegramService:
    """Service for Telegram bot notifications and messaging."""

    def __init__(self):
        """Initialize Telegram service with API credentials."""
        self.bot_token = settings.telegram_bot_token
        self.api_base = settings.telegram_api_base
        self.sub_channel_id = settings.telegram_sub_channel_id
        self.send_sem = asyncio.Semaphore(settings.telegram_send_sem_size)
        self.timeout = aiohttp.ClientTimeout(total=settings.telegram_timeout)

    async def send_message(
        self,
        chat_id: int,
        message: str,
        parse_mode: str = "HTML",
        disable_web_page_preview: bool = True,
        disable_notification: bool = False,
    ) -> bool:
        """
        Send a message to a user via Telegram.

        Args:
            chat_id: Telegram user ID or chat ID
            message: Message text (HTML formatted)
            parse_mode: "HTML", "Markdown", or "MarkdownV2"
            disable_web_page_preview: Whether to disable preview
            disable_notification: Whether to suppress notification sound

        Returns:
            True if successful, False otherwise

        Raises:
            TelegramError: If API returns error
            ExternalServiceError: If network error occurs
        """
        async with self.send_sem:
            try:
                async with aiohttp.ClientSession(timeout=self.timeout) as session:
                    url = f"{self.api_base}/bot{self.bot_token}/sendMessage"

                    payload = {
                        "chat_id": chat_id,
                        "text": message,
                        "parse_mode": parse_mode,
                        "disable_web_page_preview": disable_web_page_preview,
                        "disable_notification": disable_notification,
                    }

                    async with session.post(url, json=payload) as response:
                        result = await response.json()

                        if response.status == 200 and result.get("ok"):
                            logger.debug(
                                f"Telegram message sent to {chat_id}: "
                                f"message_id={result['result'].get('message_id')}"
                            )
                            return True

                        error_code = result.get("error_code", response.status)
                        error_desc = result.get("description", "Unknown error")
                        logger.error(
                            f"Telegram API error for user {chat_id}: "
                            f"{error_code} - {error_desc}"
                        )

                        if error_code == 403:
                            # User has blocked bot
                            logger.info(f"User {chat_id} has blocked the bot")
                            return False

                        raise TelegramError(f"Telegram API error: {error_desc}")

            except asyncio.TimeoutError:
                logger.error(f"Telegram API timeout for user {chat_id}")
                raise ExternalServiceError("Telegram API timeout")
            except aiohttp.ClientError as e:
                logger.error(f"Telegram API connection error: {str(e)}")
                raise ExternalServiceError(f"Telegram connection error: {str(e)}")

    async def send_message_with_retry(
        self,
        chat_id: int,
        message: str,
        max_retries: int = 3,
        backoff_factor: float = 2.0,
    ) -> bool:
        """
        Send a message with exponential backoff retry.

        Args:
            chat_id: Telegram user ID
            message: Message text
            max_retries: Maximum retry attempts
            backoff_factor: Exponential backoff multiplier

        Returns:
            True if successful within retries, False otherwise
        """
        delay = 1.0

        for attempt in range(max_retries):
            try:
                return await self.send_message(chat_id, message)
            except (TelegramError, ExternalServiceError) as e:
                if attempt < max_retries - 1:
                    logger.warning(
                        f"Telegram send failed (attempt {attempt + 1}/{max_retries}), "
                        f"retrying in {delay}s: {str(e)}"
                    )
                    await asyncio.sleep(delay)
                    delay *= backoff_factor
                else:
                    logger.error(
                        f"Telegram send failed after {max_retries} attempts for user {chat_id}"
                    )
                    return False

        return False

    async def send_batch_messages(
        self,
        chat_ids: list[int],
        message: str,
        continue_on_error: bool = True,
    ) -> dict:
        """
        Send message to multiple users concurrently.

        Args:
            chat_ids: List of Telegram user IDs
            message: Message text to send to all
            continue_on_error: Continue sending if some fail

        Returns:
            Dict with success_count, failed_count, and failed_ids list
        """
        logger.info(f"Starting batch message send to {len(chat_ids)} users")

        results = {"success_count": 0, "failed_count": 0, "failed_ids": []}

        tasks = [
            self.send_message_with_retry(chat_id, message)
            for chat_id in chat_ids
        ]

        responses = await asyncio.gather(*tasks, return_exceptions=True)

        for chat_id, response in zip(chat_ids, responses):
            if isinstance(response, Exception):
                results["failed_count"] += 1
                results["failed_ids"].append(chat_id)
                if not continue_on_error:
                    raise response
            elif response:
                results["success_count"] += 1
            else:
                results["failed_count"] += 1
                results["failed_ids"].append(chat_id)

        logger.info(
            f"Batch send complete: {results['success_count']} succeeded, "
            f"{results['failed_count']} failed"
        )

        return results

    async def send_balance_update(
        self,
        chat_id: int,
        action: str,
        amount: int,
        new_balance: int,
        reason: Optional[str] = None,
    ) -> bool:
        """
        Send a balance update notification to user.

        Args:
            chat_id: Telegram user ID
            action: "add" or "subtract"
            amount: Amount in VNĐ
            new_balance: New balance after transaction
            reason: Optional reason for the update

        Returns:
            True if successful
        """
        action_text = "✅ Cộng" if action == "add" else "❌ Trừ"
        reason_text = f"\nLý do: {reason}" if reason else ""

        message = (
            f"{action_text} <b>{amount:,} VNĐ</b>\n"
            f"Số dư hiện tại: <b>{new_balance:,} VNĐ</b>"
            f"{reason_text}"
        )

        return await self.send_message(chat_id, message)

    async def send_referral_reward(
        self,
        chat_id: int,
        referrer_id: int,
        reward_amount: int = 1000,
    ) -> bool:
        """
        Send referral reward notification.

        Args:
            chat_id: Telegram user ID of referrer
            referrer_id: The referrer's user ID
            reward_amount: Reward in VNĐ (default 1000)

        Returns:
            True if successful
        """
        message = (
            f"🎉 <b>Thưởng giới thiệu!</b>\n"
            f"Bạn bè của bạn (ID: <code>{referrer_id}</code>) vừa dự đoán.\n"
            f"Bạn nhận được <b>{reward_amount:,} VNĐ</b> 🎁"
        )

        return await self.send_message(chat_id, message)

    async def send_prediction_reminder(
        self,
        chat_id: int,
        user_id: int,
    ) -> bool:
        """
        Send daily prediction reminder.

        Args:
            chat_id: Telegram user ID
            user_id: User ID

        Returns:
            True if successful
        """
        message = (
            f"👋 Xin chào! <code>({user_id})</code>\n"
            f"Bạn chưa dự đoán hôm nay. Hãy nhấp vào nút dưới để tiếp tục.\n"
            f"<b>May mắn là trong tay bạn!</b> 🍀"
        )

        return await self.send_message(chat_id, message)

    async def send_withdrawal_notification(
        self,
        chat_id: int,
        status: str,
        amount: int,
        bank_info: Optional[str] = None,
        error_reason: Optional[str] = None,
    ) -> bool:
        """
        Send withdrawal request status notification.

        Args:
            chat_id: Telegram user ID
            status: "pending", "approved", "rejected", "completed"
            amount: Amount in VNĐ
            bank_info: Bank account info (displayed if approved)
            error_reason: Reason for rejection

        Returns:
            True if successful
        """
        status_icons = {
            "pending": "⏳",
            "approved": "✅",
            "rejected": "❌",
            "completed": "🎉",
        }

        icon = status_icons.get(status, "ℹ️")

        if status == "completed":
            message = (
                f"{icon} <b>Rút tiền thành công!</b>\n"
                f"Số tiền: <b>{amount:,} VNĐ</b>\n"
                f"Tiền sẽ chuyển vào tài khoản ngân hàng của bạn trong 1-3 ngày làm việc."
            )
        elif status == "rejected":
            message = (
                f"{icon} <b>Yêu cầu rút tiền bị từ chối</b>\n"
                f"Số tiền: <b>{amount:,} VNĐ</b>\n"
                f"Lý do: {error_reason}"
            )
        elif status == "approved":
            message = (
                f"{icon} <b>Yêu cầu rút tiền được phê duyệt</b>\n"
                f"Số tiền: <b>{amount:,} VNĐ</b>"
            )
            if bank_info:
                message += f"\nTài khoản: <code>{bank_info}</code>"
        else:  # pending
            message = (
                f"{icon} <b>Yêu cầu rút tiền đang chờ xử lý</b>\n"
                f"Số tiền: <b>{amount:,} VNĐ</b>"
            )

        return await self.send_message(chat_id, message)

    async def broadcast_to_channel(
        self,
        message: str,
        parse_mode: str = "HTML",
    ) -> bool:
        """
        Broadcast a message to the subscription channel.

        Args:
            message: Message text to broadcast
            parse_mode: Parse mode for formatting

        Returns:
            True if successful

        Raises:
            TelegramError: If channel send fails
        """
        if not self.sub_channel_id:
            logger.warning("Subscription channel ID not configured")
            return False

        logger.info(f"Broadcasting message to channel: {self.sub_channel_id}")

        return await self.send_message(
            self.sub_channel_id,
            message,
            parse_mode=parse_mode,
            disable_notification=False,
        )

    async def get_message_status(
        self,
        chat_id: int,
        message_id: int,
    ) -> Optional[dict]:
        """
        Get status of a sent message (for future webhook support).

        Args:
            chat_id: Chat ID
            message_id: Message ID from send_message response

        Returns:
            Message status dict or None if not found
        """
        # Placeholder for future message status tracking
        # Could use Telegram callback queries or message edit tracking
        cache_key = f"telegram:msg_status:{chat_id}:{message_id}"
        return await cache.get(cache_key)

    async def delete_message(
        self,
        chat_id: int,
        message_id: int,
    ) -> bool:
        """
        Delete a previously sent message.

        Args:
            chat_id: Chat ID
            message_id: Message ID to delete

        Returns:
            True if successful
        """
        try:
            async with aiohttp.ClientSession(timeout=self.timeout) as session:
                url = f"{self.api_base}/bot{self.bot_token}/deleteMessage"

                payload = {
                    "chat_id": chat_id,
                    "message_id": message_id,
                }

                async with session.post(url, json=payload) as response:
                    result = await response.json()

                    if response.status == 200 and result.get("ok"):
                        logger.debug(f"Message {message_id} deleted from chat {chat_id}")
                        return True

                    logger.error(
                        f"Failed to delete message: {result.get('description', 'Unknown error')}"
                    )
                    return False

        except Exception as e:
            logger.error(f"Error deleting message: {str(e)}")
            return False


# Global singleton instance
telegram_service = TelegramService()
