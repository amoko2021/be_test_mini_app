"""
Prediction/minigame-related schemas.
"""

from typing import Optional
from pydantic import BaseModel, Field, field_validator


class PredictionRequest(BaseModel):
    """Request body for creating a prediction (số đề)."""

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
    """Request body for creating a loto prediction."""

    userId: int = Field(..., description="User ID")
    guessNumber: str = Field(..., description="2-digit guess number (00-99)")

    @field_validator("guessNumber")
    @classmethod
    def validate_guess_number(cls, v: str) -> str:
        v = str(v).strip()
        if not v.isdigit() or len(v) != 2:
            raise ValueError("guessNumber must be a 2-digit number (00-99)")
        return v


class PredictionResponse(BaseModel):
    """Response with prediction data."""

    user_id: int = Field(..., description="User ID")
    guess_number: Optional[str] = Field(default=None, description="Số đề guess")
    guess_number_loto: Optional[str] = Field(default=None, description="Loto guess")
    time_guess: Optional[str] = Field(default=None, description="Guess timestamp")


class TodayPrediction(BaseModel):
    """Today's prediction for a user."""

    guess_number: Optional[str] = Field(default=None, description="Số đề guess")
    guess_number_loto: Optional[str] = Field(default=None, description="Loto guess")
