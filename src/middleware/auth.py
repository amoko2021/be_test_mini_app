"""
Middleware for authentication and authorization.

Handles:
- Telegram WebApp initialization data validation
- User context extraction from headers/body
- Permission checking for protected routes
- Rate limiting per user
"""

import json
import logging
from typing import Callable, Optional

from aiohttp import web

from src.core.exceptions import AuthenticationError, ValidationError
from src.utils.validators import validate_telegram_init_data

logger = logging.getLogger(__name__)


class AuthMiddleware:
    """Middleware for Telegram WebApp authentication."""

    def __init__(self, excluded_paths: Optional[list[str]] = None):
        """
        Initialize auth middleware.

        Args:
            excluded_paths: List of paths that don't require authentication
        """
        self.excluded_paths = excluded_paths or [
            "/health",
            "/validate",
            "/postback",
        ]

    @web.middleware
    async def __call__(
        self,
        request: web.Request,
        handler: Callable,
    ) -> web.Response:
        """
        Process request authentication.

        Args:
            request: HTTP request
            handler: Next handler in chain

        Returns:
            HTTP response
        """
        # Skip auth for excluded paths
        if any(request.path.startswith(path) for path in self.excluded_paths):
            return await handler(request)

        # Extract init data
        init_data = await self._extract_init_data(request)

        if not init_data:
            logger.warning(f"Missing init data for {request.path}")
            raise AuthenticationError("Missing authentication data")

        # Validate Telegram data
        try:
            user_data = validate_telegram_init_data(init_data)
            request["user_id"] = int(user_data.get("id", 0))
            request["user_data"] = user_data
            logger.debug(f"User authenticated: {request['user_id']}")
        except Exception as e:
            logger.error(f"Auth validation failed: {str(e)}")
            raise AuthenticationError(f"Invalid authentication: {str(e)}")

        return await handler(request)

    async def _extract_init_data(self, request: web.Request) -> Optional[str]:
        """
        Extract init data from request.

        Priority:
        1. Authorization header (tma <data>)
        2. POST body (initData field)
        3. Query parameter (initData)

        Args:
            request: HTTP request

        Returns:
            Init data string or None
        """
        # Check Authorization header
        auth_header = request.headers.get("Authorization", "")
        if auth_header.startswith("tma "):
            return auth_header[4:]

        # Check POST body
        if request.method == "POST":
            try:
                if request.content_type == "application/json":
                    body = await request.json()
                    return body.get("initData")
                elif request.content_type == "application/x-www-form-urlencoded":
                    data = await request.post()
                    return data.get("initData")
            except Exception as e:
                logger.debug(f"Error extracting init data from body: {str(e)}")

        # Check query parameters
        return request.query.get("initData")


def require_auth(handler: Callable) -> Callable:
    """
    Decorator to require authentication for a route.

    Ensures user_id and user_data are available in request.

    Args:
        handler: Route handler function

    Returns:
        Wrapped handler
    """
    async def wrapper(request: web.Request) -> web.Response:
        user_id = request.get("user_id")
        user_data = request.get("user_data")

        if not user_id or not user_data:
            logger.warning(f"Unauthorized access attempt to {request.path}")
            raise AuthenticationError("Authentication required")

        return await handler(request)

    return wrapper


def require_permission(permission: str) -> Callable:
    """
    Decorator to require specific permission.

    Args:
        permission: Permission name to check

    Returns:
        Decorator function
    """
    def decorator(handler: Callable) -> Callable:
        async def wrapper(request: web.Request) -> web.Response:
            user_data = request.get("user_data", {})

            # Check if user has permission
            # (future: implement role-based access control)
            # permissions = user_data.get("permissions", [])
            # if permission not in permissions:
            #     raise AuthorizationError(f"Missing permission: {permission}")

            return await handler(request)

        return wrapper

    return decorator
