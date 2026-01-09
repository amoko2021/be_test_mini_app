"""Logging setup with structured logging support."""

import sys

from loguru import logger

from src.core.config import settings


def setup_logging() -> None:
    """Configure structured logging with loguru."""
    # Remove default handler
    logger.remove()

    # Add new handler with custom formatting
    if settings.log_format == "json":
        # When using serialize=True, loguru handles JSON formatting automatically
        logger.add(
            sys.stdout,
            level=settings.log_level,
            serialize=True,
        )
    else:
        logger.add(
            sys.stdout,
            format="<green>{time:YYYY-MM-DD HH:mm:ss}</green> | <level>{level: <8}</level> | <cyan>{name}</cyan>:<cyan>{line}</cyan> - <level>{message}</level>",
            level=settings.log_level,
            colorize=True,
        )

    # Add file handler in production
    if settings.app_env == "production":
        if settings.log_format == "json":
            logger.add(
                "logs/app.log",
                level=settings.log_level,
                rotation="500 MB",
                retention="7 days",
                serialize=True,
            )
        else:
            logger.add(
                "logs/app.log",
                format="{time:YYYY-MM-DD HH:mm:ss} | {level: <8} | {name}:{line} - {message}",
                level=settings.log_level,
                rotation="500 MB",
                retention="7 days",
            )


# Export logger instance
__all__ = ["logger", "setup_logging"]
