from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from app.core.database import get_session
from app.core.config import get_settings
from app.dev.seed import get_dev_seed_snapshot, seed_dev_data
from app.dev.sync_runtime import get_sync_run, start_sync_run
from app.jobs.source_sync import JobSyncError, sync_configured_jobs

router = APIRouter(prefix="/dev", tags=["dev"])


@router.get("/seed-status")
def get_dev_seed_status(session: Session = Depends(get_session)) -> dict[str, object]:
    settings = get_settings()
    if settings.app_env == "local":
        seed_dev_data()
    return {
        "app_env": settings.app_env,
        "seed": get_dev_seed_snapshot(session),
    }


@router.post("/sync-jobs")
def sync_jobs(session: Session = Depends(get_session)) -> dict[str, object]:
    try:
        summary = sync_configured_jobs(session)
        session.commit()
    except JobSyncError as exc:
        session.rollback()
        return {"ok": False, "detail": str(exc)}
    return {"ok": True, "summary": summary.to_dict()}


@router.post("/sync-jobs/start")
def start_sync_jobs() -> dict[str, object]:
    return start_sync_run()


@router.get("/sync-jobs/runs/{run_id}")
def get_sync_jobs_run(run_id: str) -> dict[str, object]:
    run = get_sync_run(run_id)
    if run is None:
        raise HTTPException(status_code=404, detail="sync_run_not_found")
    return run
