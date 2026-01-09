"""Logging setup with structured logging support."""

import json
import sys
from typing import Any, Dict

from loguru import logger

from src.core.config import settings


def setup_logging() -> None:
    """Configure structured logging with loguru."""
    # Remove default handler
    logger.remove()

    # Add new handler with custom formatting
    if settings.log_format == "json":
        logger.add(
            sys.stdout,
            format=_json_format,
            level=settings.log_level,
            serialize=True,
        )
    else:
        logger.add(
            sys.stdout,
            format=_plain_format,
            level=settings.log_level,
            colorize=True,
        )

    # Add file handler in production
    if settings.app_env == "production":
        logger.add(
            "logs/app.log",
            format=_json_format if settings.log_format == "json" else _plain_format,
            level=settings.log_level,
            rotation="500 MB",
            retention="7 days",
            serialize=settings.log_format == "json",
        )


def _plain_format(record: Dict[str, Any]) -> str:
    """Plain text log format."""
    level = record["level"].name
    message = record["message"]
    name = record["name"]
    line = record["line"]
    return f"[{level}] {name}:{line} - {message}"


def _json_format(record: Dict[str, Any]) -> str:
    """JSON log format."""
    log_dict = {
        "timestamp": record["time"].isoformat(),
        "level": record["level"].name,
        "logger": record["name"],
        "line": record["line"],
        "message": record["message"],
        "extra": record["extra"],
    }

    # Add exception info if present
    if record["exception"]:
        log_dict["exception"] = {
            "type": record["exception"].type.__name__,
            "value": str(record["exception"].value),
            "traceback": record["exc_info"],
        }

    return json.dumps(log_dict, default=str)


# Export logger instance
__all__ = ["logger", "setup_logging"]
