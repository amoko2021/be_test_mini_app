"""
Prediction/minigame routes.
"""

from typing import Annotated, Optional
from fastapi import APIRouter, Depends

from app.schemas import (
    APIResponse,
    PredictionRequest,
    PredictionLotoRequest,
    PredictionResponse,
)
from app.schemas.prediction import (
    TodayPrediction,
    CreatePredictionRequest,
    CreatePredictionResponse,
    PredictionCategoriesResponse,
    TotalPredictionsResponse,
)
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
    """Legacy: Create a new prediction for số đề."""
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
    """Legacy: Create a new loto prediction."""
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
    """Legacy: Get today's predictions for a user."""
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
    """Legacy: Get today's predictions for a user (returns null if none)."""
    guess = await prediction_service.get_today_prediction(user_id)
    return APIResponse(
        ok=True,
        data={
            "guess_number": guess.get("guess_number") if guess else None,
            "guess_number_loto": guess.get("guess_number_loto") if guess else None,
        },
    )


@router.get("/total-predictions", response_model=APIResponse[TotalPredictionsResponse])
async def get_total_predictions(
    prediction_service: PredictionServiceDep,
) -> APIResponse:
    """Get total number of predictions today, separated by type."""
    counts = await prediction_service.get_total_predictions_today()
    return APIResponse(ok=True, data=counts)


@router.get("/my-predictions", response_model=APIResponse[PredictionCategoriesResponse])
async def get_my_predictions(
    auth: Annotated[AuthenticatedUser, Depends(require_auth)],
    prediction_service: PredictionServiceDep,
    using_ticket: Optional[bool] = None,
) -> APIResponse:
    """Get all predictions for the authenticated user."""
    result = await prediction_service.get_user_predictions(
        auth.user_id, using_ticket=using_ticket
    )
    return APIResponse(ok=True, data=result)


@router.get(
    "/my-predictions/result", response_model=APIResponse[PredictionCategoriesResponse]
)
async def get_my_predictions_result(
    auth: Annotated[AuthenticatedUser, Depends(require_auth)],
    prediction_service: PredictionServiceDep,
    using_ticket: Optional[bool] = None,
) -> APIResponse:
    """Get all predictions for the authenticated user with win status."""
    result = await prediction_service.get_user_predictions_with_status(
        auth.user_id, using_ticket=using_ticket
    )
    return APIResponse(ok=True, data=result)


@router.post("/my-predictions", response_model=APIResponse[CreatePredictionResponse])
async def add_prediction(
    body: CreatePredictionRequest,
    auth: Annotated[AuthenticatedUser, Depends(require_auth)],
    prediction_service: PredictionServiceDep,
) -> APIResponse:
    """Add a new prediction for a category (Free)."""
    result = await prediction_service.add_prediction(
        user_id=auth.user_id,
        category=body.category,
        number=body.number,
    )
    return APIResponse(ok=True, message="Prediction added successfully", data=result)


@router.post(
    "/my-predictions/ticket", response_model=APIResponse[CreatePredictionResponse]
)
async def add_ticket_prediction(
    body: CreatePredictionRequest,
    auth: Annotated[AuthenticatedUser, Depends(require_auth)],
    prediction_service: PredictionServiceDep,
) -> APIResponse:
    """Add a new prediction for a category using a ticket."""
    result = await prediction_service.add_ticket_prediction(
        user_id=auth.user_id,
        category=body.category,
        number=body.number,
    )
    return APIResponse(ok=True, message="Prediction added successfully", data=result)


@router.delete("/my-predictions/{prediction_id}", response_model=APIResponse[dict])
async def delete_prediction(
    prediction_id: int,
    auth: Annotated[AuthenticatedUser, Depends(require_auth)],
    prediction_service: PredictionServiceDep,
) -> APIResponse:
    """Delete a prediction by ID."""
    success = await prediction_service.remove_prediction(prediction_id, auth.user_id)
    if not success:
        raise NotFoundError("Prediction not found")

    return APIResponse(
        ok=True, message="Prediction deleted successfully", data={"deleted": True}
    )
