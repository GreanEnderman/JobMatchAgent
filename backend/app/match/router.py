from __future__ import annotations

from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from app.core.database import get_session
from app.core.logging import format_stage_log, get_logger, summarize_values
from app.match.schemas import (
    MatchDetailFact,
    MatchDetailHeader,
    MatchDetailInsight,
    MatchDetailRecruiter,
    MatchDetailRequirementCard,
    MatchInputDraftResponse,
    MatchInputDraftUpdateRequest,
    MatchRecommendationActionResponse,
    MatchRecommendationCard,
    MatchRecommendationDetailResponse,
    MatchRecommendationListResponse,
    MatchRecommendationOverview,
    MatchRecommendationRunResponse,
    MatchRecommendationTag,
    MatchResumeBasics,
    MatchResumeDraftResponse,
    MatchResumeDraftUpdateRequest,
    MatchResumeSectionItem,
    MatchValidationResponse,
)
from app.models.base import ensure_utc, utc_now
from app.models.enums import FeedbackAction, JobStatus, RecommendationLevel, TaskRunStatus
from app.models.jobs import Job
from app.models.observability import TaskRun
from app.models.students import ResumeSubmission, StudentPreference, StudentProfile
from app.recommendations.feedback import record_recommendation_feedback, summarize_feedback_state
from app.recommendations.service import (
    get_recommendation_or_raise,
    list_recommendations,
    recalculate_recommendations,
)
from app.students.preferences import (
    StudentServiceError,
    calculate_preference_completion,
    get_student_preference,
    upsert_student_preference,
)
from app.students.preference_parser import parse_preference_text
from app.students.profiles import (
    calculate_profile_completion,
    get_student_profile,
    upsert_student_profile_from_match_payload,
)
from app.students.resumes import create_text_resume_submission, get_latest_resume_submission
from app.students.schemas import StudentPreferenceUpdateRequest

router = APIRouter(prefix="/match", tags=["match"])
logger = get_logger("match.router")


def _status_for_error(error_code: str) -> int:
    if error_code.endswith("_not_found"):
        return 404
    if error_code.endswith("_mismatch"):
        return 403
    if error_code in {"preference_required", "profile_required"}:
        return 409
    return 400


def _target_directions(preference: StudentPreference | None) -> list[str]:
    if preference is None:
        return []
    directions = dict(preference.constraints or {}).get("target_directions")
    if not isinstance(directions, list):
        return []
    return [str(item) for item in directions if str(item).strip()]


def _join_values(values: list[object] | None) -> str:
    if not values:
        return ""
    text_values = [str(value).strip() for value in values if str(value).strip()]
    return ", ".join(text_values)


def _build_background_text(
    profile: StudentProfile | None,
    submission: ResumeSubmission | None,
) -> str:
    if submission is not None and submission.raw_text:
        return submission.raw_text
    if profile is None:
        return ""

    lines: list[str] = []
    basics = [profile.school_name, profile.major, profile.grade]
    basic_line = " / ".join(part for part in basics if part)
    if basic_line:
        lines.append(basic_line)
    if profile.skills:
        lines.append(f"Skills: {_join_values(profile.skills)}")
    if profile.internships:
        lines.append(f"Internships: {len(profile.internships)}")
    if profile.projects:
        lines.append(f"Projects: {len(profile.projects)}")
    return "\n".join(lines)


def _build_preference_text(preference: StudentPreference | None) -> str:
    if preference is None:
        return ""

    parts: list[str] = []
    if preference.target_cities:
        parts.append(f"Cities: {_join_values(list(preference.target_cities or []))}")
    if preference.target_industries:
        parts.append(f"Industries: {_join_values(list(preference.target_industries or []))}")
    if preference.target_job_types:
        parts.append(f"Job types: {_join_values(list(preference.target_job_types or []))}")
    directions = _target_directions(preference)
    if directions:
        parts.append(f"Directions: {', '.join(directions)}")
    if preference.salary_expectation:
        parts.append(f"Salary: {preference.salary_expectation}")
    if preference.accept_remote is not None:
        parts.append("Remote accepted" if preference.accept_remote else "Remote not preferred")
    return "\n".join(parts)


def _resume_items(items: list[object] | None) -> list[MatchResumeSectionItem]:
    result: list[MatchResumeSectionItem] = []
    for item in items or []:
        if isinstance(item, dict):
            title = str(item.get("title") or item.get("name") or "").strip()
            detail = str(item.get("detail") or item.get("description") or "").strip() or None
        else:
            title = str(item).strip()
            detail = None
        if title:
            result.append(MatchResumeSectionItem(title=title, detail=detail))
    return result


