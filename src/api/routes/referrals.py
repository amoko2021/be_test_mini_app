"""
Referral routes: manage invitations and referral rewards.
"""

import logging

from aiohttp import web

from src.core.exceptions import NotFoundError
from src.services.referral_service import referral_service

logger = logging.getLogger(__name__)


async def get_user_invites(request: web.Request) -> web.Response:
    """
    Get user's invitations and referral status.

    GET /invites/{userId}

    Returns:
    {
        "ok": true,
        "data": {
            "user_id": 123,
            "total_invites": 5,
            "rewarded_invites": 3,
            "total_earned": 3000,
            "invites": [
                {
                    "invited_user_id": 456,
                    "rewarded": true,
                    "created_at": "2024-01-10T10:00:00"
                }
            ]
        }
    }
    """
    try:
        user_id = int(request.match_info.get("userId", 0))

        if not user_id:
            raise ValueError("Invalid user ID")

        # Get invite data
        invited_users = await referral_service.get_invited_users(user_id)
        rewarded_count = await referral_service.get_rewarded_count(user_id)
        total_earned = await referral_service.get_total_earned_from_invites(user_id)

        data = {
            "user_id": user_id,
            "total_invites": len(invited_users),
            "rewarded_invites": rewarded_count,
            "total_earned": total_earned,
            "invites": [
                {
                    "invited_user_id": invite["invited_user_id"],
                    "rewarded": invite.get("rewarded", False),
                    "created_at": invite["created_at"].isoformat() if invite["created_at"] else None,
                }
                for invite in invited_users
            ],
        }

        return web.json_response(
            {
                "ok": True,
                "data": data,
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
        logger.error(f"Error getting invites: {str(e)}")
        return web.json_response(
            {
                "ok": False,
                "error": "Internal server error",
                "error_code": "INTERNAL_ERROR",
            },
            status=500,
        )


async def create_invite(request: web.Request) -> web.Response:
    """
    Create an invitation link/code.

    POST /invites
    {
        "user_id": 123
    }

    Returns:
    {
        "ok": true,
        "data": {
            "user_id": 123,
            "invite_code": "user123"
        }
    }
    """
    try:
        body = await request.json()
        user_id = int(body.get("user_id", request.get("user_id", 0)))

        if not user_id:
            raise ValueError("Invalid user ID")

        # Create invite code (format: user{id})
        invite_code = f"user{user_id}"

        # Store invite in database
        await referral_service.create_invite(user_id, user_id)

        return web.json_response(
            {
                "ok": True,
                "data": {
                    "user_id": user_id,
                    "invite_code": invite_code,
                },
            },
            status=201,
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
        logger.error(f"Error creating invite: {str(e)}")
        return web.json_response(
            {
                "ok": False,
                "error": "Failed to create invite",
                "error_code": "INVITE_ERROR",
            },
            status=500,
        )
