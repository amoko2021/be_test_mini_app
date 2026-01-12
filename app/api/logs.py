"""
Frontend logging routes.
"""

from fastapi import APIRouter

from app.schemas import APIResponse, LogRequest
from app.schemas.log import LogResponse
from app.dependencies import LogServiceDep

router = APIRouter(tags=["logs"])


@router.post("/api/logs", response_model=APIResponse[LogResponse])
async def receive_logs(
    body: LogRequest,
    log_service: LogServiceDep,
) -> APIResponse:
    """
    Receive logs from frontend application.
    No authentication required.
    """
    try:
        error_dict = None
        if body.error:
            error_dict = body.error.model_dump()

        log_id = await log_service.create_log(
            level=body.level,
            message=body.message,
            error=error_dict,
            context=body.context,
            user_info=body.user,
            device_info=body.device,
        )

        return APIResponse(
            ok=True,
            message="Log received successfully",
            data={"log_id": log_id},
        )

    except Exception as e:
        # Even if logging fails, return success to prevent frontend errors
        print(f"Error saving log: {e}")
        return APIResponse(ok=True, message="Log received (error storing)")