def _string_list(items: list[object] | None) -> list[str]:
    return [str(item).strip() for item in items or [] if str(item).strip()]


def _build_preference_update_request(payload: MatchInputDraftUpdateRequest) -> StudentPreferenceUpdateRequest:
    parse_result = parse_preference_text(
        preference_text=payload.preference_text,
        explicit_target_cities=payload.target_cities,
        explicit_target_job_types=payload.target_job_types,
        explicit_target_directions=payload.target_directions,
        explicit_target_industries=payload.target_industries,
    )
    return StudentPreferenceUpdateRequest(
        target_cities=parse_result.parsed.target_cities,
        target_industries=parse_result.parsed.target_industries,
        target_job_types=parse_result.parsed.target_job_types,
        target_directions=parse_result.parsed.target_directions,
        company_preferences={},
        salary_expectation=payload.salary_expectation or parse_result.parsed.salary_expectation,
        accept_remote=payload.accept_remote if payload.accept_remote is not None else parse_result.parsed.accept_remote,
        accept_relocation=payload.accept_relocation,
        accept_small_company=payload.accept_small_company,
        prefer_large_company=payload.prefer_large_company,
        constraints={
            "preference_text": payload.preference_text,
            "parser_mode": parse_result.parser_mode,
            "parser_status": parse_result.parser_status,
            "fallback_used": parse_result.fallback_used,
            "target_directions": parse_result.parsed.target_directions,
            "exclusions": parse_result.parsed.exclusions,
            "llm_confidence": parse_result.parsed.confidence,
        },
    )


def _salary_text(job: Job) -> str | None:
    if job.salary_text:
        return job.salary_text
    if job.salary_min is not None and job.salary_max is not None and job.salary_currency:
        return f"{job.salary_min}-{job.salary_max} {job.salary_currency}"
    return None


def _input_validation(completed_items: list[str], missing_items: list[str]) -> MatchValidationResponse:
    blocking_reasons = list(missing_items[:2])
    is_valid = not {"target_cities", "target_directions", "target_job_types"}.intersection(blocking_reasons)
    suggested_next_state = "filled" if is_valid else "invalid"
    return MatchValidationResponse(
        is_valid=is_valid,
        blocking_reasons=blocking_reasons,
        suggested_next_state=suggested_next_state,
    )


def _resume_validation(completed_items: list[str], missing_items: list[str]) -> MatchValidationResponse:
    blocking_reasons = list(missing_items)
    is_valid = len(blocking_reasons) == 0
    suggested_next_state = "saved" if is_valid else "invalid"
    return MatchValidationResponse(
        is_valid=is_valid,
        blocking_reasons=blocking_reasons,
        suggested_next_state=suggested_next_state,
    )


def _score_tone(score: int) -> str:
    return "dark" if score >= 90 else "blue"


def _action_tone(score: int) -> str:
    return "dark" if score >= 90 else "blue"


def _logo_text(company_name: str) -> str:
    parts = [part[0] for part in company_name.split() if part]
    return "".join(parts[:2]).upper() or "AA"


def _logo_tone(score: int) -> str:
    if score >= 90:
        return "dark"
    if score >= 80:
        return "blue"
    return "teal"


def _reason_tone(score: int) -> str:
    return "gray" if score >= 90 else "blue"


def _reason_icon(score: int) -> str:
    if score >= 90:
        return "spark"
    if score >= 80:
        return "bolt"
    return "rocket"


def _score_label(score: int) -> str:
    if score >= 90:
        return "high_match"
    if score >= 80:
        return "strong_match"
    if score >= 65:
        return "worth_trying"
    return "cautious_match"


def _action_label(level: str, *, saved: bool = False, applied: bool = False, expired: bool = False) -> str:
    if expired:
        return "view_similar_jobs"
    if applied:
        return "view_more_recommendations"
    if saved:
        return "view_saved_job"
    if level == RecommendationLevel.HIGH_MATCH.value:
        return "apply_now"
    return "view_details"


def _normalize_error_code(error_reason: str | None) -> str | None:
    if not error_reason:
        return None
    if "preference_required" in error_reason:
        return "preference_required"
    if "profile_required" in error_reason:
        return "profile_required"
    return "recommendation_run_failed"


def _run_progress_stage(status: TaskRunStatus) -> str:
    if status is TaskRunStatus.QUEUED:
        return "queued"
    if status is TaskRunStatus.RUNNING:
        return "running"
    if status is TaskRunStatus.SUCCEEDED:
        return "recommendations_ready"
    return "failed"


