"""
FastAPI application entry point.
Configures the app with all routes, middleware, and lifecycle events.
"""

from contextlib import asynccontextmanager
from typing import AsyncGenerator

from fastapi import FastAPI

from app.config import get_settings
from app.core.database import Database, db
from app.core.middleware import setup_cors, setup_exception_handlers
import app.core.database as database_module


@asynccontextmanager
async def lifespan(app: FastAPI) -> AsyncGenerator[None, None]:
    """Application lifespan manager for startup and shutdown events."""
    settings = get_settings()

    # Startup: Initialize database connection
    database_module.db = Database(settings)
    await database_module.db.connect()
    app.state.db = database_module.db
    app.state.pool = database_module.db.pool
    app.state.settings = settings

    yield

    # Shutdown: Close database connection
    if database_module.db:
        await database_module.db.disconnect()


def create_app() -> FastAPI:
    """Create and configure the FastAPI application."""
    settings = get_settings()

    app = FastAPI(
        title="Telegram Mini App API",
        description="Backend API for Telegram Mini App with user management, predictions, and withdrawals.",
        version="2.0.0",
        docs_url="/docs" if settings.debug else None,
        redoc_url="/redoc" if settings.debug else None,
        lifespan=lifespan,
    )

    # Setup middleware
    setup_cors(app)
    setup_exception_handlers(app)

    # Health check endpoint
    @app.get("/health")
    async def health_check():
        return {"ok": True, "status": "healthy"}

    # Import and include routers (will be added in Phase 6)
    # from app.api.router import api_router
    # app.include_router(api_router)

    return app


# Create app instance
app = create_app()


if __name__ == "__main__":
    import uvicorn

    settings = get_settings()
    uvicorn.run(
        "app.main:app",
        host=settings.host,
        port=settings.port,
        reload=settings.debug,
    )
