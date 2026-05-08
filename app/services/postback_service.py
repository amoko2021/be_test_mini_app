"""
Postback service for survey postback handling.
"""

import hashlib
import json
import logging
from typing import Optional

from app.config import Settings
from app.repositories.transaction_repository import TransactionRepository
from app.repositories.user_repository import UserRepository
from app.core.redis import get_redis
from app.services.telegram_service import TelegramService
from app.core.exceptions import InvalidHashError, NotFoundError


logger = logging.getLogger(__name__)


class PostbackService:
    """Service for handling survey postbacks."""

    LOCK_KEY_PREFIX = "postback_lock:"
    CHANNEL_NAME = "tournament_updates"  # General updates channel

    def __init__(
        self,
        settings: Settings,
        transaction_repo: TransactionRepository,
        user_repo: UserRepository,
        telegram_service: TelegramService,
    ):
        self.settings = settings
        self.transaction_repo = transaction_repo
        self.user_repo = user_repo
        self.telegram_service = telegram_service

    def validate_hash(self, trans_id: str, secure_hash: str) -> bool:
        """Validate secure hash using MD5."""
        expected_hash = hashlib.md5(
            f"{trans_id}-{self.settings.app_secure_hash}".encode()
        ).hexdigest()
        return secure_hash == expected_hash

    async def process_postback(
        self,
        trans_id: str,
        user_id: int,
        amount_local: float,
        status: int,
        postback_type: Optional[str],
        amount_usd: float = 0,
        secure_hash: str = "",
    ) -> dict:
        """
        Process postback from survey platform.
        Handles both new transactions (status=1) and reversals (status=2).
        """
        # Validate hash
        if not self.validate_hash(trans_id, secure_hash):
            raise InvalidHashError("Invalid secure_hash")

        # Use Redis lock to ensure idempotency and prevent concurrent processing of the same transaction
        redis_client = await get_redis()
        lock = redis_client.lock(f"{self.LOCK_KEY_PREFIX}{trans_id}", timeout=60)

        if not await lock.acquire(blocking=False):
            logger.info(f"Postback for transaction {trans_id} already being processed.")
            return {"ok": True, "message": "Already processing"}

        try:
            # Handle reversal (status=2)
            if status == 2:
                result = await self._handle_reversal(trans_id, amount_usd)
            else:
                # Handle new transaction (status=1)
                result = await self._handle_new_transaction(
                    trans_id, user_id, amount_local, postback_type, amount_usd
                )

            # Broadcast update via WebSocket if balance was added
            if result.get("amount_added") or result.get("amount_reversed"):
                update_data = {
                    "type": "balance_update",
                    "user_id": user_id,
                    "trans_id": trans_id,
                    "amount": result.get("amount_added") or -result.get("amount_reversed"),
                    "postback_type": postback_type if status != 2 else "reversal"
                }
                await redis_client.publish(self.CHANNEL_NAME, json.dumps(update_data))

            return result
        finally:
            await lock.release()

    async def _handle_reversal(self, trans_id: str, amount_usd: float) -> dict:
        """Handle transaction reversal."""
        original = await self.transaction_repo.get_by_id(trans_id)

        if not original:
            raise NotFoundError("Original transaction not found")

        if original["status"] != 1:
            return {
                "ok": True,
                "message": "Transaction already reversed or not applicable",
                "trans_id": trans_id,
                "original_status": original["status"],
            }

        # Subtract amount from user
        await self.user_repo.subtract_balance(original["user_id"], original["amount"])

        # Update transaction status
        await self.transaction_repo.upsert(
            trans_id=trans_id,
            user_id=original["user_id"],
            amount=original["amount"],
            amount_usd=amount_usd,
            status=2,
            trans_type=original["type"],
        )

        print(
            f"Reversed transaction {trans_id}: Subtracted {original['amount']} from user {original['user_id']}"
        )

        return {
            "ok": True,
            "message": "Transaction reversed successfully",
            "trans_id": trans_id,
            "user_id": original["user_id"],
            "amount_reversed": original["amount"],
        }

    async def _handle_new_transaction(
        self,
        trans_id: str,
        user_id: int,
        amount_local: float,
        postback_type: Optional[str],
        amount_usd: float,
    ) -> dict:
        """Handle new transaction."""
        should_add_balance = False
        message = ""

        if postback_type == "complete":
            should_add_balance = amount_local > 0
            message = "Survey completed"
        elif postback_type == "out":
            if amount_local > 0:
                should_add_balance = True
                message = "Screenout with bonus"
            else:
                message = "Screenout without bonus"
        elif postback_type == "bonus":
            should_add_balance = amount_local > 0
            message = "Survey rating bonus"
        else:
            should_add_balance = amount_local > 0
            message = f"Unknown type: {postback_type}"

        if should_add_balance:
            await self.user_repo.add_balance(user_id, amount_local)
            print(f"Added {amount_local} to user {user_id} - {message}")

        # Store transaction
        await self.transaction_repo.upsert(
            trans_id=trans_id,
            user_id=user_id,
            amount=amount_local if should_add_balance else 0,
            amount_usd=amount_usd,
            status=1,
            trans_type=postback_type,
        )

        # Send Telegram notification for large transactions
        if should_add_balance and amount_local > 10000:
            try:
                msg = (
                    f"💰 <b>Large Transaction Alert</b>\n"
                    f"User: {user_id}\n"
                    f"Amount: {amount_local:,.0f}\n"
                    f"Type: {postback_type}\n"
                    f"Trans ID: {trans_id}"
                )
                await self.telegram_service.send_message(
                    chat_id=self.settings.channel_id,
                    text=msg,
                )
            except Exception as e:
                print(f"Failed to send Telegram notification: {e}")

        if should_add_balance:
            return {
                "ok": True,
                "message": f"Postback processed successfully - {message}",
                "trans_id": trans_id,
                "user_id": user_id,
                "amount_added": amount_local,
                "type": postback_type,
            }

        return {
            "ok": True,
            "message": f"Received but no balance added - {message}",
            "trans_id": trans_id,
            "type": postback_type,
        }
