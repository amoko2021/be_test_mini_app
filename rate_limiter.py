import time
from collections import defaultdict
from aiohttp import web


class RateLimiter:
    """
    Simple in-memory rate limiter
    For production with multiple servers, use Redis-based rate limiting
    """

    def __init__(self, requests_per_minute=60, requests_per_second=10):
        self.requests_per_minute = requests_per_minute
        self.requests_per_second = requests_per_second
        # Store: {ip: [(timestamp1, timestamp2, ...)]}
        self.requests = defaultdict(list)

    def is_allowed(self, identifier: str) -> tuple[bool, str]:
        """
        Check if request is allowed
        Returns: (is_allowed: bool, reason: str)
        """
        now = time.time()

        # Clean old requests
        self.requests[identifier] = [
            ts for ts in self.requests[identifier] if now - ts < 60
        ]

        # Check per-second limit
        recent_requests = [ts for ts in self.requests[identifier] if now - ts < 1]
        if len(recent_requests) >= self.requests_per_second:
            return (
                False,
                f"Rate limit exceeded: max {self.requests_per_second} requests per second",
            )

        # Check per-minute limit
        if len(self.requests[identifier]) >= self.requests_per_minute:
            return (
                False,
                f"Rate limit exceeded: max {self.requests_per_minute} requests per minute",
            )

        # Add current request
        self.requests[identifier].append(now)

        return True, "OK"

    def cleanup(self):
        """Periodically clean up old entries"""
        now = time.time()
        keys_to_delete = []

        for identifier, timestamps in self.requests.items():
            # Remove timestamps older than 60 seconds
            self.requests[identifier] = [ts for ts in timestamps if now - ts < 60]
            # If no recent requests, mark for deletion
            if not self.requests[identifier]:
                keys_to_delete.append(identifier)

        for key in keys_to_delete:
            del self.requests[key]


# Global rate limiter instance
rate_limiter = RateLimiter(
    requests_per_minute=120,  # 120 requests per minute per IP
    requests_per_second=20,  # 20 requests per second per IP
)


@web.middleware
async def rate_limit_middleware(request, handler):
    """
    Rate limiting middleware
    Limits requests by IP address
    """
    # Get client IP
    ip = request.headers.get("X-Forwarded-For", request.remote).split(",")[0].strip()

    # Skip rate limiting for certain endpoints (health checks, etc.)
    if request.path in ["/health", "/"]:
        return await handler(request)

    # Check rate limit
    allowed, reason = rate_limiter.is_allowed(ip)

    if not allowed:
        return web.json_response(
            {"ok": False, "error": reason, "retry_after": 60},  # seconds
            status=429,
            headers={
                "Retry-After": "60",
                "X-RateLimit-Limit": str(rate_limiter.requests_per_minute),
            },
        )

    # Set rate limit headers
    response = await handler(request)
    response.headers["X-RateLimit-Limit"] = str(rate_limiter.requests_per_minute)
    response.headers["X-RateLimit-Remaining"] = str(
        rate_limiter.requests_per_minute - len(rate_limiter.requests.get(ip, []))
    )

    return response
