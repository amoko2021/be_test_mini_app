"""
Invite repository for referral-related database operations.
"""

from typing import Optional
from app.repositories.base import BaseRepository


class InviteRepository(BaseRepository):
    """Repository for invite/referral operations."""

    async def create(self, invited_user_id: int, inviter_user_id: int) -> None:
        """Create invite record if not exists."""
        await self.execute(
            """
            INSERT INTO invites (invited_user_id, inviter_user_id)
            VALUES ($1, $2)
            ON CONFLICT (invited_user_id) DO NOTHING
            """,
            invited_user_id,
            inviter_user_id,
        )

    async def get_by_invited_user(self, invited_user_id: int) -> Optional[dict]:
        """Get invite record by invited user ID."""
        row = await self.fetch_one(
            "SELECT * FROM invites WHERE invited_user_id = $1",
            invited_user_id,
        )
        if row:
            return dict(row)
        return None

    async def get_invited_users(self, inviter_user_id: int) -> list[dict]:
        """Get list of users invited by this user."""
        rows = await self.fetch_all(
            """
            SELECT id, invited_user_id, inviter_user_id, rewarded, created_at
            FROM invites
            WHERE inviter_user_id = $1
            ORDER BY created_at DESC
            """,
            inviter_user_id,
        )

        return [
            {
                "id": row["id"],
                "invited_user_id": row["invited_user_id"],
                "inviter_user_id": row["inviter_user_id"],
                "rewarded": row["rewarded"],
                "created_at": row["created_at"].strftime("%Y-%m-%d %H:%M:%S"),
            }
            for row in rows
        ]

    async def mark_rewarded(self, invited_user_id: int) -> None:
        """Mark invite as rewarded."""
        await self.execute(
            "UPDATE invites SET rewarded = TRUE WHERE invited_user_id = $1",
            invited_user_id,
        )

    async def is_rewarded(self, invited_user_id: int) -> bool:
        """Check if invite was already rewarded."""
        result = await self.fetch_value(
            "SELECT rewarded FROM invites WHERE invited_user_id = $1",
            invited_user_id,
        )
        return result is True
