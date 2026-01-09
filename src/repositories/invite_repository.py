"""Invite/referral repository."""

from typing import List, Optional

from asyncpg import Record

from src.core.database import db
from src.core.logging import logger
from src.repositories.base import BaseRepository


class InviteRepository(BaseRepository):
    """Repository for invite/referral operations."""

    def __init__(self):
        """Initialize invite repository."""
        super().__init__("invites")

    async def get_invite(self, invited_user_id: int) -> Optional[Record]:
        """Get invite record for a user.

        Args:
            invited_user_id: Telegram user ID of invited user

        Returns:
            Invite record or None
        """
        query = "SELECT * FROM invites WHERE invited_user_id = $1"
        return await db.fetchrow(query, invited_user_id)

    async def create_invite(
        self,
        invited_user_id: int,
        inviter_user_id: int,
    ) -> Record:
        """Create a new invite record.

        Args:
            invited_user_id: User being invited
            inviter_user_id: User doing the inviting

        Returns:
            Created invite record
        """
        query = (
            "INSERT INTO invites (invited_user_id, inviter_user_id, rewarded) "
            "VALUES ($1, $2, FALSE) "
            "ON CONFLICT (invited_user_id) DO NOTHING "
            "RETURNING *"
        )
        result = await db.fetchrow(query, invited_user_id, inviter_user_id)
        if result:
            logger.info(f"Created invite: {invited_user_id} invited by {inviter_user_id}")
        return result

    async def mark_rewarded(self, invited_user_id: int) -> Optional[Record]:
        """Mark invite as rewarded.

        Args:
            invited_user_id: Invited user ID

        Returns:
            Updated invite record
        """
        query = (
            "UPDATE invites SET rewarded = TRUE "
            "WHERE invited_user_id = $1 RETURNING *"
        )
        result = await db.fetchrow(query, invited_user_id)
        if result:
            logger.info(f"Marked invite {invited_user_id} as rewarded")
        return result

    async def get_invited_users(self, inviter_user_id: int) -> List[Record]:
        """Get list of users invited by a specific user.

        Args:
            inviter_user_id: ID of the inviter

        Returns:
            List of invited users
        """
        query = (
            "SELECT * FROM invites WHERE inviter_user_id = $1 "
            "ORDER BY created_at DESC"
        )
        return await db.fetch(query, inviter_user_id)

    async def get_rewarded_invites(self, inviter_user_id: int) -> List[Record]:
        """Get rewarded invites for a user.

        Args:
            inviter_user_id: ID of the inviter

        Returns:
            List of rewarded invites
        """
        query = (
            "SELECT * FROM invites WHERE inviter_user_id = $1 AND rewarded = TRUE "
            "ORDER BY created_at DESC"
        )
        return await db.fetch(query, inviter_user_id)

    async def count_invites(self, inviter_user_id: int) -> int:
        """Count total invites for a user.

        Args:
            inviter_user_id: ID of the inviter

        Returns:
            Number of invites
        """
        count = await self.count("inviter_user_id = $1", [inviter_user_id])
        return count

    async def count_rewarded_invites(self, inviter_user_id: int) -> int:
        """Count rewarded invites for a user.

        Args:
            inviter_user_id: ID of the inviter

        Returns:
            Number of rewarded invites
        """
        query = (
            "SELECT COUNT(*) as count FROM invites "
            "WHERE inviter_user_id = $1 AND rewarded = TRUE"
        )
        result = await db.fetchval(query, inviter_user_id)
        return result or 0


# Global instance
invite_repo = InviteRepository()
