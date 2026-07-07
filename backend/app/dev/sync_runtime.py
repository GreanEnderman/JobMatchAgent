from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime, UTC
from threading import Lock, Thread
import traceback
import uuid

from app.core.database import SessionLocal
from app.jobs.source_sync import JobSyncError, sync_configured_jobs


@dataclass
class SyncRunRecord:
    run_id: str
    status: str
    created_at: str
    started_at: str | None = None
    finished_at: str | None = None
    detail: str | None = None
    summary: dict[str, int] | None = None
    log_lines: list[str] = field(default_factory=list)

    def to_dict(self) -> dict[str, object]:
        duration_seconds: int | None = None
        if self.started_at and self.finished_at:
            started = datetime.fromisoformat(self.started_at)
            finished = datetime.fromisoformat(self.finished_at)
            duration_seconds = max(1, int((finished - started).total_seconds()))
        return {
            "run_id": self.run_id,
            "status": self.status,
            "created_at": self.created_at,
            "started_at": self.started_at,
            "finished_at": self.finished_at,
            "duration_seconds": duration_seconds,
            "detail": self.detail,
            "summary": self.summary,
            "log_lines": list(self.log_lines),
        }


_lock = Lock()
_runs: dict[str, SyncRunRecord] = {}
_active_run_id: str | None = None


def _now_iso() -> str:
    return datetime.now(UTC).isoformat()


def _append_log(run_id: str, message: str) -> None:
    with _lock:
        record = _runs.get(run_id)
        if record is None:
            return
        timestamp = datetime.now(UTC).strftime("%H:%M:%S")
        record.log_lines.append(f"[{timestamp}] {message}")


def _set_state(run_id: str, **fields: object) -> None:
    with _lock:
        record = _runs.get(run_id)
        if record is None:
            return
        for key, value in fields.items():
            setattr(record, key, value)


def _clear_active(run_id: str) -> None:
    global _active_run_id
    with _lock:
        if _active_run_id == run_id:
            _active_run_id = None


def _run_sync(run_id: str) -> None:
    _set_state(run_id, status="running", started_at=_now_iso())
    _append_log(run_id, "Background sync started.")
    session = SessionLocal()
    try:
        summary = sync_configured_jobs(session, progress_callback=lambda message: _append_log(run_id, message))
        session.commit()
        _append_log(run_id, "Database commit completed.")
        _set_state(
            run_id,
            status="succeeded",
            finished_at=_now_iso(),
            summary=summary.to_dict(),
            detail="Job sync finished successfully.",
        )
    except JobSyncError as exc:
        session.rollback()
        _append_log(run_id, f"Job sync failed: {exc}")
        _set_state(
            run_id,
            status="failed",
            finished_at=_now_iso(),
            detail=str(exc),
        )
    except Exception as exc:
        session.rollback()
        _append_log(run_id, f"Unexpected sync failure: {exc}")
        _append_log(run_id, traceback.format_exc(limit=3).strip())
        _set_state(
            run_id,
            status="failed",
            finished_at=_now_iso(),
            detail=f"unexpected_error: {exc}",
        )
    finally:
        session.close()
        _clear_active(run_id)


def start_sync_run() -> dict[str, object]:
    global _active_run_id
    with _lock:
        if _active_run_id is not None and _active_run_id in _runs:
            return _runs[_active_run_id].to_dict()
        run_id = uuid.uuid4().hex
        record = SyncRunRecord(
            run_id=run_id,
            status="queued",
            created_at=_now_iso(),
            detail="Job sync is queued.",
        )
        record.log_lines.append(f"[{datetime.now(UTC).strftime('%H:%M:%S')}] Sync request accepted.")
        _runs[run_id] = record
        _active_run_id = run_id

    Thread(target=_run_sync, args=(run_id,), daemon=True).start()
    return record.to_dict()


def get_sync_run(run_id: str) -> dict[str, object] | None:
    with _lock:
        record = _runs.get(run_id)
        return None if record is None else record.to_dict()
