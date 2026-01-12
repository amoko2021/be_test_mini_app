"""
Security utilities and authentication dependencies.
"""

from typing import Annotated, Any

from fastapi import Depends, Header
from fastapi.security import APIKeyHeader

from app.config import Settings, get_settings
from app.services.auth_service import AuthService
from app.schemas.auth import AuthenticatedUser
from app.core.exceptions import AuthenticationError


tma_security = APIKeyHeader(
    name="Authorization",
    description="Telegram Mini App initData. Format: tma <initData>",
    auto_error=False,
)


async def get_auth_service(
    settings: Annotated[Settings, Depends(get_settings)],
) -> AuthService:
    """Get AuthService instance."""
    return AuthService(settings)


async def require_auth(
    authorization: str = Depends(tma_security),
    auth_service: AuthService = Depends(get_auth_service),
) -> AuthenticatedUser:
    """
    Dependency that validates Telegram WebApp initData.
    Returns AuthenticatedUser with user_id and parsed data.

    Expected header format: Authorization: tma <initData>
    """
    if not authorization:
        raise AuthenticationError(
            "Authentication required. Missing Authorization header"
        )

    if not authorization.startswith("tma "):
        raise AuthenticationError(
            "Invalid Authorization header format. Expected: tma <initData>"
        )

    init_data = authorization[4:]  # Remove "tma " prefix

    if not init_data:
        raise AuthenticationError("Authentication required. Missing initData")

    # Validate initData and get parsed data
    parsed_data = auth_service.validate_init_data(init_data)

    # Extract user ID
    user_id = auth_service.extract_user_id(parsed_data)

    return AuthenticatedUser(
        user_id=user_id,
        user_data=parsed_data,
    )


async def optional_auth(
    authorization: Annotated[str, Header()] = "",
    settings: Annotated[Settings, Depends(get_settings)] = None,
) -> AuthenticatedUser | None:
    """
    Optional authentication dependency.
    Returns AuthenticatedUser if valid, None otherwise.
    """
    if not authorization or not authorization.startswith("tma "):
        return None

    try:
        auth_service = AuthService(settings)
        init_data = authorization[4:]
        parsed_data = auth_service.validate_init_data(init_data)
        user_id = auth_service.extract_user_id(parsed_data)
        return AuthenticatedUser(user_id=user_id, user_data=parsed_data)
    except Exception:
        return None


# Type alias for authenticated user dependency
AuthDep = Annotated[AuthenticatedUser, Depends(require_auth)]
OptionalAuthDep = Annotated[AuthenticatedUser | None, Depends(optional_auth)]
