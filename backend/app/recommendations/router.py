from __future__ import annotations

from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from app.core.database import get_session
from app.models.enums import FeedbackAction, RecommendationLevel
from app.models.jobs import Job
from app.recommendations.feedback import record_recommendation_feedback, summarize_feedback_state
from app.recommendations.schemas import (
    RecommendationFeedbackRequest,
    RecommendationFeedbackResponse,
    RecommendationRecalculateResponse,
    StudentRecommendationDetailResponse,
    StudentRecommendationItem,
    StudentRecommendationListResponse,
)
from app.recommendations.service import (
    get_recommendation_or_raise,
    list_recommendations,
    recalculate_recommendations,
)
from app.students.preferences import StudentServiceError

router = APIRouter(prefix="/student/recommendations", tags=["student-recommendations"])


def _status_for_error(error_code: str) -> int:
    if error_code.endswith("_not_found"):
        return 404
    if error_code.endswith("_mismatch"):
        return 403
    if error_code in {"preference_required", "profile_required"}:
        return 409
    return 400


def _serialize_item(session: Session, *, student_account_id: UUID, recommendation) -> StudentRecommendationItem:  # type: ignore[no-untyped-def]
    job = session.get(Job, recommendation.job_id)
    assert job is not None
    feedback = summarize_feedback_state(
        session,
        student_account_id=student_account_id,
        recommendation_id=recommendation.id,
    )
    return StudentRecommendationItem(
        id=recommendation.id,
        job_id=recommendation.job_id,
        title=job.title,
        company_name=job.company_name,
        city=job.city,
        job_type=job.job_type.value,
        score=recommendation.score,
        level=recommendation.level.value,
        match_reasons=list(recommendation.match_reasons or []),
        missing_requirements=list(recommendation.missing_requirements or []),
        risk_warnings=list(recommendation.risk_warnings or []),
        suggested_action=recommendation.suggested_action,
        deadline=job.deadline,
        posted_at=job.publish_time,
        saved=feedback["saved"],
        ignored=feedback["ignored"],
        applied=feedback["applied"],
    )


@router.post("/recalculate", response_model=RecommendationRecalculateResponse)
def recalculate_recommendations_endpoint(
    student_account_id: UUID,
    limit: int = 200,
    session: Session = Depends(get_session),
) -> RecommendationRecalculateResponse:
    try:
        summary = recalculate_recommendations(session, student_account_id=student_account_id, limit=limit)
        session.commit()
    except StudentServiceError as exc:
        session.rollback()
        raise HTTPException(status_code=_status_for_error(str(exc)), detail=str(exc)) from exc
    return RecommendationRecalculateResponse(
        student_account_id=student_account_id,
        task_run_id=summary["task_run_id"],  # type: ignore[index]
        candidate_count=int(summary["candidate_count"]),
        recommended_count=int(summary["recommended_count"]),
        high_match_count=int(summary["high_match_count"]),
        scoring_version=str(summary["scoring_version"]),
        explanation_version=str(summary["explanation_version"]),
    )


@router.get("", response_model=StudentRecommendationListResponse)
def list_recommendations_endpoint(
    student_account_id: UUID,
    tab: str = "all",
    include_ignored: bool = False,
    limit: int = 20,
    offset: int = 0,
    session: Session = Depends(get_session),
) -> StudentRecommendationListResponse:
    try:
        level = {
            "high_match": RecommendationLevel.HIGH_MATCH,
        }.get(tab)
        page = list_recommendations(
            session,
            student_account_id=student_account_id,
            level=level,
            include_ignored=include_ignored,
            limit=limit,
            offset=offset,
        )
    except StudentServiceError as exc:
        raise HTTPException(status_code=_status_for_error(str(exc)), detail=str(exc)) from exc
    items = [_serialize_item(session, student_account_id=student_account_id, recommendation=item) for item in page.items]
    return StudentRecommendationListResponse(
        items=items,
        total=page.total,
        limit=page.limit,
        offset=page.offset,
        has_more=page.offset + len(items) < page.total,
    )


@router.get("/{recommendation_id}", response_model=StudentRecommendationDetailResponse)
def get_recommendation_detail_endpoint(
    recommendation_id: UUID,
    student_account_id: UUID,
    session: Session = Depends(get_session),
) -> StudentRecommendationDetailResponse:
    try:
        recommendation = get_recommendation_or_raise(
            session,
            student_account_id=student_account_id,
            recommendation_id=recommendation_id,
        )
    except StudentServiceError as exc:
        raise HTTPException(status_code=_status_for_error(str(exc)), detail=str(exc)) from exc
    item = _serialize_item(session, student_account_id=student_account_id, recommendation=recommendation)
    job = session.get(Job, recommendation.job_id)
    assert job is not None
    return StudentRecommendationDetailResponse(
        item=item,
        description=job.description,
        requirements=job.requirements,
        skills=list(job.skills or []),
        source_url=job.source_url,
    )


@router.post("/{recommendation_id}/feedback", response_model=RecommendationFeedbackResponse)
def post_recommendation_feedback_endpoint(
    recommendation_id: UUID,
    payload: RecommendationFeedbackRequest,
    session: Session = Depends(get_session),
) -> RecommendationFeedbackResponse:
    try:
        action = FeedbackAction(payload.action)
        record_recommendation_feedback(
            session,
            student_account_id=payload.student_account_id,
            recommendation_id=recommendation_id,
            action=action,
            metadata=payload.metadata,
        )
        state = summarize_feedback_state(
            session,
            student_account_id=payload.student_account_id,
            recommendation_id=recommendation_id,
        )
        session.commit()
    except ValueError as exc:
        session.rollback()
        raise HTTPException(status_code=400, detail="invalid_feedback_action") from exc
    except StudentServiceError as exc:
        session.rollback()
        raise HTTPException(status_code=_status_for_error(str(exc)), detail=str(exc)) from exc
    return RecommendationFeedbackResponse(
        recommendation_id=recommendation_id,
        saved=state["saved"],
        ignored=state["ignored"],
        applied=state["applied"],
    )
