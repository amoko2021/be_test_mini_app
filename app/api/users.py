"""
User-related routes.
"""

from typing import Annotated, Optional
from fastapi import APIRouter, Depends

from app.schemas import (
    APIResponse,
    UserInfo,
    BankAccount,
    BankAccountUpdate,
    BalanceUpdate,
    CoinsUpdate,
    LanguageUpdate,
    TicketUpdate,
    MembershipResponse,
)
from app.schemas.auth import AuthenticatedUser
from app.dependencies import UserServiceDep, SettingsDep
from app.core.security import require_auth
from app.core.exceptions import NotFoundError

router = APIRouter(tags=["users"])


@router.get("/userInfo/{user_id}", response_model=APIResponse[UserInfo])
async def get_user_info(
    user_id: int,
    auth: Annotated[AuthenticatedUser, Depends(require_auth)],
    user_service: UserServiceDep,
) -> APIResponse:
    """Get user information by ID."""
    data = await user_service.get_user_info(user_id)
    return APIResponse(ok=True, data=data)


@router.get(
    "/check-membership/{user_id}", response_model=APIResponse[MembershipResponse]
)
async def check_membership(
    user_id: int,
    auth: Annotated[AuthenticatedUser, Depends(require_auth)],
    user_service: UserServiceDep,
    settings: SettingsDep,
    channel_id: Optional[int] = None,
) -> APIResponse:
    """
    Check if user is a member of a Telegram channel.
    If channel_id is not provided, uses the default channel_id from settings.
    """
    target_channel = channel_id or settings.channel_id
    data = await user_service.check_membership(
        user_id=user_id,
        channel_id=target_channel,
    )
    return APIResponse(ok=True, data=data)


@router.get("/bank-account/{user_id}", response_model=APIResponse[BankAccount])
async def get_bank_account(
    user_id: int,
    auth: Annotated[AuthenticatedUser, Depends(require_auth)],
    user_service: UserServiceDep,
) -> APIResponse:
    """Get user's bank account information."""
    bank_info = await user_service.get_bank_account(user_id)
    if not bank_info:
        raise NotFoundError("No bank account information available")
    return APIResponse(ok=True, data=bank_info)


@router.put("/bank-account/{user_id}", response_model=APIResponse[BankAccount])
async def update_bank_account(
    user_id: int,
    body: BankAccountUpdate,
    auth: Annotated[AuthenticatedUser, Depends(require_auth)],
    user_service: UserServiceDep,
) -> APIResponse:
    """Update user's bank account information."""
    data = await user_service.update_bank_account(
        user_id=user_id,
        bank_name=body.bankName,
        account_name=body.accountName,
        account_number=body.accountNumber,
    )
    return APIResponse(ok=True, message="Bank account updated successfully", data=data)


@router.put("/balance/{user_id}")
async def update_balance(
    user_id: int,
    body: BalanceUpdate,
    auth: Annotated[AuthenticatedUser, Depends(require_auth)],
    user_service: UserServiceDep,
    settings: SettingsDep,
) -> APIResponse:
    """Update user's balance."""
    data = await user_service.update_balance(
        user_id=user_id,
        amount=body.amount,
        channel_id=settings.channel_id,
    )
    return APIResponse(ok=True, message="Balance updated successfully", data=data)


@router.put("/coins/{user_id}")
async def update_coins(
    user_id: int,
    body: CoinsUpdate,
    auth: Annotated[AuthenticatedUser, Depends(require_auth)],
    user_service: UserServiceDep,
) -> APIResponse:
    """Update user's coins."""
    data = await user_service.update_coins(
        user_id=user_id,
        amount=body.amount,
    )
    return APIResponse(ok=True, message="Coins updated successfully", data=data)


@router.put("/language/{user_id}")
async def update_language(
    user_id: int,
    body: LanguageUpdate,
    auth: Annotated[AuthenticatedUser, Depends(require_auth)],
    user_service: UserServiceDep,
) -> APIResponse:
    """Update user's language preference."""
    data = await user_service.update_language(
        user_id=user_id,
        language=body.language,
    )
    return APIResponse(ok=True, message="Language updated successfully", data=data)


@router.post("/ticket/add/{user_id}")
async def add_ticket(
    user_id: int,
    body: TicketUpdate,
    auth: Annotated[AuthenticatedUser, Depends(require_auth)],
    user_service: UserServiceDep,
) -> APIResponse:
    """Add tickets to user (increment/decrement)."""
    data = await user_service.add_ticket(
        user_id=user_id,
        ticket=body.ticket,
    )
    return APIResponse(ok=True, message="Tickets added successfully", data=data)


@router.put("/ticket/{user_id}")
async def set_ticket(
    user_id: int,
    body: TicketUpdate,
    auth: Annotated[AuthenticatedUser, Depends(require_auth)],
    user_service: UserServiceDep,
) -> APIResponse:
    """Set user's ticket count (absolute value)."""
    data = await user_service.set_ticket(
        user_id=user_id,
        ticket=body.ticket,
    )
    return APIResponse(ok=True, message="Tickets updated successfully", data=data)
