"""
Postback webhook routes.
"""

from fastapi import APIRouter, Query

from app.dependencies import PostbackServiceDep
from app.core.exceptions import ValidationError

router = APIRouter(tags=["postback"])


@router.get("/postback")
async def handle_postback(
    postback_service: PostbackServiceDep,
    status: str = Query(...),
    trans_id: str = Query(...),
    user_id: str = Query(...),
    amount_local: str = Query(...),
    secure_hash: str = Query(...),
    subid_1: str = Query(default=None),
    subid_2: str = Query(default=None),
    amount_usd: str = Query(default=None),
    ip_click: str = Query(default=None),
    type: str = Query(default=None),
) -> dict:
    """
    Handle postback from survey platform.
    Validates secure_hash and processes transaction.
    """
    print(
        f"Postback received: trans_id={trans_id}, user_id={user_id}, amount_local={amount_local}, status={status}"
    )

    # Parse numeric values
    try:
        user_id_int = int(user_id)
        amount_float = float(amount_local)
        status_int = int(status)
        amount_usd_float = float(amount_usd) if amount_usd else 0
    except ValueError as e:
        raise ValidationError(f"Invalid numeric parameter: {str(e)}")

    result = await postback_service.process_postback(
        trans_id=trans_id,
        user_id=user_id_int,
        amount_local=amount_float,
        status=status_int,
        postback_type=type,
        amount_usd=amount_usd_float,
        secure_hash=secure_hash,
    )

    return result
