from __future__ import annotations

import uuid

from sqlalchemy.orm import Session

from app.models.base import utc_now
from app.models.enums import TaskRunStatus, TaskTriggerSource
from app.models.observability import RecommendationRunLog, TaskRun


def create_task_run(
    session: Session,
    *,
    task_id: str,
    task_type: str,
    trigger_source: TaskTriggerSource,
    related_entity_type: str | None = None,
    related_entity_id: uuid.UUID | None = None,
    input_summary: dict[str, object] | None = None,
) -> TaskRun:
    task_run = TaskRun(
        task_id=task_id,
        task_type=task_type,
        trigger_source=trigger_source,
        status=TaskRunStatus.QUEUED,
        related_entity_type=related_entity_type,
        related_entity_id=related_entity_id,
        input_summary=input_summary or {},
        output_summary={},
    )
    session.add(task_run)
    session.flush()
    return task_run


def mark_task_running(task_run: TaskRun) -> None:
    task_run.status = TaskRunStatus.RUNNING
    task_run.started_at = utc_now()


def _finish(task_run: TaskRun, *, status: TaskRunStatus, output_summary: dict[str, object] | None = None, error_reason: str | None = None) -> None:
    task_run.status = status
    task_run.output_summary = output_summary or {}
    task_run.error_reason = error_reason
    task_run.finished_at = utc_now()


def mark_task_succeeded(task_run: TaskRun, *, output_summary: dict[str, object] | None = None) -> None:
    _finish(task_run, status=TaskRunStatus.SUCCEEDED, output_summary=output_summary)


def mark_task_failed(task_run: TaskRun, *, error_reason: str) -> None:
    _finish(task_run, status=TaskRunStatus.FAILED, error_reason=error_reason)


def create_recommendation_run_log(
    session: Session,
    *,
    task_run_id: uuid.UUID | None,
    student_account_id: uuid.UUID | None,
    student_profile_id: uuid.UUID | None,
    scoring_version: str,
    explanation_version: str | None = None,
    candidate_count: int = 0,
    recommended_count: int = 0,
    high_match_count: int = 0,
    input_summary: dict[str, object] | None = None,
    output_summary: dict[str, object] | None = None,
    error_reason: str | None = None,
) -> RecommendationRunLog:
    item = RecommendationRunLog(
        task_run_id=task_run_id,
        student_account_id=student_account_id,
        student_profile_id=student_profile_id,
        scoring_version=scoring_version,
        explanation_version=explanation_version,
        candidate_count=candidate_count,
        recommended_count=recommended_count,
        high_match_count=high_match_count,
        input_summary=input_summary or {},
        output_summary=output_summary or {},
        error_reason=error_reason,
    )
    session.add(item)
    session.flush()
    return item
