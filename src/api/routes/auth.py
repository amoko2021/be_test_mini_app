"""
Auth routes: validate and authenticate users.
"""

import logging
from typing import Optional

from aiohttp import web

from src.core.exceptions import ValidationError
from src.schemas.auth import ValidateRequest, ValidateResponse
from src.schemas.common import APIResponse
from src.services.user_service import user_service
from src.utils.validators import validate_telegram_init_data

logger = logging.getLogger(__name__)


async def validate_init_data(request: web.Request) -> web.Response:
    """
    Validate Telegram WebApp initialization data.

    POST /validate
    {
        "initData": "query_id=AAH...&user={...}&auth_date=..."
    }

    Returns:
    {
        "ok": true,
        "data": {
            "user": {...},
            "auth_date": 1234567890
        }
    }
    """
    try:
        # Parse request
        body = await request.json()
        init_data = body.get("initData")

        if not init_data:
            raise ValidationError("Missing initData")

        # Validate Telegram data (HMAC-SHA256)
        user_data = validate_telegram_init_data(init_data)

        # Create or get user
        user_id = int(user_data.get("id", 0))
        user = await user_service.create_or_get_user(user_id)

        logger.info(f"User {user_id} validated")

        response_data = {
            "user_id": user_id,
            "user_data": user_data,
            "username": user_data.get("username"),
            "first_name": user_data.get("first_name"),
            "last_name": user_data.get("last_name"),
            "balance": user["balance"],
            "created_at": user["created_at"].isoformat() if user["created_at"] else None,
        }

        return web.json_response(
            {
                "ok": True,
                "data": response_data,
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
    except Exception as e:
        logger.error(f"Validation failed: {str(e)}")
        return web.json_response(
            {
                "ok": False,
                "error": "Validation failed",
                "error_code": "AUTH_ERROR",
            },
            status=401,
        )
