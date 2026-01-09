"""
Rate limiting middleware using Redis.

Implements sliding window rate limiting with per-IP and per-user tracking.
"""

import logging
from typing import Callable, Optional

from aiohttp import web

from src.core.cache import cache
from src.core.config import settings
from src.core.exceptions import RateLimitError

logger = logging.getLogger(__name__)


class RateLimiterMiddleware:
    """Middleware for rate limiting requests."""

    def __init__(self):
        """Initialize rate limiter with config from settings."""
        self.default_limit = settings.rate_limit_requests
        self.default_window = settings.rate_limit_window_seconds
        self.auth_limit = settings.rate_limit_auth_requests
        self.withdraw_limit = settings.rate_limit_withdraw_requests

    @web.middleware
    async def __call__(
        self,
        request: web.Request,
        handler: Callable,
    ) -> web.Response:
        """
        Process request with rate limiting.

        Args:
            request: HTTP request
            handler: Next handler in chain

        Returns:
            HTTP response
        """
        # Get rate limit for this route
        limit = self._get_limit_for_path(request.path)
        window = self.default_window

        # Get identifier (user ID or IP)
        identifier = await self._get_identifier(request)

        # Check rate limit
        is_allowed = await self._check_rate_limit(identifier, limit, window)

        if not is_allowed:
            logger.warning(f"Rate limit exceeded for {identifier} on {request.path}")
            raise RateLimitError(
                f"Too many requests. Max {limit} requests per {window} seconds"
            )

        # Add rate limit headers to response
        response = await handler(request)

        remaining = await self._get_remaining(identifier, limit)
        response.headers["X-RateLimit-Limit"] = str(limit)
        response.headers["X-RateLimit-Remaining"] = str(max(0, remaining))
        response.headers["X-RateLimit-Window"] = str(window)

        return response

    def _get_limit_for_path(self, path: str) -> int:
        """
        Get rate limit for a specific path.

        Args:
            path: Request path

        Returns:
            Rate limit requests per window
        """
        if path.startswith("/validate"):
            return self.auth_limit
        elif path.startswith("/withdraw"):
            return self.withdraw_limit
        else:
            return self.default_limit

    async def _get_identifier(self, request: web.Request) -> str:
        """
        Get unique identifier for rate limiting.

        Priority:
        1. User ID (if authenticated)
        2. IP address

        Args:
            request: HTTP request

        Returns:
            Unique identifier string
        """
        # Check for authenticated user
        user_id = request.get("user_id")
        if user_id:
            return f"user:{user_id}"

        # Fall back to IP address
        forwarded_for = request.headers.get("X-Forwarded-For")
        if forwarded_for:
            ip = forwarded_for.split(",")[0].strip()
        else:
            ip = request.remote or "unknown"

        return f"ip:{ip}"

    async def _check_rate_limit(
        self,
        identifier: str,
        limit: int,
        window: int,
    ) -> bool:
        """
        Check if request is within rate limit.

        Uses Redis sliding window counter. Key expires after window seconds.

        Args:
            identifier: Unique identifier (user_id or IP)
            limit: Max requests allowed
            window: Time window in seconds

        Returns:
            True if request is allowed, False if rate limited
        """
        key = f"rate_limit:{identifier}"

        # Try to increment counter
        try:
            current = await cache.incr(key)

            if current == 1:
                # First request in window, set expiry
                await cache.expire(key, window)

            return current <= limit
        except Exception as e:
            logger.error(f"Rate limit check failed: {str(e)}")
            # Fail open - allow request if Redis fails
            return True

    async def _get_remaining(self, identifier: str, limit: int) -> int:
        """
        Get remaining requests for identifier.

        Args:
            identifier: Unique identifier
            limit: Rate limit

        Returns:
            Number of remaining requests
        """
        key = f"rate_limit:{identifier}"

        try:
            current = await cache.get(key)
            if current is None:
                return limit
            return limit - int(current)
        except Exception:
            return limit
