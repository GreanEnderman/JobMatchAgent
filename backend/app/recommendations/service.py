from __future__ import annotations

import uuid
from dataclasses import dataclass
from collections import Counter

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.core.logging import format_stage_log, get_logger, summarize_values
from app.jobs.job_queries import list_student_visible_jobs
from app.models.base import utc_now
from app.models.enums import RecommendationLevel, TaskTriggerSource
from app.models.jobs import Job
from app.models.recommendations import Recommendation
from app.models.students import StudentProfile
from app.recommendations.candidates import evaluate_candidate_job
from app.recommendations.feedback import summarize_feedback_state
from app.recommendations.scoring import EXPLANATION_VERSION, SCORING_VERSION, score_job_for_student
from app.students.preferences import StudentServiceError, get_student_account_or_raise, get_student_preference
from app.students.profiles import get_student_profile
from app.tasks.service import (
    create_recommendation_run_log,
    create_task_run,
    mark_task_failed,
    mark_task_running,
    mark_task_succeeded,
)

logger = get_logger("recommendations.service")


@dataclass(frozen=True)
class RecommendationPage:
    items: list[Recommendation]
    total: int
    limit: int
    offset: int


def _get_existing_recommendation(
    session: Session,
    *,
    student_account_id: uuid.UUID,
    job_id: uuid.UUID,
) -> Recommendation | None:
    return session.scalar(
        select(Recommendation).where(
            Recommendation.student_account_id == student_account_id,
            Recommendation.job_id == job_id,
            Recommendation.scoring_version == SCORING_VERSION,
        )
    )


def _upsert_recommendation(
    session: Session,
    *,
    student_account_id: uuid.UUID,
    profile: StudentProfile | None,
    job: Job,
) -> Recommendation:
    preference = get_student_preference(session, student_account_id)
    if preference is None:
        raise StudentServiceError("preference_required")
    scored = score_job_for_student(preference=preference, profile=profile, job=job, now=utc_now())
    recommendation = _get_existing_recommendation(
        session,
        student_account_id=student_account_id,
        job_id=job.id,
    )
    if recommendation is None:
        recommendation = Recommendation(
            student_account_id=student_account_id,
            job_id=job.id,
            scoring_version=SCORING_VERSION,
        )
        session.add(recommendation)
    recommendation.student_profile_id = profile.id if profile is not None else None
    recommendation.score = scored.score
    recommendation.level = scored.level
    recommendation.match_reasons = list(scored.match_reasons)
    recommendation.missing_requirements = list(scored.missing_requirements)
    recommendation.risk_warnings = list(scored.risk_warnings)
    recommendation.suggested_action = scored.suggested_action
    recommendation.explanation_version = EXPLANATION_VERSION
    recommendation.status = "active"
    return recommendation


