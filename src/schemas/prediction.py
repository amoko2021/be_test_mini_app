"""Prediction-related schemas."""

from datetime import datetime
from typing import Optional

from pydantic import BaseModel, Field


class PredictionCreate(BaseModel):
    """Create prediction request."""

    userId: int = Field(..., description="User ID")
    guessNumber: str = Field(..., regex=r"^\d{2}$", description="2-digit guess (00-99)")


class PredictionLotoCreate(BaseModel):
    """Create loto prediction request."""

    userId: int = Field(..., description="User ID")
    guessNumber: str = Field(..., regex=r"^\d{2}$", description="2-digit loto guess (00-99)")


class PredictionResponse(BaseModel):
    """Prediction response."""

    user_id: int
    guess_number: Optional[str] = None
    guess_number_loto: Optional[str] = None
    time_guess: Optional[datetime] = None

    class Config:
        from_attributes = True


class TodayPrediction(BaseModel):
    """Today's prediction data."""

    guess_number: Optional[str] = None
    guess_number_loto: Optional[str] = None
