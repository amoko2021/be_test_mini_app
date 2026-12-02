"""
Postback webhook routes.
"""

from typing import Optional
from fastapi import APIRouter, Query, WebSocket, WebSocketDisconnect

from app.dependencies import PostbackServiceDep
from app.core.exceptions import ValidationError
from app.core.websocket import ws_manager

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


@router.get("/api/monetag/postback")
async def handle_monetag_postback(
    postback_service: PostbackServiceDep,
    telegram_id: str = Query(...),
    ymid: str = Query(...),
    secret: str = Query(...),
    zone_id: Optional[str] = Query(default=None),
    sub_zone_id: Optional[str] = Query(default=None),
    event_type: str = Query(default="impression"),
    reward_event_type: str = Query(default="non_valued"),
    estimated_price: Optional[str] = Query(default=None),
) -> dict:
    """
    Handle postback from Monetag rewarded ads.
    Validates secret and grants +1 prediction turn when reward_event_type == 'valued'.
    """
    try:
        telegram_id_int = int(telegram_id)
        zone_id_int = int(zone_id) if zone_id else None
        sub_zone_id_int = int(sub_zone_id) if sub_zone_id else None
        estimated_price_float = float(estimated_price) if estimated_price else 0.0
    except ValueError as e:
        raise ValidationError(f"Invalid numeric parameter: {str(e)}")

    return await postback_service.process_monetag_postback(
        telegram_id=telegram_id_int,
        ymid=ymid,
        event_type=event_type,
        reward_event_type=reward_event_type,
        zone_id=zone_id_int,
        sub_zone_id=sub_zone_id_int,
        estimated_price=estimated_price_float,
        secret=secret,
    )


@router.websocket("/ws/events")
async def events_websocket(websocket: WebSocket):
    """WebSocket endpoint for real-time backend-to-frontend events (e.g., open_predict_dialog)."""
    await ws_manager.connect(websocket)
    try:
        while True:
            await websocket.receive_text()
    except WebSocketDisconnect:
        ws_manager.disconnect(websocket)
    except Exception:
        ws_manager.disconnect(websocket)