def _job_expired(job: Job) -> bool:
    now = utc_now()
    deadline = ensure_utc(job.deadline) if job.deadline is not None else None
    return job.status is JobStatus.CLOSED or (deadline is not None and deadline < now)


def _recommendation_tags(job: Job) -> list[str]:
    tags: list[str] = []
    if job.job_type.value:
        tags.append(job.job_type.value)
    if job.city:
        tags.append(job.city)
    if job.country:
        tags.append(job.country)
    if job.source_type.value:
        tags.append(job.source_type.value)
    return tags


def _recommendation_tag_items(job: Job) -> list[MatchRecommendationTag]:
    base_tags = _recommendation_tags(job)
    result: list[MatchRecommendationTag] = []
    for index, tag in enumerate(base_tags):
        result.append(MatchRecommendationTag(label=tag, tone="dark" if index < 3 else "soft"))
    return result


def _published_text(job: Job) -> str | None:
    if job.publish_time is None:
        return None
    delta = utc_now() - ensure_utc(job.publish_time)
    days = max(delta.days, 0)
    return f"{days}_days_ago"


def _openings_text(job: Job) -> str:
    openings = job.job_metadata.get("openings")
    if openings:
        return str(openings)
    return "openings_unknown"


def _benefits(job: Job) -> list[str]:
    benefits = job.job_metadata.get("benefits")
    if isinstance(benefits, list):
        return [str(item) for item in benefits if str(item).strip()]
    return []


def _job_metadata_list(job: Job, key: str) -> list[str]:
    value = job.job_metadata.get(key)
    if isinstance(value, list):
        return [str(item).strip() for item in value if str(item).strip()]
    return []


def _detail_fact_value(value: object) -> str:
    text = str(value or "").strip()
    mapping = {
        "remote": "remote",
        "onsite": "onsite",
        "hybrid": "hybrid",
        "internship": "internship",
        "campus_fulltime": "campus_fulltime",
        "fulltime": "fulltime",
    }
    return mapping.get(text.lower(), text)



def _detail_facts(job: Job) -> list[MatchDetailFact]:
    facts: list[MatchDetailFact] = []

    def push(label: str, value: object) -> None:
        text = _detail_fact_value(value)
        if text:
            facts.append(MatchDetailFact(label=label, value=text))

    push("workplace", job.job_metadata.get("workplace_type") or job.remote_type)
    push("employment", job.job_metadata.get("employment_type") or job.job_type.value)
    push("team", job.job_metadata.get("team"))
    push("department", job.job_metadata.get("department"))
    openings = job.job_metadata.get("openings")
    if openings:
        push("openings", openings)
    locations = _job_metadata_list(job, "locations")
    if locations:
        push("locations", ", ".join(locations[:3]))
    push("source", job.job_metadata.get("source_name") or job.job_metadata.get("provider"))
    return facts[:6]


def _summary_text(recommendation) -> str:  # type: ignore[no-untyped-def]
    reasons = _string_list(list(recommendation.match_reasons or []))
    if reasons:
        return reasons[0]
    return "recommendation_generated_for_current_profile"


def _recommendation_insights(recommendation, job: Job) -> list[MatchDetailInsight]:  # type: ignore[no-untyped-def]
    items: list[MatchDetailInsight] = []
    reasons = _string_list(list(recommendation.match_reasons or []))
    icons = ("brain", "trend", "group")
    titles = ("skill_alignment", "career_fit", "team_context")
    for index, reason in enumerate(reasons[:3]):
        items.append(
            MatchDetailInsight(
                title=titles[index],
                text=reason,
                icon=icons[index],
            )
        )
    if not items:
        items.append(
            MatchDetailInsight(
                title="job_match_summary",
                text=f"{job.title} at {job.company_name}",
                icon="brain",
            )
        )
    return items


def _requirement_cards(job: Job, recommendation) -> list[MatchDetailRequirementCard]:  # type: ignore[no-untyped-def]
    cards: list[MatchDetailRequirementCard] = []
    requirement_items = _job_metadata_list(job, "requirement_items")
    skill_tags = _job_metadata_list(job, "skill_tags") or _string_list(list(job.skills or []))
    icons = ("code", "shield", "globe", "chart")
    for index, item in enumerate(requirement_items[:4]):
        title = skill_tags[index] if index < len(skill_tags) else f"requirement_{index + 1:02d}"
        cards.append(
            MatchDetailRequirementCard(
                title=title,
                text=item,
                icon=icons[index],
            )
        )
    if not cards:
        for skill in _string_list(list(job.must_have_skills or []))[:4]:
            cards.append(
                MatchDetailRequirementCard(
                    title=skill,
                    text=f"must_have_skill:{skill}",
                    icon="code",
                )
            )
    if job.requirements and not cards:
        cards.append(
            MatchDetailRequirementCard(
                title="requirements",
                text=job.requirements,
                icon="shield",
            )
        )
    missing = _string_list(list(recommendation.missing_requirements or []))
    for missing_item in missing[: max(0, 4 - len(cards))]:
        cards.append(
            MatchDetailRequirementCard(
                title=missing_item,
                text="gap_to_close",
                icon="chart",
            )
        )
    return cards


