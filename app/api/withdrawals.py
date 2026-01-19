"""
Withdrawal-related routes.
"""

from typing import Annotated
from fastapi import APIRouter, Depends

from app.schemas import (
    APIResponse,
    WithdrawRequest,
    WithdrawResponse,
    WithdrawHistoryItem,
)
from app.schemas.auth import AuthenticatedUser
from app.dependencies import WithdrawalServiceDep
from app.core.security import require_auth

router = APIRouter(tags=["withdrawals"])


@router.get(
    "/withdraw-history/{user_id}", response_model=APIResponse[list[WithdrawHistoryItem]]
)
async def get_withdraw_history(
    user_id: int,
    auth: Annotated[AuthenticatedUser, Depends(require_auth)],
    withdrawal_service: WithdrawalServiceDep,
) -> APIResponse:
    """Get withdrawal history for user."""
    history = await withdrawal_service.get_history(user_id)
    return APIResponse(ok=True, data=history, total=len(history))


@router.post("/withdraw-request", response_model=APIResponse[WithdrawResponse])
async def create_withdraw_request(
    body: WithdrawRequest,
    auth: Annotated[AuthenticatedUser, Depends(require_auth)],
    withdrawal_service: WithdrawalServiceDep,
) -> APIResponse:
    """Create a new withdrawal request."""
    bank_account = None
    if body.bank_account:
        bank_account = {
            "accountName": body.bank_account.accountName,
            "accountNumber": body.bank_account.accountNumber,
            "bankName": body.bank_account.bankName,
        }

    result = await withdrawal_service.create_withdrawal(
        user_id=body.userId,
        amount=body.amount,
        bank_account=bank_account,
    )

    return APIResponse(
        ok=True,
        message="Withdrawal request created successfully",
        data=result,
    )
