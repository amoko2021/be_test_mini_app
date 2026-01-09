"""
Request ID middleware for request tracing and correlation.

Generates or extracts X-Request-ID header for tracking requests through logs.
"""

import logging
import uuid
from typing import Callable

from aiohttp import web

logger = logging.getLogger(__name__)


class RequestIDMiddleware:
    """Middleware for request ID generation and tracking."""

    @staticmethod
    @web.middleware
    async def __call__(
        request: web.Request,
        handler: Callable,
    ) -> web.Response:
        """
        Add request ID to request and response.

        Args:
            request: HTTP request
            handler: Next handler in chain

        Returns:
            HTTP response with X-Request-ID header
        """
        # Extract existing request ID or generate new one
        request_id = request.headers.get(
            "X-Request-ID",
            str(uuid.uuid4()),
        )

        # Add to request for use in handlers
        request["request_id"] = request_id

        # Log request start
        logger.debug(
            f"[{request_id}] {request.method} {request.path} "
            f"from {request.remote}"
        )

        try:
            response = await handler(request)
        except Exception as e:
            logger.error(
                f"[{request_id}] {request.method} {request.path} "
                f"failed with {type(e).__name__}: {str(e)}"
            )
            raise

        # Add request ID to response headers
        response.headers["X-Request-ID"] = request_id

        # Log response
        logger.debug(
            f"[{request_id}] {request.method} {request.path} "
            f"returned {response.status}"
        )

        return response
