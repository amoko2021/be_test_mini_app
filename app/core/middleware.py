"""
FastAPI middleware for CORS and global exception handling.
"""

from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse

from app.core.exceptions import AppException


def setup_cors(app: FastAPI) -> None:
    """Configure CORS middleware."""
    # Note: allow_credentials=True requires specific origins, not "*"
    # For Telegram WebApp, we allow all origins without credentials
    app.add_middleware(
        CORSMiddleware,
        allow_origins=["*"],
        allow_credentials=False,
        allow_methods=["GET", "POST", "PUT", "DELETE", "OPTIONS", "PATCH"],
        allow_headers=["*"],
        expose_headers=["*"],
    )


def setup_exception_handlers(app: FastAPI) -> None:
    """Configure global exception handlers."""

    @app.exception_handler(AppException)
    async def app_exception_handler(
        request: Request, exc: AppException
    ) -> JSONResponse:
        """Handle custom application exceptions."""
        return JSONResponse(
            status_code=exc.status_code,
            content={
                "ok": False,
                "error": exc.message,
                **({"details": exc.details} if exc.details else {}),
            },
        )

    @app.exception_handler(Exception)
    async def general_exception_handler(
        request: Request, exc: Exception
    ) -> JSONResponse:
        """Handle unexpected exceptions."""
        print(f"Unexpected error: {exc}")
        return JSONResponse(
            status_code=500,
            content={
                "ok": False,
                "error": "Internal server error",
            },
        )
