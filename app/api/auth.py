"""
Authentication routes.
"""

from fastapi import APIRouter

from app.schemas import APIResponse, InitDataRequest, ValidateResponse
from app.dependencies import AuthServiceDep

router = APIRouter(tags=["auth"])


@router.post("/validate", response_model=APIResponse[ValidateResponse])
async def validate_init_data(
    request: InitDataRequest,
    auth_service: AuthServiceDep,
) -> APIResponse:
    """
    Validate Telegram WebApp initData.
    Returns parsed user data if valid.
    """
    parsed = auth_service.validate_init_data(request.initData)
    return APIResponse(ok=True, data=parsed)
