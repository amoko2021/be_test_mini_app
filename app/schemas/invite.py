"""
Invite/referral-related schemas.
"""

from pydantic import BaseModel, Field


class InviteInfo(BaseModel):
    """Invite record information."""

    id: int = Field(..., description="Invite record ID")
    invited_user_id: int = Field(..., description="ID of invited user")
    inviter_user_id: int = Field(..., description="ID of inviter")
    rewarded: bool = Field(..., description="Whether reward was given")
    created_at: str = Field(..., description="Invite creation timestamp")