def recalculate_recommendations(
    session: Session,
    *,
    student_account_id: uuid.UUID,
    limit: int = 200,
    trigger_source: TaskTriggerSource = TaskTriggerSource.API,
) -> dict[str, object]:
    account = get_student_account_or_raise(session, student_account_id)
    preference = get_student_preference(session, student_account_id)
    if preference is None:
        raise StudentServiceError("preference_required")
    profile = get_student_profile(session, student_account_id)
    now = utc_now()
    task_run = create_task_run(
        session,
        task_id=f"student-recommendations:{student_account_id}:{uuid.uuid4()}",
        task_type="student_recommendation_recalculate",
        trigger_source=trigger_source,
        related_entity_type="student_account",
        related_entity_id=student_account_id,
        input_summary={"student_account_id": str(student_account_id), "limit": limit},
    )
    mark_task_running(task_run)
    logger.info(
        format_stage_log(
            "recommendations.recalculate_started",
            stage="recommendation_start",
            status="started",
            summary=(
                f"Recommendation recalculation started with profile={'yes' if profile is not None else 'no'} "
                f"and limit={limit}"
            ),
            next_action="load_candidate_jobs",
            task_run_id=task_run.id,
            student_account_id=student_account_id,
            trigger_source=trigger_source.value,
            limit=limit,
            has_profile=profile is not None,
            target_job_types=summarize_values(preference.target_job_types),
            target_cities=summarize_values(preference.target_cities),
            target_directions=summarize_values(dict(preference.constraints or {}).get("target_directions")),
        )
    )

    candidate_jobs = list_student_visible_jobs(session, limit=limit)
    logger.info(
        format_stage_log(
            "recommendations.jobs_loaded",
            stage="job_load",
            status="ok" if candidate_jobs else "empty",
            summary=(
                f"Loaded {len(candidate_jobs)} candidate jobs from visible job pool"
            ),
            next_action="candidate_filter",
            task_run_id=task_run.id,
            student_account_id=student_account_id,
            candidate_count=len(candidate_jobs),
            sample_jobs=summarize_values([f"{job.title}@{job.company_name}" for job in candidate_jobs]),
        )
    )
    included: list[Job] = []
    filtered = 0
    filter_reasons: Counter[str] = Counter()
    for job in candidate_jobs:
        decision = evaluate_candidate_job(
            account,
            preference,
            profile,
            job,
            now=now,
        )
        if decision.included:
            included.append(job)
        else:
            filtered += 1
            for reason in decision.reasons:
                filter_reasons[reason] += 1

    logger.info(
        format_stage_log(
            "recommendations.candidate_filter_completed",
            stage="candidate_filter",
            status="ok" if included else "empty",
            summary=(
                f"Candidate filter finished: eligible={len(included)}, filtered={filtered}"
            ),
            next_action="score_candidates" if included else "inspect_candidate_pool_or_filters",
            task_run_id=task_run.id,
            student_account_id=student_account_id,
            eligible_count=len(included),
            filtered_count=filtered,
            filter_reasons=dict(filter_reasons),
            eligible_sample=summarize_values([f"{job.title}@{job.company_name}" for job in included]),
        )
    )

    try:
        recommendations = [
            _upsert_recommendation(
                session,
                student_account_id=student_account_id,
                profile=profile,
                job=job,
            )
            for job in included
        ]
        high_match_count = sum(1 for item in recommendations if item.level is RecommendationLevel.HIGH_MATCH)
        recommended_count = sum(
            1 for item in recommendations if item.level is not RecommendationLevel.NOT_RECOMMENDED
        )
        score_bands = Counter(item.level.value for item in recommendations)
        top_recommendations = [
            f"{item.score}:{session.get(Job, item.job_id).title}"  # type: ignore[union-attr]
            for item in recommendations[:5]
            if session.get(Job, item.job_id) is not None
        ]
        output_summary = {
            "task_run_id": str(task_run.id),
            "candidate_count": len(candidate_jobs),
            "eligible_count": len(included),
            "filtered_count": filtered,
            "recommended_count": recommended_count,
            "high_match_count": high_match_count,
            "scoring_version": SCORING_VERSION,
            "explanation_version": EXPLANATION_VERSION,
        }
        logger.info(
            format_stage_log(
                "recommendations.scoring_completed",
                stage="candidate_score",
                status="ok" if recommended_count else "empty",
                summary=(
                    f"Scoring finished: recommended={recommended_count}, "
                    f"high_match={high_match_count}, eligible={len(included)}"
                ),
                next_action="publish_recommendations" if recommended_count else "run_zero_result_diagnosis",
                task_run_id=task_run.id,
                student_account_id=student_account_id,
                candidate_count=len(candidate_jobs),
                eligible_count=len(included),
                recommended_count=recommended_count,
                high_match_count=high_match_count,
                score_bands=dict(score_bands),
                top_recommendations=top_recommendations,
            )
        )
        if recommended_count == 0:
            logger.warning(
                format_stage_log(
                    "recommendations.zero_result_diagnosis",
                    stage="zero_result_diagnosis",
                    status="warning",
                    summary=(
                        "No recommendation produced. "
                        + (
                            "No candidate jobs remained after loading/filtering."
                            if not included
                            else "Candidates were scored but all fell below recommendation threshold."
                        )
                    ),
                    next_action=(
                        "check_job_ingestion_or_visibility"
                        if not candidate_jobs
                        else "check_filter_rules_or_thresholds"
                    ),
                    task_run_id=task_run.id,
                    student_account_id=student_account_id,
                    candidate_count=len(candidate_jobs),
                    eligible_count=len(included),
                    filtered_count=filtered,
                    filter_reasons=dict(filter_reasons),
                    likely_cause="jobs_scored_but_all_below_recommendation_threshold"
                    if included
                    else "no_jobs_left_after_candidate_filter",
                    profile_skills=summarize_values(profile.skills if profile is not None else []),
                    target_directions=summarize_values(
                        dict(preference.constraints or {}).get("target_directions")
                    ),
                )
            )
        mark_task_succeeded(task_run, output_summary=output_summary)
        create_recommendation_run_log(
            session,
            task_run_id=task_run.id,
            student_account_id=student_account_id,
            student_profile_id=profile.id if profile is not None else None,
            scoring_version=SCORING_VERSION,
            explanation_version=EXPLANATION_VERSION,
            candidate_count=len(candidate_jobs),
            recommended_count=recommended_count,
            high_match_count=high_match_count,
            input_summary={"student_account_id": str(student_account_id)},
            output_summary=output_summary,
        )
        session.flush()
        return output_summary
    except Exception as exc:
        logger.exception(
            format_stage_log(
                "recommendations.recalculate_failed",
                stage="recommendation_run",
                status="failed",
                summary="Recommendation recalculation failed with an exception",
                next_action="inspect_stacktrace_and_task_run",
                task_run_id=task_run.id,
                student_account_id=student_account_id,
                error=str(exc),
            )
        )
        mark_task_failed(task_run, error_reason=str(exc))
        create_recommendation_run_log(
            session,
            task_run_id=task_run.id,
            student_account_id=student_account_id,
            student_profile_id=profile.id if profile is not None else None,
            scoring_version=SCORING_VERSION,
            explanation_version=EXPLANATION_VERSION,
            input_summary={"student_account_id": str(student_account_id)},
            error_reason=str(exc),
        )
        raise


