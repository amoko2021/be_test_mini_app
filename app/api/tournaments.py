"""
Tournament API routes.
"""

from typing import Annotated
from fastapi import APIRouter, Depends, WebSocket, WebSocketDisconnect

from app.schemas import APIResponse
from app.schemas.tournament import (
    CurrentTournamentResponse,
    TournamentHistoryResponse,
)
from app.schemas.auth import AuthenticatedUser
from app.dependencies import TournamentServiceDep, PredictionServiceDep
from app.core.security import require_auth
from app.core.websocket import ws_manager


router = APIRouter(tags=["tournaments"])


@router.websocket("/ws/tournaments")
@router.websocket("/tournaments/ws/tournaments")
async def tournament_websocket(websocket: WebSocket):
    """WebSocket endpoint for real-time tournament updates."""
    # Debug logging to see if request reaches here
    print(f"DEBUG: WS connection attempt from {websocket.client}")
    print(f"DEBUG: Headers: {websocket.headers}")
    
    await ws_manager.connect(websocket)
    try:
        while True:
            # Keep connection alive
            await websocket.receive_text()
    except WebSocketDisconnect:
        ws_manager.disconnect(websocket)
    except Exception:
        ws_manager.disconnect(websocket)


@router.get(
    "/tournaments/current", response_model=APIResponse[CurrentTournamentResponse]
)
async def get_current_tournament(
    auth: Annotated[AuthenticatedUser, Depends(require_auth)],
    tournament_service: TournamentServiceDep,
    prediction_service: PredictionServiceDep,
) -> APIResponse:
    """Get the currently active tournament and user's prediction."""
    result = await tournament_service.get_current_tournament(auth.user_id)

    # Get predictions in the format of /my-predictions
    predictions_data = await prediction_service.get_user_predictions(
        auth.user_id, using_ticket=False
    )
    result["my_predictions"] = predictions_data.categories

    return APIResponse(ok=True, data=result)


@router.get(
    "/tournaments/my-history", response_model=APIResponse[TournamentHistoryResponse]
)
async def get_my_history(
    auth: Annotated[AuthenticatedUser, Depends(require_auth)],
    tournament_service: TournamentServiceDep,
) -> APIResponse:
    """Get tournament history for the authenticated user."""
    history = await tournament_service.get_user_history(auth.user_id)
    return APIResponse(ok=True, data={"history": history})
