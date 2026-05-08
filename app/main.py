"""
FastAPI application entry point.
Configures the app with all routes, middleware, and lifecycle events.
"""

from contextlib import asynccontextmanager
from typing import AsyncGenerator

from fastapi import FastAPI
from fastapi.openapi.utils import get_openapi
from apscheduler.schedulers.asyncio import AsyncIOScheduler
from apscheduler.triggers.cron import CronTrigger

from app.config import get_settings
from app.core.database import Database
from app.core.redis import RedisManager
import app.core.redis as redis_module
from app.core.websocket import ws_manager
from app.core.middleware import setup_cors, setup_exception_handlers
import app.core.database as database_module
from app.jobs.xsmb_job import run_lottery_check
from app.jobs.tournament_job import process_tournaments


@asynccontextmanager
async def lifespan(app: FastAPI) -> AsyncGenerator[None, None]:
    """Application lifespan manager for startup and shutdown events."""
    settings = get_settings()
    print(settings.telegram_api_url)
    print(settings.database_url_async)
    print(settings.channel_id)

    # Startup: Initialize database connection
    database_module.db = Database(settings)
    await database_module.db.connect()
    app.state.db = database_module.db
    app.state.pool = database_module.db.pool
    app.state.settings = settings

    # Initialize Redis
    redis_module.redis_manager = RedisManager(settings)
    await redis_module.redis_manager.connect()
    app.state.redis = redis_module.redis_manager.client

    # Start WebSocket Pub/Sub listener
    await ws_manager.start_pubsub_listener()

    # Initialize Scheduler
    scheduler = AsyncIOScheduler()
    scheduler.add_job(
        run_lottery_check,
        CronTrigger(hour=18, minute=45, timezone="Asia/Ho_Chi_Minh"),
        id="xsmb_check",
        replace_existing=True,
    )
    scheduler.add_job(
        process_tournaments,
        CronTrigger(minute=45, timezone="Asia/Ho_Chi_Minh"),
        id="tournament_process",
        replace_existing=True,
    )
    scheduler.start()
    print(
        "Scheduler started: XSMB job scheduled for 18:45, Tournament job scheduled every hour"
    )

    yield

    # Shutdown: Close database connection
    if database_module.db:
        await database_module.db.disconnect()

    # Close Redis connection
    if redis_module.redis_manager:
        await redis_module.redis_manager.disconnect()

    # Stop WebSocket Pub/Sub listener
    await ws_manager.stop_pubsub_listener()

    scheduler.shutdown()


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
