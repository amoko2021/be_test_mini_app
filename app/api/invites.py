"""
Invite/referral routes.
"""

from typing import Annotated
from fastapi import APIRouter, Depends

from app.schemas import APIResponse, InviteInfo
from app.schemas.auth import AuthenticatedUser
from app.dependencies import InviteServiceDep
from app.core.security import require_auth

router = APIRouter(tags=["invites"])


@router.get("/invites/{user_id}", response_model=APIResponse[list[InviteInfo]])
async def get_invites(
    user_id: int,
    auth: Annotated[AuthenticatedUser, Depends(require_auth)],
    invite_service: InviteServiceDep,
) -> APIResponse:
    """Get list of users invited by this user."""
    invites = await invite_service.get_invited_users(user_id)
    return APIResponse(ok=True, data=invites, total=len(invites))
