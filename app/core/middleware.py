"""
FastAPI middleware for CORS and global exception handling.
"""

from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from uvicorn.middleware.proxy_headers import ProxyHeadersMiddleware
from fastapi.responses import JSONResponse

from app.core.exceptions import AppException


def setup_cors(app: FastAPI) -> None:
    """Configure CORS middleware and proxy headers."""
    # Use a broad regex for origins to avoid WebSocket 403 issues in some environments
    app.add_middleware(
        CORSMiddleware,
        allow_origin_regex=".*",
        allow_credentials=False,
        allow_methods=["*"],
        allow_headers=["*"],
    )
    
    # Add ProxyHeadersMiddleware to handle X-Forwarded-For etc.
    app.add_middleware(ProxyHeadersMiddleware, trusted_hosts="*")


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