def _work_content(job: Job) -> list[str]:
    responsibilities = _job_metadata_list(job, "responsibilities")
    if responsibilities:
        return responsibilities[:5]
    summary = _job_metadata_list(job, "role_summary")
    if summary:
        return summary[:5]
    raw = job.description.replace("\r", "\n")
    parts = [part.strip("- ").strip() for part in raw.split("\n") if part.strip()]
    return parts[:5] or [job.description[:240]]


def _ideal_profile(job: Job, recommendation) -> list[str]:  # type: ignore[no-untyped-def]
    result = _job_metadata_list(job, "preferred_items")[:3]
    result.extend(_job_metadata_list(job, "skill_tags")[:3])
    result.extend(_string_list(list(recommendation.match_reasons or []))[:2])
    unique: list[str] = []
    for item in result:
        if item not in unique:
            unique.append(item)
    return unique[:6]


def _recruiter(job: Job) -> MatchDetailRecruiter:
    recruiter = job.job_metadata.get("recruiter")
    if isinstance(recruiter, dict):
        name = str(recruiter.get("name") or job.company_name)
        role = str(recruiter.get("role") or "recruiter")
        quote = str(recruiter.get("quote") or f"hiring_for_{job.title}")
    else:
        name = f"{job.company_name} recruiter"
        role = "recruiter"
        quote = f"hiring_for_{job.title}"
    initials = "".join(part[0] for part in name.split() if part)[:2].upper() or "HR"
    return MatchDetailRecruiter(name=name, role=role, quote=quote, initials=initials)


def _card_from_recommendation(session: Session, *, student_account_id: UUID, recommendation) -> MatchRecommendationCard:  # type: ignore[no-untyped-def]
    job = session.get(Job, recommendation.job_id)
    assert job is not None
    feedback = summarize_feedback_state(
        session,
        student_account_id=student_account_id,
        recommendation_id=recommendation.id,
    )
    return MatchRecommendationCard(
        recommendation_id=recommendation.id,
        title=job.title,
        company_name=job.company_name,
        city=job.city,
        country=job.country,
        salary_text=_salary_text(job),
        score=recommendation.score,
        level=recommendation.level.value,
        score_tone=_score_tone(recommendation.score),
        action_label=_action_label(
            recommendation.level.value,
            saved=feedback["saved"],
            applied=feedback["applied"],
            expired=_job_expired(job),
        ),
        action_tone=_action_tone(recommendation.score),
        logo_text=_logo_text(job.company_name),
        logo_tone=_logo_tone(recommendation.score),
        reason_tone=_reason_tone(recommendation.score),
        reason_icon=_reason_icon(recommendation.score),
        tags=_recommendation_tag_items(job),
        reasons=_string_list(list(recommendation.match_reasons or [])),
        risks=_string_list(list(recommendation.risk_warnings or [])),
        suggested_action=recommendation.suggested_action,
        saved=feedback["saved"],
        applied=feedback["applied"],
        source_url=job.source_url,
    )


def _action_response(
    session: Session,
    *,
    student_account_id: UUID,
    recommendation_id: UUID,
) -> MatchRecommendationActionResponse:
    state = summarize_feedback_state(
        session,
        student_account_id=student_account_id,
        recommendation_id=recommendation_id,
    )
    detail_state = "applied" if state["applied"] else "saved" if state["saved"] else "default"
    return MatchRecommendationActionResponse(
        recommendation_id=recommendation_id,
        state=detail_state,
        saved=state["saved"],
        ignored=state["ignored"],
        applied=state["applied"],
    )


