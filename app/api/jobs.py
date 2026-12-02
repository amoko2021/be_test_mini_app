from fastapi import APIRouter, BackgroundTasks, HTTPException
from app.jobs.xsmb_job import run_lottery_check

router = APIRouter(prefix="/jobs", tags=["jobs"])


@router.post("/trigger-xsmb-check")
async def trigger_xsmb_check(background_tasks: BackgroundTasks):
    """
    Manually trigger the XSMB lottery check job.
    Runs in the background to avoid blocking the API.
    """
    try:
        background_tasks.add_task(run_lottery_check)
        return {"message": "XSMB check job triggered in background"}
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))
