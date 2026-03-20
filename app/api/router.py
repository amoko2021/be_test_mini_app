"""
Main API router that aggregates all route modules.
"""

from fastapi import APIRouter

from app.api import (
    auth,
    users,
    withdrawals,
    predictions,
    invites,
    postback,
    logs,
    jobs,
    tournaments,
)

api_router = APIRouter()

# Include all route modules
api_router.include_router(auth.router)
api_router.include_router(users.router)
api_router.include_router(withdrawals.router)
api_router.include_router(predictions.router)
api_router.include_router(invites.router)
api_router.include_router(postback.router)
api_router.include_router(logs.router)
api_router.include_router(jobs.router)
api_router.include_router(tournaments.router)