@router.get("/profile/input", response_model=MatchInputDraftResponse)
def get_match_input_draft_endpoint(
    student_account_id: UUID,
    session: Session = Depends(get_session),
) -> MatchInputDraftResponse:
    try:
        preference = get_student_preference(session, student_account_id)
        profile = get_student_profile(session, student_account_id)
        submission = get_latest_resume_submission(session, student_account_id)
    except StudentServiceError as exc:
        raise HTTPException(status_code=_status_for_error(str(exc)), detail=str(exc)) from exc

    completion = calculate_preference_completion(preference)
    validation = _input_validation(list(completion.completed_items), list(completion.missing_items))
    state = "default" if completion.score == 0 else validation.suggested_next_state
    updated_at = max(
        [item.updated_at for item in (preference, profile, submission) if item is not None],
        default=None,
    )
    return MatchInputDraftResponse(
        student_account_id=student_account_id,
        state=state,
        mode="default",
        background_text=_build_background_text(profile, submission),
        preference_text=_build_preference_text(preference),
        validation=validation,
        completed_items=list(completion.completed_items),
        missing_items=list(completion.missing_items),
        updated_at=updated_at,
    )


@router.put("/profile/input", response_model=MatchInputDraftResponse)
def update_match_input_draft_endpoint(
    student_account_id: UUID,
    payload: MatchInputDraftUpdateRequest,
    session: Session = Depends(get_session),
) -> MatchInputDraftResponse:
    try:
        preference = upsert_student_preference(
            session,
            student_account_id,
            _build_preference_update_request(payload),
        )
        session.commit()
    except StudentServiceError as exc:
        session.rollback()
        raise HTTPException(status_code=_status_for_error(str(exc)), detail=str(exc)) from exc

    completion = calculate_preference_completion(preference)
    validation = _input_validation(list(completion.completed_items), list(completion.missing_items))
    return MatchInputDraftResponse(
        student_account_id=student_account_id,
        state="default" if completion.score == 0 else validation.suggested_next_state,
        mode="default",
        background_text=payload.background_text,
        preference_text=payload.preference_text or _build_preference_text(preference),
        validation=validation,
        completed_items=list(completion.completed_items),
        missing_items=list(completion.missing_items),
        updated_at=preference.updated_at,
    )


@router.post("/profile/input/start-matching", response_model=MatchRecommendationRunResponse)
def start_match_from_input_endpoint(
    student_account_id: UUID,
    payload: MatchInputDraftUpdateRequest,
    session: Session = Depends(get_session),
) -> MatchRecommendationRunResponse:
    try:
        logger.info(
            format_stage_log(
                "match.start_requested",
                stage="match_start",
                status="received",
                summary=(
                    f"Match requested: background_text={'yes' if bool(payload.background_text.strip()) else 'no'}, "
                    f"explicit_preference_fields="
                    f"{sum(1 for values in (payload.target_cities, payload.target_industries, payload.target_job_types, payload.target_directions) if values)}"
                ),
                next_action="parse_preference_and_resume",
                student_account_id=student_account_id,
                has_background_text=bool(payload.background_text.strip()),
                background_text_length=len(payload.background_text.strip()),
                target_cities=summarize_values(payload.target_cities),
                target_industries=summarize_values(payload.target_industries),
                target_job_types=summarize_values(payload.target_job_types),
                target_directions=summarize_values(payload.target_directions),
            )
        )
        upsert_student_preference(
            session,
            student_account_id,
            _build_preference_update_request(payload),
        )
        if payload.background_text.strip():
            create_text_resume_submission(session, student_account_id, payload.background_text)
        summary = recalculate_recommendations(session, student_account_id=student_account_id)
        session.commit()
        logger.info(
            format_stage_log(
                "match.start_completed",
                stage="match_finish",
                status="ok" if summary["recommended_count"] else "empty",
                summary=(
                    f"Match completed: candidates={summary['candidate_count']}, "
                    f"eligible={summary['eligible_count']}, recommended={summary['recommended_count']}"
                ),
                next_action=(
                    "open_recommendation_list"
                    if summary["recommended_count"]
                    else "inspect_zero_result_diagnosis"
                ),
                student_account_id=student_account_id,
                task_run_id=summary["task_run_id"],
                candidate_count=summary["candidate_count"],
                eligible_count=summary["eligible_count"],
                filtered_count=summary["filtered_count"],
                recommended_count=summary["recommended_count"],
                high_match_count=summary["high_match_count"],
            )
        )
    except StudentServiceError as exc:
        session.rollback()
        logger.warning(
            format_stage_log(
                "match.start_rejected",
                stage="match_start",
                status="rejected",
                summary="Match request rejected before recommendation run",
                next_action="check_request_payload_or_student_state",
                student_account_id=student_account_id,
                error=str(exc),
            )
        )
        raise HTTPException(status_code=_status_for_error(str(exc)), detail=str(exc)) from exc

    task_run_id = UUID(str(summary["task_run_id"]))
    return MatchRecommendationRunResponse(
        task_run_id=task_run_id,
        student_account_id=student_account_id,
        status=TaskRunStatus.SUCCEEDED.value,
        progress_stage="recommendations_ready",
        next_href="/match/recommendations",
        error_code=None,
    )


