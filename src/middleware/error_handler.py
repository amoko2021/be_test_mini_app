"""
Error handling middleware for centralized exception conversion.

Converts all exceptions to standardized API responses with proper HTTP status codes.
"""

import json
import logging
import traceback
from typing import Callable

from aiohttp import web

from src.core.exceptions import ApplicationError
from src.schemas.common import ErrorResponse

logger = logging.getLogger(__name__)


class ErrorHandlerMiddleware:
    """Middleware for handling exceptions and returning standardized error responses."""

    @web.middleware
    async def __call__(
        self,
        request: web.Request,
        handler: Callable,
    ) -> web.Response:
        """
        Process request and handle exceptions.

        Args:
            request: HTTP request
            handler: Next handler in chain

        Returns:
            HTTP response
        """
        try:
            return await handler(request)
        except web.HTTPException:
            # Let aiohttp handle HTTP exceptions
            raise
        except ApplicationError as e:
            logger.warning(f"Application error in {request.path}: {str(e)}")
            return self._error_response(str(e), e.status_code, e.error_code)
        except ValueError as e:
            logger.warning(f"Validation error in {request.path}: {str(e)}")
            return self._error_response(str(e), 400, "VALIDATION_ERROR")
        except Exception as e:
            logger.error(
                f"Unexpected error in {request.path}: {str(e)}\n{traceback.format_exc()}"
            )
            return self._error_response(
                "Internal server error",
                500,
                "INTERNAL_ERROR",
            )

    @staticmethod
    def _error_response(
        message: str,
        status_code: int,
        error_code: str,
    ) -> web.Response:
        """
        Create standardized error response.

        Args:
            message: Error message
            status_code: HTTP status code
            error_code: Application error code

        Returns:
            JSON response
        """
        error_response = {
            "ok": False,
            "error": message,
            "error_code": error_code,
            "status_code": status_code,
        }

        return web.json_response(error_response, status=status_code)
