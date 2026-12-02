"""
Prediction/minigame-related schemas.
"""

from typing import Optional
from enum import Enum
from datetime import datetime
from pydantic import BaseModel, Field, field_validator


class PredictionCategory(str, Enum):
    """Prediction category types."""

    DB_2 = "db_2"
    LOTO_2 = "loto_2"
    DB_3 = "db_3"
    LOTO_3 = "loto_3"


class PredictionRequest(BaseModel):
    """Legacy: Request body for creating a prediction (số đề)."""

    userId: int = Field(..., description="User ID")
    guessNumber: str = Field(..., description="2-digit guess number (00-99)")

    @field_validator("guessNumber")
    @classmethod
    def validate_guess_number(cls, v: str) -> str:
        v = str(v).strip()
        if not v.isdigit() or len(v) != 2:
            raise ValueError("guessNumber must be a 2-digit number (00-99)")
        return v


class PredictionLotoRequest(BaseModel):
    """Legacy: Request body for creating a loto prediction."""

    userId: int = Field(..., description="User ID")
    guessNumber: str = Field(..., description="2-digit guess number (00-99)")

    @field_validator("guessNumber")
    @classmethod
    def validate_guess_number(cls, v: str) -> str:
        v = str(v).strip()
        if not v.isdigit() or len(v) != 2:
            raise ValueError("guessNumber must be a 2-digit number (00-99)")
        return v


class CreatePredictionRequest(BaseModel):
    """Request body for creating a prediction."""

    category: PredictionCategory = Field(..., description="Prediction category")
    number: str = Field(..., description="Predicted number (2 or 3 digits)")

    @field_validator("number")
    @classmethod
    def validate_number(cls, v: str) -> str:
        v = str(v).strip()
        if not v.isdigit() or len(v) not in [2, 3]:
            raise ValueError("Số dự đoán phải có 2 hoặc 3 chữ số")
        return v.zfill(len(v))


class DeletePredictionRequest(BaseModel):
    """Request body for deleting a prediction."""

    prediction_id: int = Field(..., description="Prediction ID to delete")


class PredictionItem(BaseModel):
    """Single prediction item."""

    id: int = Field(..., description="Prediction ID")
    number: str = Field(..., description="Predicted number")
    created_at: datetime = Field(..., description="Creation timestamp")
    updated_at: datetime = Field(..., description="Last update timestamp")


class CategoryPredictions(BaseModel):
    """Predictions for a specific category."""

    id: int = Field(..., description="Category ID (1-4)")
    title: str = Field(..., description="Category title")
    subtitle: str = Field(..., description="Category subtitle")
    count: int = Field(..., description="Number of predictions")
    max_count: int = Field(..., description="Maximum allowed predictions")
    color: str = Field(..., description="UI color theme")
    icon: str = Field(..., description="UI icon")
    numbers: list[str] = Field(..., description="List of predicted numbers")
    is_win: list[bool] = Field(
        default_factory=list, description="Win status for each number"
    )
    prediction_ids: list[int] = Field(..., description="List of prediction IDs")
    update_time: str = Field(..., description="Last update time")


class PredictionCategoriesResponse(BaseModel):
    """Response with all prediction categories."""

    categories: list[CategoryPredictions] = Field(
        ..., description="List of prediction categories"
    )


class CreatePredictionResponse(BaseModel):
    """Response after creating a prediction."""

    id: int = Field(..., description="Prediction ID")
    number: str = Field(..., description="Predicted number")
    created_at: datetime = Field(..., description="Creation timestamp")


class PredictionResponse(BaseModel):
    """Legacy prediction response for compatibility."""

    user_id: int = Field(..., description="User ID")
    guess_number: Optional[str] = Field(default=None, description="Số đề guess")
    guess_number_loto: Optional[str] = Field(default=None, description="Loto guess")
    time_guess: Optional[str] = Field(default=None, description="Guess timestamp")


class TodayPrediction(BaseModel):
    """Today's prediction for a user."""

    guess_number: Optional[str] = Field(default=None, description="Số đề guess")
    guess_number_loto: Optional[str] = Field(default=None, description="Loto guess")


class TotalPredictionsResponse(BaseModel):
    """Response for total predictions today."""

    total: int = Field(..., description="Total number of predictions today")
    total_free: int = Field(0, description="Total free (tournament) predictions")
    total_ticket: int = Field(0, description="Total ticket predictions")