@router.get("/profile/resume", response_model=MatchResumeDraftResponse)
def get_match_resume_draft_endpoint(
    student_account_id: UUID,
    session: Session = Depends(get_session),
) -> MatchResumeDraftResponse:
    try:
        preference = get_student_preference(session, student_account_id)
        profile = get_student_profile(session, student_account_id)
        submission = get_latest_resume_submission(session, student_account_id)
    except StudentServiceError as exc:
        raise HTTPException(status_code=_status_for_error(str(exc)), detail=str(exc)) from exc

    completion = calculate_profile_completion(profile, preference)
    validation = _resume_validation(list(completion.completed_items), list(completion.missing_items))
    state = "saved" if completion.score == 100 else validation.suggested_next_state if completion.score > 0 else "default"

    return MatchResumeDraftResponse(
        student_account_id=student_account_id,
        state=state,
        basics=MatchResumeBasics(
            school_name=profile.school_name if profile else None,
            major=profile.major if profile else None,
            grade=profile.grade if profile else None,
            graduation_date=profile.graduation_date if profile else None,
        ),
        skills=_string_list(list(profile.skills or [])) if profile else [],
        internships=_resume_items(list(profile.internships or [])) if profile else [],
        projects=_resume_items(list(profile.projects or [])) if profile else [],
        certificates=_string_list(list(profile.certificates or [])) if profile else [],
        languages=_string_list(list(profile.languages or [])) if profile else [],
        target_directions=_string_list(list(profile.target_directions or [])) if profile else _target_directions(preference),
        completion_score=completion.score,
        validation=validation,
        completed_items=list(completion.completed_items),
        missing_items=list(completion.missing_items),
        latest_resume_submission_id=submission.id if submission else None,
        updated_at=max(
            [item.updated_at for item in (profile, submission) if item is not None],
            default=None,
        ),
    )


@router.put("/profile/resume", response_model=MatchResumeDraftResponse)
def update_match_resume_draft_endpoint(
    student_account_id: UUID,
    payload: MatchResumeDraftUpdateRequest,
    session: Session = Depends(get_session),
) -> MatchResumeDraftResponse:
    try:
        logger.info(
            format_stage_log(
                "match.resume_update_requested",
                stage="resume_update",
                status="received",
                summary=(
                    f"Resume update requested: skills={len(payload.skills)}, "
                    f"internships={len(payload.internships)}, projects={len(payload.projects)}, "
                    f"recalculate={'yes' if payload.recalculate else 'no'}"
                ),
                next_action="save_profile_and_optionally_recalculate",
                student_account_id=student_account_id,
                recalculate=payload.recalculate,
                skills=summarize_values(payload.skills),
                internships_count=len(payload.internships),
                projects_count=len(payload.projects),
                target_directions=summarize_values(payload.target_directions),
            )
        )
        profile = upsert_student_profile_from_match_payload(
            session,
            student_account_id=student_account_id,
            payload=payload.model_dump(),
        )
        preference = get_student_preference(session, student_account_id)
        if payload.recalculate:
            recalculate_recommendations(session, student_account_id=student_account_id)
        session.commit()
        logger.info(
            format_stage_log(
                "match.resume_update_completed",
                stage="resume_update",
                status="ok",
                summary=(
                    f"Resume update completed: profile_version={profile.profile_version}, "
                    f"recalculate={'yes' if payload.recalculate else 'no'}"
                ),
                next_action="open_resume_or_recommendation_page",
                student_account_id=student_account_id,
                profile_version=profile.profile_version,
                recalculate=payload.recalculate,
            )
        )
    except StudentServiceError as exc:
        session.rollback()
        logger.warning(
            format_stage_log(
                "match.resume_update_rejected",
                stage="resume_update",
                status="rejected",
                summary="Resume update rejected",
                next_action="check_resume_payload_or_student_state",
                student_account_id=student_account_id,
                error=str(exc),
            )
        )
        raise HTTPException(status_code=_status_for_error(str(exc)), detail=str(exc)) from exc

    completion = calculate_profile_completion(profile, preference)
    validation = _resume_validation(list(completion.completed_items), list(completion.missing_items))
    return MatchResumeDraftResponse(
        student_account_id=student_account_id,
        state="saved" if completion.score == 100 else validation.suggested_next_state if completion.score > 0 else "default",
        basics=MatchResumeBasics(
            school_name=profile.school_name,
            major=profile.major,
            grade=profile.grade,
            graduation_date=profile.graduation_date,
        ),
        skills=_string_list(list(profile.skills or [])),
        internships=_resume_items(list(profile.internships or [])),
        projects=_resume_items(list(profile.projects or [])),
        certificates=_string_list(list(profile.certificates or [])),
        languages=_string_list(list(profile.languages or [])),
        target_directions=_string_list(list(profile.target_directions or [])),
        completion_score=completion.score,
        validation=validation,
        completed_items=list(completion.completed_items),
        missing_items=list(completion.missing_items),
        latest_resume_submission_id=None,
        updated_at=profile.updated_at,
    )


