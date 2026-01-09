"""
Main entry point for the refactored Telegram Mini App backend.

Runs the aiohttp web server with all configured middleware and routes.

Environment variables:
- DATABASE_URL: PostgreSQL connection URL
- REDIS_URL: Redis connection URL
- TELEGRAM_BOT_TOKEN: Telegram bot API token
- SERVER_HOST: Server host (default: 0.0.0.0)
- SERVER_PORT: Server port (default: 8000)

Usage:
    python main.py
"""

import logging
import sys
from pathlib import Path

# Add src directory to path
sys.path.insert(0, str(Path(__file__).parent))

from src.api.app import run_app
from src.core.config import settings
from src.core.logging import setup_logging

# Configure logging
setup_logging(
    level=settings.log_level,
    json_format=settings.log_json_format,
)

logger = logging.getLogger(__name__)


def main() -> None:
    """Main entry point."""
    logger.info(
        f"🚀 Starting Telegram Mini App Backend v1.0\n"
        f"📊 Environment: {settings.environment}\n"
        f"🗄️  Database: {settings.database_url[:50]}...\n"
        f"💾 Cache: {settings.redis_url[:50]}...\n"
        f"🤖 Telegram Bot: {settings.telegram_bot_token[:10]}...\n"
    )

    try:
        run_app(
            host=settings.server_host,
            port=settings.server_port,
        )
    except KeyboardInterrupt:
        logger.info("Interrupted by user")
    except Exception as e:
        logger.error(f"Failed to start application: {str(e)}")
        sys.exit(1)


if __name__ == "__main__":
    main()
