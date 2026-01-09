"""
Webhook routes: handle external integrations and callbacks.
"""

import logging
from typing import Optional

from aiohttp import web

from src.core.exceptions import ValidationError
from src.services.payment_service import payment_service
from src.utils.validators import validate_webhook_hash

logger = logging.getLogger(__name__)


async def handle_postback(request: web.Request) -> web.Response:
    """
    Handle payment postback webhook from survey platform.

    GET /postback?trans_id=123&user_id=456&amount_local=5.00&status=1&type=complete&secure_hash=abc

    Status codes:
    - 1: Complete (transaction success)
    - 2: Reverse (chargeback)

    Transaction types:
    - complete: Survey completion
    - out: Screen-out
    - bonus: Rating bonus

    Returns:
    {
        "ok": true,
        "data": {
            "trans_id": "123",
            "status": "processed"
        }
    }
    """
    try:
        # Extract query parameters
        trans_id = request.query.get("trans_id", "")
        user_id_str = request.query.get("user_id", "")
        amount_str = request.query.get("amount_local", "0")
        status_str = request.query.get("status", "0")
        trans_type = request.query.get("type", "complete")
        secure_hash = request.query.get("secure_hash", "")

        # Validate parameters
        if not trans_id or not user_id_str or not secure_hash:
            raise ValidationError("Missing required parameters")

        try:
            user_id = int(user_id_str)
            amount = int(float(amount_str) * 100) if amount_str else 0  # Convert to cents
            status = int(status_str)
        except ValueError:
            raise ValidationError("Invalid parameter format")

        # Validate webhook hash (MD5)
        validate_webhook_hash(trans_id, secure_hash)

        # Process postback
        result = await payment_service.process_postback(
            trans_id=trans_id,
            user_id=user_id,
            amount=amount,
            status=status,
            trans_type=trans_type,
        )

        logger.info(f"Postback processed: {trans_id} (user: {user_id}, amount: {amount})")

        return web.json_response(
            {
                "ok": True,
                "data": {
                    "trans_id": trans_id,
                    "status": "processed",
                },
            },
            status=200,
        )

    except ValidationError as e:
        logger.warning(f"Postback validation failed: {str(e)}")
        return web.json_response(
            {
                "ok": False,
                "error": str(e),
                "error_code": "VALIDATION_ERROR",
            },
            status=400,
        )
    except Exception as e:
        logger.error(f"Postback processing failed: {str(e)}")
        return web.json_response(
            {
                "ok": False,
                "error": "Postback processing failed",
                "error_code": "POSTBACK_ERROR",
            },
            status=500,
        )


async def health_check(request: web.Request) -> web.Response:
    """
    Health check endpoint for monitoring.

    GET /health

    Returns:
    {
        "ok": true,
        "status": "healthy"
    }
    """
    return web.json_response(
        {
            "ok": True,
            "status": "healthy",
        },
        status=200,
    )


async def log_user_activity(request: web.Request) -> web.Response:
    """
    Log user activity for analytics.

    POST /api/logs
    {
        "user_id": 123,
        "action": "prediction_made",
        "metadata": {"guess": 42}
    }

    Returns:
    {
        "ok": true
    }
    """
    try:
        body = await request.json()
        user_id = int(body.get("user_id", 0))
        action = body.get("action", "")
        metadata = body.get("metadata", {})

        if not user_id or not action:
            raise ValidationError("Missing user_id or action")

        # TODO: Store activity log in database
        # For now, just log to console
        logger.info(f"User activity: {user_id} - {action} - {metadata}")

        return web.json_response(
            {
                "ok": True,
            },
            status=200,
        )

    except ValidationError as e:
        return web.json_response(
            {
                "ok": False,
                "error": str(e),
                "error_code": "VALIDATION_ERROR",
            },
            status=400,
        )
    except ValueError:
        return web.json_response(
            {
                "ok": False,
                "error": "Invalid parameters",
                "error_code": "VALIDATION_ERROR",
            },
            status=400,
        )
    except Exception as e:
        logger.error(f"Error logging activity: {str(e)}")
        return web.json_response(
            {
                "ok": False,
                "error": "Failed to log activity",
                "error_code": "LOG_ERROR",
            },
            status=500,
        )
