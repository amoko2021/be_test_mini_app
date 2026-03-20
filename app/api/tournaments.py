"""
Tournament API routes.
"""

from typing import Annotated
from fastapi import APIRouter, Depends

from app.schemas import APIResponse
from app.schemas.tournament import (
    CurrentTournamentResponse,
    TournamentHistoryResponse,
)
from app.schemas.auth import AuthenticatedUser
from app.dependencies import TournamentServiceDep, PredictionServiceDep
from app.core.security import require_auth


router = APIRouter(tags=["tournaments"])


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
