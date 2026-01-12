"""
FastAPI application entry point.
Configures the app with all routes, middleware, and lifecycle events.
"""

from contextlib import asynccontextmanager
from typing import AsyncGenerator

from fastapi import FastAPI
from fastapi.openapi.utils import get_openapi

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

    def custom_openapi():
        if app.openapi_schema:
            return app.openapi_schema
        openapi_schema = get_openapi(
            title=app.title,
            version=app.version,
            description=app.description,
            routes=app.routes,
        )
        if "components" not in openapi_schema:
            openapi_schema["components"] = {}
        if "securitySchemes" not in openapi_schema["components"]:
            openapi_schema["components"]["securitySchemes"] = {}
        openapi_schema["components"]["securitySchemes"]["tma"] = {
            "type": "apiKey",
            "in": "header",
            "name": "Authorization",
            "description": "Telegram Mini App initData. Format: tma <initData>",
        }
        app.openapi_schema = openapi_schema
        return app.openapi_schema

    app.openapi = custom_openapi

    # Setup middleware
    setup_cors(app)
    setup_exception_handlers(app)

    # Health check endpoint
    @app.get("/health")
    async def health_check():
        return {"ok": True, "status": "healthy"}

    # Include API routers
    from app.api.router import api_router

    app.include_router(api_router)

    return app


# Lazy app creation - only create when accessed
# This allows importing create_app without requiring env vars
_app = None


def get_app() -> FastAPI:
    """Get or create the FastAPI application instance."""
    global _app
    if _app is None:
        _app = create_app()
    return _app


# Module-level app for uvicorn (created lazily on first request)


def __getattr__(name: str):
    """Lazy module attribute access for 'app'."""
    if name == "app":
        return get_app()
    raise AttributeError(f"module {__name__!r} has no attribute {name!r}")


if __name__ == "__main__":
    import uvicorn

    settings = get_settings()
    uvicorn.run(
        "app.main:get_app",
        host=settings.host,
        port=settings.port,
        reload=settings.debug,
        factory=True,
    )
