"""Referral service for invitation rewards."""

from asyncpg import Record

from src.core.logging import logger
from src.repositories.invite_repository import invite_repo
from src.services.user_service import user_service


class ReferralService:
    """Service for referral operations."""

    INVITE_REWARD = 1000  # VNĐ

    async def create_invite(
        self,
        invited_user_id: int,
        inviter_user_id: int,
    ) -> Record:
        """Create a new invitation.

        Args:
            invited_user_id: User being invited
            inviter_user_id: User doing the inviting

        Returns:
            Created invite record
        """
        invite = await invite_repo.create_invite(invited_user_id, inviter_user_id)
        logger.info(f"Created invite: {invited_user_id} -> {inviter_user_id}")
        return invite

    async def process_reward(self, user_id: int) -> bool:
        """Process referral reward if user qualifies.

        Called when user makes their first prediction.

        Args:
            user_id: Newly rewarded user's ID

        Returns:
            True if reward was given
        """
        # Get invite record
        invite = await invite_repo.get_invite(user_id)

        if not invite or invite["rewarded"]:
            return False

        inviter_id = invite["inviter_user_id"]

        # Don't reward self-invites
        if inviter_id == user_id:
            return False

        # Add reward to inviter
        await user_service.add_balance(inviter_id, self.INVITE_REWARD)

        # Mark as rewarded
        await invite_repo.mark_rewarded(user_id)

        logger.info(
            f"Processed referral reward: {inviter_id} gets "
            f"{self.INVITE_REWARD} VNĐ from {user_id}"
        )

        return True

    async def get_invited_users(self, inviter_user_id: int) -> list:
        """Get list of users invited by someone.

        Args:
            inviter_user_id: ID of the inviter

        Returns:
            List of invited users
        """
        return await invite_repo.get_invited_users(inviter_user_id)

    async def get_rewarded_count(self, inviter_user_id: int) -> int:
        """Get count of rewarded invites.

        Args:
            inviter_user_id: ID of the inviter

        Returns:
            Number of rewarded invites
        """
        return await invite_repo.count_rewarded_invites(inviter_user_id)

    async def get_total_earned_from_invites(self, inviter_user_id: int) -> float:
        """Calculate total earned from invites.

        Args:
            inviter_user_id: ID of the inviter

        Returns:
            Total earned amount
        """
        rewarded_count = await self.get_rewarded_count(inviter_user_id)
        return rewarded_count * self.INVITE_REWARD


# Global instance
referral_service = ReferralService()
