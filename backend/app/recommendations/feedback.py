from __future__ import annotations

from uuid import UUID

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models.enums import FeedbackAction
from app.models.feedback import JobFeedback
from app.models.recommendations import Recommendation
from app.students.preferences import StudentServiceError


def record_recommendation_feedback(
    session: Session,
    *,
    student_account_id: UUID,
    recommendation_id: UUID,
    action: FeedbackAction,
    metadata: dict[str, object] | None = None,
) -> JobFeedback:
    recommendation = session.get(Recommendation, recommendation_id)
    if recommendation is None:
        raise StudentServiceError("recommendation_not_found")
    if recommendation.student_account_id != student_account_id:
        raise StudentServiceError("recommendation_student_mismatch")

    event = JobFeedback(
        student_account_id=student_account_id,
        job_id=recommendation.job_id,
        recommendation_id=recommendation_id,
        action=action,
        feedback_metadata=metadata or {},
    )
    session.add(event)
    session.flush()
    return event


def summarize_feedback_state(
    session: Session,
    *,
    student_account_id: UUID,
    recommendation_id: UUID,
) -> dict[str, bool]:
    events = list(
        session.scalars(
            select(JobFeedback)
            .where(
                JobFeedback.student_account_id == student_account_id,
                JobFeedback.recommendation_id == recommendation_id,
            )
            .order_by(JobFeedback.created_at.asc())
        )
    )
    state = {"saved": False, "ignored": False, "applied": False}
    for event in events:
        if event.action is FeedbackAction.SAVED:
            state["saved"] = True
        elif event.action is FeedbackAction.UNSAVED:
            state["saved"] = False
        elif event.action is FeedbackAction.IGNORED:
            state["ignored"] = True
        elif event.action is FeedbackAction.APPLIED_MARKED:
            state["applied"] = True
    return state
