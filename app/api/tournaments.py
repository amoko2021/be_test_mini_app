"""
Tournament API routes.
"""

from typing import Annotated
from fastapi import APIRouter, Depends

from app.schemas import APIResponse
from app.schemas.tournament import (
    TournamentPredictionRequest,
    TournamentPredictionResponse,
    CurrentTournamentResponse,
    TournamentHistoryResponse,
)
from app.schemas.auth import AuthenticatedUser
from app.dependencies import TournamentServiceDep
from app.core.security import require_auth


router = APIRouter(tags=["tournaments"])


@router.get(
    "/tournaments/current", response_model=APIResponse[CurrentTournamentResponse]
)
async def get_current_tournament(
    auth: Annotated[AuthenticatedUser, Depends(require_auth)],
    tournament_service: TournamentServiceDep,
) -> APIResponse:
    """Get the currently active tournament and user's prediction."""
    result = await tournament_service.get_current_tournament(auth.user_id)
    return APIResponse(ok=True, data=result)


@router.post(
    "/tournaments/predict", response_model=APIResponse[TournamentPredictionResponse]
)
async def add_prediction(
    body: TournamentPredictionRequest,
    auth: Annotated[AuthenticatedUser, Depends(require_auth)],
    tournament_service: TournamentServiceDep,
) -> APIResponse:
    """Submit a prediction for the current tournament."""
    result = await tournament_service.add_prediction(
        user_id=auth.user_id,
        guess_number=body.guess_number,
    )
    return APIResponse(
        ok=True, message="Prediction submitted successfully", data=result
    )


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
