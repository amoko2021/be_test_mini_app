"""
Custom exceptions for the application.
All exceptions are caught by the global exception handler in middleware.
"""

from typing import Any, Optional


class AppException(Exception):
    """Base exception for application errors."""

    def __init__(
        self,
        message: str,
        status_code: int = 500,
        details: Optional[dict[str, Any]] = None,
    ):
        self.message = message
        self.status_code = status_code
        self.details = details or {}
        super().__init__(self.message)


class AuthenticationError(AppException):
    """Raised when authentication fails."""

    def __init__(
        self,
        message: str = "Authentication required",
        details: Optional[dict[str, Any]] = None,
    ):
        super().__init__(message, status_code=401, details=details)


class AuthorizationError(AppException):
    """Raised when authorization fails."""

    def __init__(
        self, message: str = "Access denied", details: Optional[dict[str, Any]] = None
    ):
        super().__init__(message, status_code=403, details=details)


class NotFoundError(AppException):
    """Raised when a resource is not found."""

    def __init__(
        self,
        message: str = "Resource not found",
        details: Optional[dict[str, Any]] = None,
    ):
        super().__init__(message, status_code=404, details=details)


class ValidationError(AppException):
    """Raised when validation fails."""

    def __init__(
        self,
        message: str = "Validation error",
        details: Optional[dict[str, Any]] = None,
    ):
        super().__init__(message, status_code=400, details=details)


class ConflictError(AppException):
    """Raised when there's a conflict (e.g., duplicate entry)."""

    def __init__(
        self, message: str = "Conflict", details: Optional[dict[str, Any]] = None
    ):
        super().__init__(message, status_code=409, details=details)


class InsufficientBalanceError(AppException):
    """Raised when user has insufficient balance."""

    def __init__(
        self,
        message: str = "Insufficient balance",
        current_balance: float = 0,
        requested_amount: float = 0,
    ):
        super().__init__(
            message,
            status_code=400,
            details={
                "current_balance": current_balance,
                "requested_amount": requested_amount,
            },
        )


class InvalidHashError(AuthorizationError):
    """Raised when secure hash validation fails."""

    def __init__(self, message: str = "Invalid secure hash"):
        super().__init__(message)


class DataExpiredError(AuthenticationError):
    """Raised when initData has expired."""

    def __init__(self, message: str = "Authentication data expired"):
        super().__init__(message)