@router.get("/recommendations", response_model=MatchRecommendationListResponse)
def get_match_recommendations_endpoint(
    student_account_id: UUID,
    session: Session = Depends(get_session),
) -> MatchRecommendationListResponse:
    try:
        page = list_recommendations(
            session,
            student_account_id=student_account_id,
            level=None,
            include_ignored=False,
            limit=20,
            offset=0,
        )
    except StudentServiceError as exc:
        raise HTTPException(status_code=_status_for_error(str(exc)), detail=str(exc)) from exc

    items = [_card_from_recommendation(session, student_account_id=student_account_id, recommendation=item) for item in page.items]
    overview = MatchRecommendationOverview(
        total=page.total,
        saved_count=sum(1 for item in items if item.saved),
        applied_count=sum(1 for item in items if item.applied),
        high_match_count=sum(1 for item in page.items if item.level == RecommendationLevel.HIGH_MATCH),
    )
    state = "empty" if not items else "default"
    return MatchRecommendationListResponse(
        student_account_id=student_account_id,
        state=state,
        overview=overview,
        status_title=None if state == "default" else "no_recommendations_available",
        status_description=None if state == "default" else "adjust_profile_or_retry",
        items=items,
    )


@router.post("/recommendations/recalculate", response_model=MatchRecommendationRunResponse)
def recalculate_match_recommendations_endpoint(
    student_account_id: UUID,
    session: Session = Depends(get_session),
) -> MatchRecommendationRunResponse:
    try:
        summary = recalculate_recommendations(session, student_account_id=student_account_id)
        session.commit()
    except StudentServiceError as exc:
        session.rollback()
        raise HTTPException(status_code=_status_for_error(str(exc)), detail=str(exc)) from exc

    return MatchRecommendationRunResponse(
        task_run_id=UUID(str(summary["task_run_id"])),
        student_account_id=student_account_id,
        status=TaskRunStatus.SUCCEEDED.value,
        progress_stage="recommendations_ready",
        next_href="/match/recommendations",
        error_code=None,
    )


@router.get("/recommendation-runs/{task_run_id}", response_model=MatchRecommendationRunResponse)
def get_match_recommendation_run_endpoint(
    task_run_id: UUID,
    student_account_id: UUID,
    session: Session = Depends(get_session),
) -> MatchRecommendationRunResponse:
    task_run = session.get(TaskRun, task_run_id)
    if task_run is None:
        raise HTTPException(status_code=404, detail="task_run_not_found")
    if task_run.related_entity_id != student_account_id:
        raise HTTPException(status_code=403, detail="task_run_student_mismatch")

    next_href = "/match/recommendations" if task_run.status is TaskRunStatus.SUCCEEDED else None
    progress_stage = _run_progress_stage(task_run.status)
    return MatchRecommendationRunResponse(
        task_run_id=task_run.id,
        student_account_id=student_account_id,
        status=task_run.status.value,
        progress_stage=progress_stage,
        next_href=next_href,
        error_code=_normalize_error_code(task_run.error_reason),
    )


