"""
Main application factory and route configuration.

Creates and configures the aiohttp web application with:
- Middleware stack (auth, error handling, rate limiting, request ID)
- API routes (all endpoints)
- Startup/shutdown handlers
"""

import logging
from typing import Optional

from aiohttp import web

from src.api.routes import auth, banking, predictions, referrals, users, webhooks
from src.core.config import settings
from src.core.database import db
from src.core.cache import cache
from src.core.logging import logger, setup_logging
from src.middleware.auth import AuthMiddleware
from src.middleware.error_handler import ErrorHandlerMiddleware
from src.middleware.rate_limiter import RateLimiterMiddleware
from src.middleware.request_id import RequestIDMiddleware


def create_app() -> web.Application:
    """
    Create and configure the aiohttp web application.

    Returns:
        Configured web.Application instance
    """
    app = web.Application(
        middlewares=[
            RequestIDMiddleware(),
            ErrorHandlerMiddleware(),
            AuthMiddleware(),
            RateLimiterMiddleware(),
        ]
    )

    # Startup and shutdown handlers
    app.on_startup.append(on_startup)
    app.on_shutdown.append(on_shutdown)

    # Setup routes
    setup_routes(app)

    return app


def setup_routes(app: web.Application) -> None:
    """
    Configure all API routes.

    Args:
        app: Web application instance
    """
    # Auth routes
    app.router.add_post("/validate", auth.validate_init_data)

    # User routes
    app.router.add_get("/userInfo/{userId}", users.get_user_info)
    app.router.add_put("/balance/{userId}", users.update_balance)

    # Banking routes
    app.router.add_get("/bank-account/{userId}", banking.get_bank_account)
    app.router.add_put("/bank-account/{userId}", banking.update_bank_account)
    app.router.add_post("/withdraw-request", banking.create_withdrawal_request)
    app.router.add_get("/withdraw-history/{userId}", banking.get_withdrawal_history)

    # Prediction routes
    app.router.add_post("/prediction", predictions.create_prediction)
    app.router.add_post("/prediction-loto", predictions.update_loto_guess)
    app.router.add_get("/prediction/{userId}", predictions.get_user_predictions)
    app.router.add_get("/prediction/today/{userId}", predictions.get_today_prediction)

    # Referral routes
    app.router.add_get("/invites/{userId}", referrals.get_user_invites)
    app.router.add_post("/invites", referrals.create_invite)

    # Webhook routes
    app.router.add_get("/postback", webhooks.handle_postback)
    app.router.add_get("/health", webhooks.health_check)
    app.router.add_post("/api/logs", webhooks.log_user_activity)

    logger.info("Routes configured successfully")


async def on_startup(app: web.Application) -> None:
    """
    Handle application startup.

    Initializes:
    - Database connection pool
    - Cache connection
    - Services
    - Logging

    Args:
        app: Web application instance
    """
    logger.info("🚀 Starting application...")

    try:
        # Initialize database
        await db.init()
        logger.info("✅ Database pool initialized")

        # Initialize cache
        await cache.init()
        logger.info("✅ Cache initialized")

        logger.info("✅ Application startup complete")

    except Exception as e:
        logger.error(f"❌ Startup failed: {str(e)}")
        raise


async def on_shutdown(app: web.Application) -> None:
    """
    Handle application shutdown.

    Cleans up:
    - Database connections
    - Cache connections
    - Any remaining tasks

    Args:
        app: Web application instance
    """
    logger.info("🛑 Shutting down application...")

    try:
        # Close database connections
        await db.close()
        logger.info("✅ Database connections closed")

        # Close cache connection
        await cache.close()
        logger.info("✅ Cache connection closed")

        logger.info("✅ Application shutdown complete")

    except Exception as e:
        logger.error(f"❌ Shutdown error: {str(e)}")


def run_app(host: str = "0.0.0.0", port: int = 8000) -> None:
    """
    Run the web application.

    Args:
        host: Host to bind to
        port: Port to listen on
    """
    # Setup logging first
    setup_logging()
    
    app = create_app()

    logger.info(f"🌐 Starting server on {host}:{port}")
    web.run_app(app, host=host, port=port)


if __name__ == "__main__":
    run_app(
        host=settings.server_host,
        port=settings.server_port,
    )
