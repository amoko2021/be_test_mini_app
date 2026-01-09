"""Payment service for webhook handling."""

from src.core.exceptions import ValidationError
from src.core.logging import logger
from src.repositories.transaction_repository import transaction_repo
from src.services.user_service import user_service
from src.utils.validators import validate_webhook_hash, validate_positive_amount


class PaymentService:
    """Service for payment operations."""

    async def process_postback(
        self,
        trans_id: str,
        user_id: int,
        amount: float,
        amount_usd: float,
        status: int,
        trans_type: str,
        secure_hash: str,
    ) -> dict:
        """Process postback from payment platform.

        Args:
            trans_id: Transaction ID
            user_id: User ID
            amount: Amount in VNĐ
            amount_usd: Amount in USD
            status: Transaction status (1=completed, 2=reversed)
            trans_type: Transaction type
            secure_hash: Webhook security hash

        Returns:
            Processing result

        Raises:
            ValidationError: If validation fails
        """
        # Validate hash
        validate_webhook_hash(trans_id, secure_hash)

        # Check for duplicate
        existing = await transaction_repo.get_by_trans_id(trans_id)
        if existing and existing["status"] == status:
            logger.warning(f"Duplicate transaction: {trans_id}")
            return {
                "success": True,
                "message": "Transaction already processed",
                "trans_id": trans_id,
            }

        # Handle reversal
        if status == 2:
            return await self._handle_reversal(trans_id)

        # Handle completion
        if status == 1:
            return await self._handle_completion(
                trans_id,
                user_id,
                amount,
                amount_usd,
                trans_type,
            )

        raise ValidationError(f"Unknown status: {status}", field="status")

    async def _handle_completion(
        self,
        trans_id: str,
        user_id: int,
        amount: float,
        amount_usd: float,
        trans_type: str,
    ) -> dict:
        """Handle transaction completion.

        Args:
            trans_id: Transaction ID
            user_id: User ID
            amount: Amount in VNĐ
            amount_usd: Amount in USD
            trans_type: Transaction type

        Returns:
            Processing result
        """
        # Determine if we should add balance
        should_add = amount > 0

        message = ""
        if trans_type == "complete":
            message = "Survey completed"
        elif trans_type == "out":
            message = "Screenout with bonus" if amount > 0 else "Screenout without bonus"
        elif trans_type == "bonus":
            message = "Survey rating bonus"
        else:
            message = f"Unknown type: {trans_type}"

        # Create transaction record
        await transaction_repo.create_transaction(
            trans_id=trans_id,
            user_id=user_id,
            amount=amount if should_add else 0,
            amount_usd=amount_usd,
            status=1,
            trans_type=trans_type,
        )

        # Add balance if applicable
        if should_add:
            validate_positive_amount(amount)
            await user_service.add_balance(user_id, amount)
            logger.info(f"Added {amount} VNĐ to user {user_id} (trans: {trans_id})")

        return {
            "success": True,
            "message": f"Postback processed - {message}",
            "trans_id": trans_id,
            "user_id": user_id,
            "amount_added": amount if should_add else 0,
            "type": trans_type,
        }

    async def _handle_reversal(self, trans_id: str) -> dict:
        """Handle transaction reversal.

        Args:
            trans_id: Transaction ID to reverse

        Returns:
            Processing result

        Raises:
            ValidationError: If transaction not found
        """
        # Get original transaction
        original = await transaction_repo.get_by_trans_id(trans_id)

        if not original:
            raise ValidationError(f"Transaction not found: {trans_id}", field="trans_id")

        if original["status"] == 2:
            # Already reversed
            logger.warning(f"Transaction already reversed: {trans_id}")
            return {
                "success": True,
                "message": "Transaction already reversed",
                "trans_id": trans_id,
            }

        # Reverse the transaction
        amount = original["amount"]
        user_id = original["user_id"]

        await user_service.subtract_balance(user_id, amount)
        await transaction_repo.update_status(trans_id, 2)

        logger.info(f"Reversed {amount} VNĐ from user {user_id} (trans: {trans_id})")

        return {
            "success": True,
            "message": "Transaction reversed successfully",
            "trans_id": trans_id,
            "user_id": user_id,
            "amount_reversed": amount,
        }


# Global instance
payment_service = PaymentService()
