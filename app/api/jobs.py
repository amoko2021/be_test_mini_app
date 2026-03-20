from fastapi import APIRouter, BackgroundTasks, HTTPException
from app.jobs.xsmb_job import run_lottery_check
from app.dependencies import TournamentServiceDep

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


@router.post("/trigger-tournament-process")
async def trigger_tournament_process(
    tournament_service: TournamentServiceDep,
):
    """
    Manually trigger the tournament processing job.
    Returns the IDs of processed tournaments.
    """
    try:
        processed_ids = await tournament_service.process_expired_tournaments()
        return {
            "message": "Tournament processing job completed",
            "processed_ids": processed_ids,
        }
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))
