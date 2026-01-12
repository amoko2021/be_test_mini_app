"""
Prediction/minigame routes.
"""

from typing import Annotated
from fastapi import APIRouter, Depends

from app.schemas import APIResponse, PredictionRequest, PredictionLotoRequest, PredictionResponse
from app.schemas.prediction import TodayPrediction
from app.schemas.auth import AuthenticatedUser
from app.dependencies import PredictionServiceDep
from app.core.security import require_auth
from app.core.exceptions import NotFoundError

router = APIRouter(tags=["predictions"])


@router.post("/prediction", response_model=APIResponse[PredictionResponse])
async def create_prediction(
    body: PredictionRequest,
    auth: Annotated[AuthenticatedUser, Depends(require_auth)],
    prediction_service: PredictionServiceDep,
) -> APIResponse:
    """Create a new prediction for số đề."""
    result = await prediction_service.create_prediction(
        user_id=body.userId,
        guess_number=body.guessNumber,
    )
    return APIResponse(ok=True, message="Prediction created successfully", data=result)


@router.post("/prediction-loto", response_model=APIResponse[PredictionResponse])
async def create_prediction_loto(
    body: PredictionLotoRequest,
    auth: Annotated[AuthenticatedUser, Depends(require_auth)],
    prediction_service: PredictionServiceDep,
) -> APIResponse:
    """Create a new loto prediction."""
    result = await prediction_service.create_loto_prediction(
        user_id=body.userId,
        guess_number=body.guessNumber,
    )
    return APIResponse(ok=True, message=result.get("message", "Success"), data=result)


@router.get("/prediction/{user_id}", response_model=APIResponse[TodayPrediction])
async def get_prediction(
    user_id: int,
    auth: Annotated[AuthenticatedUser, Depends(require_auth)],
    prediction_service: PredictionServiceDep,
) -> APIResponse:
    """Get today's predictions for a user."""
    guess = await prediction_service.get_today_prediction(user_id)
    if not guess:
        raise NotFoundError("No prediction found for today")

    return APIResponse(ok=True, data=guess)


@router.get("/prediction/today/{user_id}", response_model=APIResponse[TodayPrediction])
async def get_prediction_today(
    user_id: int,
    auth: Annotated[AuthenticatedUser, Depends(require_auth)],
    prediction_service: PredictionServiceDep,
) -> APIResponse:
    """Get today's predictions for a user (returns null if none)."""
    guess = await prediction_service.get_today_prediction(user_id)
    return APIResponse(
        ok=True,
        data={
            "guess_number": guess.get("guess_number") if guess else None,
            "guess_number_loto": guess.get("guess_number_loto") if guess else None,
        },
    )
