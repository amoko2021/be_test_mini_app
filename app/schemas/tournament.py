"""
Tournament schemas for Pydantic models.
"""

from datetime import datetime
from typing import Optional, List, Dict, Any
from pydantic import BaseModel, Field
from app.schemas.prediction import CategoryPredictions


class Tournament(BaseModel):
    """Tournament model."""

    id: int
    start_time: datetime
    end_time: datetime
    result: Optional[str] = None
    status: str
    created_at: datetime
    updated_at: datetime


class CurrentTournamentResponse(BaseModel):
    """Response for current tournament info."""

    id: int
    start_time: datetime
    end_time: datetime
    status: str
    full_result: Optional[Dict[str, Any]] = None
    my_predictions: List[CategoryPredictions] = Field(default_factory=list)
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
