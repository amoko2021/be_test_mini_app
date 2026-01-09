"""
User routes: get user info, balance, and account details.
"""

import logging

from aiohttp import web

from src.core.exceptions import NotFoundError
from src.middleware.auth import require_auth
from src.services.user_service import user_service

logger = logging.getLogger(__name__)


async def get_user_info(request: web.Request) -> web.Response:
    """
    Get current user information.

    GET /userInfo/{userId}

    Returns:
    {
        "ok": true,
        "data": {
            "user_id": 123,
            "balance": 50000,
            "bank_account": "Name - Account - Bank",
            "created_at": "2024-01-01T00:00:00",
            "updated_at": "2024-01-15T12:00:00"
        }
    }
    """
    try:
        # Get user ID from path or auth context
        user_id = int(request.match_info.get("userId", request.get("user_id", 0)))

        if not user_id:
            raise ValueError("Invalid user ID")

        # Get user from service (with cache)
        user = await user_service.get_user(user_id)

        if not user:
            raise NotFoundError(f"User {user_id} not found")

        response_data = {
            "user_id": user_id,
            "balance": user["balance"],
            "bank_account": user.get("bank_account"),
            "created_at": user["created_at"].isoformat() if user["created_at"] else None,
            "updated_at": user["updated_at"].isoformat() if user["updated_at"] else None,
        }

        return web.json_response(
            {
                "ok": True,
                "data": response_data,
            },
            status=200,
        )

    except NotFoundError as e:
        return web.json_response(
            {
                "ok": False,
                "error": str(e),
                "error_code": "NOT_FOUND",
            },
            status=404,
        )
    except ValueError as e:
        return web.json_response(
            {
                "ok": False,
                "error": "Invalid user ID",
                "error_code": "VALIDATION_ERROR",
            },
            status=400,
        )
    except Exception as e:
        logger.error(f"Error getting user info: {str(e)}")
        return web.json_response(
            {
                "ok": False,
                "error": "Internal server error",
                "error_code": "INTERNAL_ERROR",
            },
            status=500,
        )


async def update_balance(request: web.Request) -> web.Response:
    """
    Update user balance (admin/system only).

    PUT /balance/{userId}
    {
        "amount": 5000,
        "action": "add" | "subtract",
        "reason": "optional reason"
    }

    Returns:
    {
        "ok": true,
        "data": {
            "user_id": 123,
            "new_balance": 55000
        }
    }
    """
    try:
        user_id = int(request.match_info.get("userId", 0))
        body = await request.json()

        amount = int(body.get("amount", 0))
        action = body.get("action", "add")

        if not user_id or not amount or amount <= 0:
            raise ValueError("Invalid parameters")

        if action == "add":
            new_balance = await user_service.add_balance(user_id, amount)
        elif action == "subtract":
            new_balance = await user_service.subtract_balance(user_id, amount)
        else:
            raise ValueError("Invalid action")

        return web.json_response(
            {
                "ok": True,
                "data": {
                    "user_id": user_id,
                    "new_balance": new_balance,
                },
            },
            status=200,
        )

    except ValueError as e:
        return web.json_response(
            {
                "ok": False,
                "error": str(e),
                "error_code": "VALIDATION_ERROR",
            },
            status=400,
        )
    except Exception as e:
        logger.error(f"Error updating balance: {str(e)}")
        return web.json_response(
            {
                "ok": False,
                "error": "Failed to update balance",
                "error_code": "BALANCE_ERROR",
            },
            status=500,
        )
