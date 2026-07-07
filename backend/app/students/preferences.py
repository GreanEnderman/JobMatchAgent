from __future__ import annotations

from dataclasses import dataclass
from uuid import UUID

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.logging import format_stage_log, get_logger, summarize_mapping, summarize_values
from app.models.enums import JobType
from app.models.students import StudentPreference
from app.models.users import StudentAccount
from app.students.schemas import CompletionResponse, StudentPreferenceUpdateRequest

logger = get_logger("students.preferences")


class StudentServiceError(ValueError):
    pass


@dataclass(frozen=True)
class PreferenceCompletion:
    score: int
    completed_items: tuple[str, ...]
    missing_items: tuple[str, ...]

    def to_response(self) -> CompletionResponse:
        return CompletionResponse(
            score=self.score,
            completed_items=list(self.completed_items),
            missing_items=list(self.missing_items),
        )


def get_student_account_or_raise(session: Session, student_account_id: UUID) -> StudentAccount:
    account = session.get(StudentAccount, student_account_id)
    if account is None:
        raise StudentServiceError("student_account_not_found")
    return account


def get_student_preference(session: Session, student_account_id: UUID) -> StudentPreference | None:
    get_student_account_or_raise(session, student_account_id)
    return session.scalar(
        select(StudentPreference).where(StudentPreference.student_account_id == student_account_id)
    )


def _clean_strings(values: list[str]) -> list[str]:
    cleaned: list[str] = []
    for value in values:
        normalized = value.strip()
        if normalized and normalized not in cleaned:
            cleaned.append(normalized)
    return cleaned


def _valid_job_types(values: list[str]) -> list[str]:
    valid_values = {item.value for item in JobType}
    return [value for value in _clean_strings(values) if value in valid_values]


def build_preference_tags(payload: StudentPreferenceUpdateRequest) -> list[str]:
    tags: list[str] = []
    for prefix, values in (
        ("city", payload.target_cities),
        ("industry", payload.target_industries),
        ("job_type", payload.target_job_types),
        ("direction", payload.target_directions),
    ):
        for value in _clean_strings(values):
            tags.append(f"{prefix}:{value}")
    if payload.accept_remote:
        tags.append("work_mode:remote")
    return tags


def calculate_preference_completion(preference: StudentPreference | None) -> PreferenceCompletion:
    if preference is None:
        return PreferenceCompletion(
            score=0,
            completed_items=(),
            missing_items=("target_cities", "target_directions", "target_job_types"),
        )

    completed: list[str] = []
    missing: list[str] = []
    constraints = dict(preference.constraints or {})
    directions = constraints.get("target_directions")
    checks = (
        ("target_cities", bool(preference.target_cities)),
        ("target_directions", bool(directions)),
        ("target_job_types", bool(preference.target_job_types)),
        ("target_industries", bool(preference.target_industries)),
    )
    for key, done in checks:
        (completed if done else missing).append(key)
    return PreferenceCompletion(
        score=round(len(completed) / len(checks) * 100),
        completed_items=tuple(completed),
        missing_items=tuple(missing),
    )


def upsert_student_preference(
    session: Session,
    student_account_id: UUID,
    payload: StudentPreferenceUpdateRequest,
) -> StudentPreference:
    get_student_account_or_raise(session, student_account_id)
    preference = session.scalar(
        select(StudentPreference).where(StudentPreference.student_account_id == student_account_id)
    )
    if preference is None:
        preference = StudentPreference(student_account_id=student_account_id)
        session.add(preference)

    constraints = dict(payload.constraints or {})
    constraints["target_directions"] = _clean_strings(payload.target_directions)
    preference.target_cities = _clean_strings(payload.target_cities)
    preference.target_industries = _clean_strings(payload.target_industries)
    preference.target_job_types = _valid_job_types(payload.target_job_types)
    preference.company_preferences = dict(payload.company_preferences or {})
    preference.salary_expectation = payload.salary_expectation
    preference.accept_remote = payload.accept_remote
    preference.accept_relocation = payload.accept_relocation
    preference.accept_small_company = payload.accept_small_company
    preference.prefer_large_company = payload.prefer_large_company
    preference.constraints = constraints
    preference.preference_tags = build_preference_tags(payload)
    session.flush()
    logger.info(
        format_stage_log(
            "preference.upserted",
            stage="preference_parse",
            status="ok",
            summary=(
                f"Preference saved with parser_status={constraints.get('parser_status', 'unknown')}: "
                f"cities={len(preference.target_cities or [])}, "
                f"job_types={len(preference.target_job_types or [])}, "
                f"directions={len(_clean_strings(payload.target_directions))}, "
                f"fallback={'yes' if bool(constraints.get('fallback_used')) else 'no'}"
            ),
            next_action="resume_parse_and_recommendation",
            student_account_id=student_account_id,
            parser_mode=constraints.get("parser_mode"),
            parser_status=constraints.get("parser_status"),
            fallback_used=constraints.get("fallback_used"),
            target_cities=summarize_values(preference.target_cities),
            target_industries=summarize_values(preference.target_industries),
            target_job_types=summarize_values(preference.target_job_types),
            target_directions=summarize_values(constraints.get("target_directions")),
            exclusions=summarize_values(constraints.get("exclusions")),
            llm_confidence=constraints.get("llm_confidence"),
            preference_tags=summarize_values(preference.preference_tags),
            accept_remote=preference.accept_remote,
            salary_expectation=preference.salary_expectation,
            company_preferences=summarize_mapping(preference.company_preferences),
        )
    )
    return preference