@router.get("/recommendations/{recommendation_id}", response_model=MatchRecommendationDetailResponse)
def get_match_recommendation_detail_endpoint(
    recommendation_id: UUID,
    student_account_id: UUID,
    session: Session = Depends(get_session),
) -> MatchRecommendationDetailResponse:
    try:
        recommendation = get_recommendation_or_raise(
            session,
            student_account_id=student_account_id,
            recommendation_id=recommendation_id,
        )
    except StudentServiceError as exc:
        raise HTTPException(status_code=_status_for_error(str(exc)), detail=str(exc)) from exc

    job = session.get(Job, recommendation.job_id)
    assert job is not None
    feedback = summarize_feedback_state(
        session,
        student_account_id=student_account_id,
        recommendation_id=recommendation_id,
    )
    expired = _job_expired(job)
    state = "expired" if expired else "applied" if feedback["applied"] else "saved" if feedback["saved"] else "default"
    return MatchRecommendationDetailResponse(
        student_account_id=student_account_id,
        recommendation_id=recommendation_id,
        state=state,
        title=job.title,
        company_name=job.company_name,
        city=job.city,
        country=job.country,
        salary_text=_salary_text(job),
        score=recommendation.score,
        level=recommendation.level.value,
        action_label=_action_label(
            recommendation.level.value,
            saved=feedback["saved"],
            applied=feedback["applied"],
            expired=expired,
        ),
        header=MatchDetailHeader(
            title=job.title,
            company_name=job.company_name,
            city=job.city,
            district=str(job.job_metadata.get("district") or ""),
            published_text=_published_text(job),
            salary_text=_salary_text(job),
            openings_text=_openings_text(job),
            benefits=_benefits(job),
        ),
        score_label=_score_label(recommendation.score),
        summary=_summary_text(recommendation),
        recruiter=_recruiter(job),
        facts=_detail_facts(job),
        recommendation_cards=_recommendation_insights(recommendation, job),
        requirement_cards=_requirement_cards(job, recommendation),
        work_content=_work_content(job),
        ideal_profile=_ideal_profile(job, recommendation),
        description=job.description,
        requirements=job.requirements,
        skills=_string_list(list(job.skills or [])),
        skill_tags=_job_metadata_list(job, "skill_tags") or _string_list(list(job.skills or [])),
        reasons=_string_list(list(recommendation.match_reasons or [])),
        missing_requirements=_string_list(list(recommendation.missing_requirements or [])),
        risk_warnings=_string_list(list(recommendation.risk_warnings or [])),
        expired=expired,
        suggested_action=recommendation.suggested_action,
        saved=feedback["saved"],
        applied=feedback["applied"],
        source_url=job.source_url,
    )


def _post_feedback_action(
    session: Session,
    *,
    student_account_id: UUID,
    recommendation_id: UUID,
    action: FeedbackAction,
) -> MatchRecommendationActionResponse:
    record_recommendation_feedback(
        session,
        student_account_id=student_account_id,
        recommendation_id=recommendation_id,
        action=action,
        metadata={},
    )
    session.commit()
    return _action_response(
        session,
        student_account_id=student_account_id,
        recommendation_id=recommendation_id,
    )


@router.post("/recommendations/{recommendation_id}/save", response_model=MatchRecommendationActionResponse)
def save_match_recommendation_endpoint(
    recommendation_id: UUID,
    student_account_id: UUID,
    session: Session = Depends(get_session),
) -> MatchRecommendationActionResponse:
    try:
        return _post_feedback_action(
            session,
            student_account_id=student_account_id,
            recommendation_id=recommendation_id,
            action=FeedbackAction.SAVED,
        )
    except StudentServiceError as exc:
        session.rollback()
        raise HTTPException(status_code=_status_for_error(str(exc)), detail=str(exc)) from exc


@router.post("/recommendations/{recommendation_id}/unsave", response_model=MatchRecommendationActionResponse)
def unsave_match_recommendation_endpoint(
    recommendation_id: UUID,
    student_account_id: UUID,
    session: Session = Depends(get_session),
) -> MatchRecommendationActionResponse:
    try:
        return _post_feedback_action(
            session,
            student_account_id=student_account_id,
            recommendation_id=recommendation_id,
            action=FeedbackAction.UNSAVED,
        )
    except StudentServiceError as exc:
        session.rollback()
        raise HTTPException(status_code=_status_for_error(str(exc)), detail=str(exc)) from exc


@router.post("/recommendations/{recommendation_id}/apply", response_model=MatchRecommendationActionResponse)
def apply_match_recommendation_endpoint(
    recommendation_id: UUID,
    student_account_id: UUID,
    session: Session = Depends(get_session),
) -> MatchRecommendationActionResponse:
    try:
        return _post_feedback_action(
            session,
            student_account_id=student_account_id,
            recommendation_id=recommendation_id,
            action=FeedbackAction.APPLIED_MARKED,
        )
    except StudentServiceError as exc:
        session.rollback()
        raise HTTPException(status_code=_status_for_error(str(exc)), detail=str(exc)) from exc


@router.post("/recommendations/{recommendation_id}/ignore", response_model=MatchRecommendationActionResponse)
def ignore_match_recommendation_endpoint(
    recommendation_id: UUID,
    student_account_id: UUID,
    session: Session = Depends(get_session),
) -> MatchRecommendationActionResponse:
    try:
        return _post_feedback_action(
            session,
            student_account_id=student_account_id,
            recommendation_id=recommendation_id,
            action=FeedbackAction.IGNORED,
        )
    except StudentServiceError as exc:
        session.rollback()
        raise HTTPException(status_code=_status_for_error(str(exc)), detail=str(exc)) from exc







