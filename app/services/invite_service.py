"""
Invite service for referral business logic.
"""

from app.repositories.invite_repository import InviteRepository


class InviteService:
    """Service for invite/referral operations."""

    def __init__(self, invite_repo: InviteRepository):
        self.invite_repo = invite_repo

    async def create_invite(
        self, invited_user_id: int, inviter_user_id: int
    ) -> None:
        """Create invite record."""
        if invited_user_id == inviter_user_id:
            return  # Don't allow self-invites
        await self.invite_repo.create(invited_user_id, inviter_user_id)

    async def get_invited_users(self, inviter_user_id: int) -> list[dict]:
        """Get list of users invited by this user."""
        return await self.invite_repo.get_invited_users(inviter_user_id)

    async def is_rewarded(self, invited_user_id: int) -> bool:
        """Check if invite was already rewarded."""
        return await self.invite_repo.is_rewarded(invited_user_id)
