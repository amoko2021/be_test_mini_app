"""Custom exception classes for the application."""


class ApplicationError(Exception):
    """Base exception for all application errors."""

    def __init__(self, message: str, code: str = "ERROR", status_code: int = 500):
        """Initialize exception.

        Args:
            message: Error message
            code: Error code identifier
            status_code: HTTP status code
        """
        self.message = message
        self.code = code
        self.status_code = status_code
        super().__init__(message)


class ValidationError(ApplicationError):
    """Raised when input validation fails."""

    def __init__(self, message: str, field: str = None):
        """Initialize validation error.

        Args:
            message: Error message
            field: Field that failed validation
        """
        self.field = field
        super().__init__(message, code="VALIDATION_ERROR", status_code=400)


class AuthenticationError(ApplicationError):
    """Raised when authentication fails."""

    def __init__(self, message: str = "Authentication failed"):
        super().__init__(message, code="AUTH_ERROR", status_code=401)


class AuthorizationError(ApplicationError):
    """Raised when authorization fails."""

    def __init__(self, message: str = "Insufficient permissions"):
        super().__init__(message, code="FORBIDDEN", status_code=403)


class NotFoundError(ApplicationError):
    """Raised when resource is not found."""

    def __init__(self, resource: str, identifier: str = None):
        message = f"{resource} not found"
        if identifier:
            message += f" (ID: {identifier})"
        super().__init__(message, code="NOT_FOUND", status_code=404)


class ConflictError(ApplicationError):
    """Raised when resource already exists or conflicts."""

    def __init__(self, message: str, code: str = "CONFLICT"):
        super().__init__(message, code=code, status_code=409)


class InsufficientBalanceError(ApplicationError):
    """Raised when user has insufficient balance."""

    def __init__(self, balance: float, required: float):
        message = f"Insufficient balance. Have {balance}, need {required}"
        super().__init__(message, code="INSUFFICIENT_BALANCE", status_code=400)


class WithdrawalError(ApplicationError):
    """Raised when withdrawal operation fails."""

    def __init__(self, message: str):
        super().__init__(message, code="WITHDRAWAL_ERROR", status_code=400)


class DatabaseError(ApplicationError):
    """Raised when database operation fails."""

    def __init__(self, message: str):
        super().__init__(message, code="DATABASE_ERROR", status_code=500)


class ExternalServiceError(ApplicationError):
    """Raised when external service call fails."""

    def __init__(self, service: str, message: str = None):
        msg = f"{service} error"
        if message:
            msg += f": {message}"
        super().__init__(msg, code="EXTERNAL_SERVICE_ERROR", status_code=502)


class TelegramError(ExternalServiceError):
    """Raised when Telegram API call fails."""

    def __init__(self, message: str = None):
        super().__init__("Telegram", message)


class RedisError(ExternalServiceError):
    """Raised when Redis operation fails."""

    def __init__(self, message: str = None):
        super().__init__("Redis", message)


class RateLimitError(ApplicationError):
    """Raised when rate limit is exceeded."""

    def __init__(self, retry_after: int = 60):
        self.retry_after = retry_after
        super().__init__(
            f"Rate limit exceeded. Retry after {retry_after}s",
            code="RATE_LIMITED",
            status_code=429,
        )


class DuplicateGuessError(ConflictError):
    """Raised when user tries to make duplicate prediction."""

    def __init__(self):
        super().__init__(
            "You have already made a prediction today",
            code="DUPLICATE_GUESS",
        )