def list_recommendations(
    session: Session,
    *,
    student_account_id: uuid.UUID,
    level: RecommendationLevel | None = None,
    include_ignored: bool = False,
    limit: int = 20,
    offset: int = 0,
) -> RecommendationPage:
    get_student_account_or_raise(session, student_account_id)
    statement = select(Recommendation).where(
        Recommendation.student_account_id == student_account_id,
        Recommendation.status == "active",
    )
    if level is not None:
        statement = statement.where(Recommendation.level == level)
    items = list(
        session.scalars(
            statement.order_by(Recommendation.score.desc(), Recommendation.updated_at.desc())
            .offset(offset)
            .limit(limit)
        )
    )
    if not include_ignored:
        items = [
            item
            for item in items
            if not summarize_feedback_state(
                session,
                student_account_id=student_account_id,
                recommendation_id=item.id,
            )["ignored"]
        ]
    total = session.scalar(select(func.count()).select_from(statement.subquery())) or 0
    return RecommendationPage(items=items, total=total, limit=limit, offset=offset)


def get_recommendation_or_raise(
    session: Session,
    *,
    student_account_id: uuid.UUID,
    recommendation_id: uuid.UUID,
) -> Recommendation:
    recommendation = session.scalar(
        select(Recommendation).where(
            Recommendation.id == recommendation_id,
            Recommendation.student_account_id == student_account_id,
        )
    )
    if recommendation is None:
        raise StudentServiceError("recommendation_not_found")
    return recommendation
