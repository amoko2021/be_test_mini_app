"""
Banking routes: manage bank accounts, withdrawals, and transaction history.
"""

import logging

from aiohttp import web

from src.core.exceptions import NotFoundError, ValidationError, InsufficientBalanceError
from src.services.user_service import user_service
from src.utils.parsers import parse_bank_info, format_bank_info

logger = logging.getLogger(__name__)


async def get_bank_account(request: web.Request) -> web.Response:
    """
    Get user's bank account information.

    GET /bank-account/{userId}

    Returns:
    {
        "ok": true,
        "data": {
            "user_id": 123,
            "account_name": "John Doe",
            "account_number": "1234567890",
            "bank_name": "Vietcombank"
        }
    }
    """
    try:
        user_id = int(request.match_info.get("userId", 0))

        if not user_id:
            raise ValueError("Invalid user ID")

        # Get bank account from service (with cache)
        bank_info = await user_service.get_bank_account(user_id)

        if not bank_info:
            return web.json_response(
                {
                    "ok": True,
                    "data": {
                        "user_id": user_id,
                        "account_name": None,
                        "account_number": None,
                        "bank_name": None,
                    },
                },
                status=200,
            )

        # Parse bank info string
        parsed = parse_bank_info(bank_info)

        return web.json_response(
            {
                "ok": True,
                "data": {
                    "user_id": user_id,
                    "account_name": parsed.get("accountName"),
                    "account_number": parsed.get("accountNumber"),
                    "bank_name": parsed.get("bankName"),
                },
            },
            status=200,
        )

    except ValueError:
        return web.json_response(
            {
                "ok": False,
                "error": "Invalid user ID",
                "error_code": "VALIDATION_ERROR",
            },
            status=400,
        )
    except Exception as e:
        logger.error(f"Error getting bank account: {str(e)}")
        return web.json_response(
            {
                "ok": False,
                "error": "Internal server error",
                "error_code": "INTERNAL_ERROR",
            },
            status=500,
        )


async def update_bank_account(request: web.Request) -> web.Response:
    """
    Update user's bank account information.

    PUT /bank-account/{userId}
    {
        "account_name": "John Doe",
        "account_number": "1234567890",
        "bank_name": "Vietcombank"
    }

    Returns:
    {
        "ok": true,
        "data": {
            "user_id": 123
        }
    }
    """
    try:
        user_id = int(request.match_info.get("userId", 0))
        body = await request.json()

        account_name = body.get("account_name", "").strip()
        account_number = body.get("account_number", "").strip()
        bank_name = body.get("bank_name", "").strip()

        if not user_id or not account_name or not account_number or not bank_name:
            raise ValidationError("Missing required fields")

        # Format bank info string
        bank_info = format_bank_info(account_name, account_number, bank_name)

        # Update in service
        await user_service.update_bank_account(user_id, bank_info)

        logger.info(f"Bank account updated for user {user_id}")

        return web.json_response(
            {
                "ok": True,
                "data": {
                    "user_id": user_id,
                },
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
                "error": "Invalid user ID",
                "error_code": "VALIDATION_ERROR",
            },
            status=400,
        )
    except Exception as e:
        logger.error(f"Error updating bank account: {str(e)}")
        return web.json_response(
            {
                "ok": False,
                "error": "Failed to update bank account",
                "error_code": "BANK_ERROR",
            },
            status=500,
        )


async def create_withdrawal_request(request: web.Request) -> web.Response:
    """
    Create a withdrawal request.

    POST /withdraw-request
    {
        "user_id": 123,
        "amount": 50000
    }

    Returns:
    {
        "ok": true,
        "data": {
            "request_id": "uuid",
            "user_id": 123,
            "amount": 50000,
            "status": "pending"
        }
    }
    """
    try:
        body = await request.json()
        user_id = int(body.get("user_id", request.get("user_id", 0)))
        amount = int(body.get("amount", 0))

        if not user_id or amount <= 0:
            raise ValidationError("Invalid user_id or amount")

        # Check balance
        user = await user_service.get_user(user_id)
        if not user:
            raise NotFoundError(f"User {user_id} not found")

        if user["balance"] < amount:
            raise InsufficientBalanceError(
                f"Insufficient balance. Required: {amount}, Available: {user['balance']}"
            )

        # TODO: Create withdrawal request in database
        # For now, return placeholder response

        return web.json_response(
            {
                "ok": True,
                "data": {
                    "user_id": user_id,
                    "amount": amount,
                    "status": "pending",
                },
            },
            status=201,
        )

    except (ValidationError, NotFoundError, InsufficientBalanceError) as e:
        status = 400 if isinstance(e, ValidationError) else (404 if isinstance(e, NotFoundError) else 402)
        error_code = "VALIDATION_ERROR" if isinstance(e, ValidationError) else (
            "NOT_FOUND" if isinstance(e, NotFoundError) else "INSUFFICIENT_BALANCE"
        )
        return web.json_response(
            {
                "ok": False,
                "error": str(e),
                "error_code": error_code,
            },
            status=status,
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
        logger.error(f"Error creating withdrawal request: {str(e)}")
        return web.json_response(
            {
                "ok": False,
                "error": "Failed to create withdrawal request",
                "error_code": "WITHDRAWAL_ERROR",
            },
            status=500,
        )


async def get_withdrawal_history(request: web.Request) -> web.Response:
    """
    Get user's withdrawal history.

    GET /withdraw-history/{userId}

    Returns:
    {
        "ok": true,
        "data": {
            "withdrawals": [
                {
                    "request_id": "uuid",
                    "amount": 50000,
                    "status": "completed",
                    "created_at": "2024-01-15T10:00:00"
                }
            ]
        }
    }
    """
    try:
        user_id = int(request.match_info.get("userId", 0))

        if not user_id:
            raise ValueError("Invalid user ID")

        # TODO: Get withdrawal history from repository
        # For now, return empty list

        return web.json_response(
            {
                "ok": True,
                "data": {
                    "user_id": user_id,
                    "withdrawals": [],
                },
            },
            status=200,
        )

    except ValueError:
        return web.json_response(
            {
                "ok": False,
                "error": "Invalid user ID",
                "error_code": "VALIDATION_ERROR",
            },
            status=400,
        )
    except Exception as e:
        logger.error(f"Error getting withdrawal history: {str(e)}")
        return web.json_response(
            {
                "ok": False,
                "error": "Internal server error",
                "error_code": "INTERNAL_ERROR",
            },
            status=500,
        )
