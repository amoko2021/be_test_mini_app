"""
Tournament schemas for Pydantic models.
"""

from datetime import datetime
from typing import Optional, List
from pydantic import BaseModel, Field


class Tournament(BaseModel):
    """Tournament model."""

    id: int
    start_time: datetime
    end_time: datetime
    result: Optional[str] = None
    status: str
    created_at: datetime
    updated_at: datetime


class TournamentPrediction(BaseModel):
    """Tournament prediction model."""

    id: int
    tournament_id: int
    user_id: int
    guess_number: str
    created_at: datetime


class TournamentPredictionRequest(BaseModel):
    """Request to submit a prediction."""

    guess_number: str = Field(
        ..., min_length=1, max_length=10, description="The number you predict"
    )


class TournamentPredictionResponse(BaseModel):
    """Response after submitting a prediction."""

    id: int
    tournament_id: int
    user_id: int
    guess_number: str
    created_at: datetime


class CurrentTournamentResponse(BaseModel):
    """Response for current tournament info."""

    id: int
    start_time: datetime
    end_time: datetime
    status: str
    result: Optional[str] = None
    my_prediction: Optional[str] = None
    total_predictions: int = 0
    is_result_phase: bool = False
    minutes_remaining: int = 0


class TournamentHistoryItem(BaseModel):
    """Item in tournament history."""

    id: int
    start_time: datetime
    end_time: datetime
    result: Optional[str] = None
    status: str
    guess_number: Optional[str] = None
    is_win: bool = False
    reward_coins: float = 0


class TournamentHistoryResponse(BaseModel):
    """Response for tournament history."""

    history: List[TournamentHistoryItem]
