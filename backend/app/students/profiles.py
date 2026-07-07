from __future__ import annotations

from dataclasses import dataclass
from uuid import UUID

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.logging import format_log, get_logger, summarize_mapping, summarize_values
from app.models.enums import ResumeParseStatus
from app.models.students import ResumeSubmission, StudentPreference, StudentProfile
from app.students.preferences import StudentServiceError, get_student_account_or_raise, get_student_preference
from app.students.schemas import CompletionResponse

logger = get_logger("students.profiles")


@dataclass(frozen=True)
class ProfileCompletion:
    score: int
    completed_items: tuple[str, ...]
    missing_items: tuple[str, ...]

    def to_response(self) -> CompletionResponse:
        return CompletionResponse(
            score=self.score,
            completed_items=list(self.completed_items),
            missing_items=list(self.missing_items),
        )


def get_student_profile(session: Session, student_account_id: UUID) -> StudentProfile | None:
    get_student_account_or_raise(session, student_account_id)
    return session.scalar(
        select(StudentProfile).where(StudentProfile.student_account_id == student_account_id)
    )


def _list_from_payload(payload: dict[str, object], key: str) -> list[object]:
    value = payload.get(key)
    return list(value) if isinstance(value, list) else []


def _dict_from_payload(payload: dict[str, object], key: str) -> dict[str, object]:
    value = payload.get(key)
    return dict(value) if isinstance(value, dict) else {}


def _preference_target_directions(preference: StudentPreference | None) -> list[object]:
    if preference is None:
        return []
    directions = dict(preference.constraints or {}).get("target_directions")
    return list(directions) if isinstance(directions, list) else []


def calculate_profile_completion(
    profile: StudentProfile | None,
    preference: StudentPreference | None,
) -> ProfileCompletion:
    if profile is None:
        return ProfileCompletion(
            score=0,
            completed_items=(),
            missing_items=("basic_info", "skills", "experience", "target_directions", "availability"),
        )

    completed: list[str] = []
    missing: list[str] = []
    score = 0
    checks = (
        ("basic_info", bool(profile.school_name and profile.major and profile.grade), 20),
        ("skills", bool(profile.skills), 25),
        ("experience", bool(profile.internships or profile.projects), 25),
        ("target_directions", bool(profile.target_directions or _preference_target_directions(preference)), 20),
        ("availability", bool(profile.availability), 10),
    )
    for key, done, weight in checks:
        if done:
            completed.append(key)
            score += weight
        else:
            missing.append(key)
    return ProfileCompletion(score=score, completed_items=tuple(completed), missing_items=tuple(missing))


def build_profile_impact_summary(
    profile: StudentProfile | None,
    preference: StudentPreference | None,
) -> list[str]:
    if profile is None:
        return ["尚未生成画像，推荐会比较保守。"]

    summary: list[str] = []
    directions = [str(item) for item in profile.target_directions or _preference_target_directions(preference)]
    if directions:
        summary.append(f"当前主要推荐方向：{'、'.join(directions[:3])}")
    if profile.skills:
        summary.append(f"核心技能：{'、'.join(str(item) for item in profile.skills[:5])}")
    completion = calculate_profile_completion(profile, preference)
    if completion.missing_items:
        summary.append(f"仍待补充：{'、'.join(completion.missing_items)}")
    return summary or ["画像已生成，可用于推荐。"]


def upsert_student_profile_from_confirmed_resume(
    session: Session,
    *,
    student_account_id: UUID,
    submission: ResumeSubmission,
    confirmed_payload: dict[str, object],
) -> StudentProfile:
    account = get_student_account_or_raise(session, student_account_id)
    if submission.student_account_id != student_account_id:
        raise StudentServiceError("resume_submission_student_mismatch")

    profile = get_student_profile(session, student_account_id)
    if profile is None:
        profile = StudentProfile(student_account_id=student_account_id, profile_version=1)
        session.add(profile)
    else:
        profile.profile_version += 1

    education = _dict_from_payload(confirmed_payload, "education")
    preference = get_student_preference(session, student_account_id)
    directions = _list_from_payload(confirmed_payload, "target_directions")
    for direction in _preference_target_directions(preference):
        if direction not in directions:
            directions.append(direction)

    profile.school_name = str(education.get("school_name") or account.school.name)
    profile.major = str(education.get("major") or account.major or "")
    profile.grade = str(education.get("grade") or account.grade or "")
    profile.graduation_date = account.graduation_date
    profile.availability = _dict_from_payload(confirmed_payload, "availability")
    profile.internships = _list_from_payload(confirmed_payload, "internships")
    profile.projects = _list_from_payload(confirmed_payload, "projects")
    profile.skills = _list_from_payload(confirmed_payload, "skills")
    profile.certificates = _list_from_payload(confirmed_payload, "certificates")
    profile.languages = _list_from_payload(confirmed_payload, "languages")
    profile.target_directions = directions
    profile.confirmed_fields = list(confirmed_payload.keys())
    profile.low_confidence_fields = _list_from_payload(confirmed_payload, "low_confidence_fields")

    submission.confirmed_payload = confirmed_payload
    submission.parse_status = ResumeParseStatus.CONFIRMED
    session.flush()
    logger.info(
        format_log(
            "profile.confirmed_resume_upserted",
            student_account_id=student_account_id,
            submission_id=submission.id,
            profile_version=profile.profile_version,
            school_name=profile.school_name,
            major=profile.major,
            grade=profile.grade,
            skills_count=len(profile.skills or []),
            internship_count=len(profile.internships or []),
            project_count=len(profile.projects or []),
            target_directions=summarize_values(profile.target_directions),
            low_confidence_fields=summarize_values(profile.low_confidence_fields),
            availability=summarize_mapping(profile.availability),
        )
    )
    return profile


def upsert_student_profile_from_match_payload(
    session: Session,
    *,
    student_account_id: UUID,
    payload: dict[str, object],
) -> StudentProfile:
    account = get_student_account_or_raise(session, student_account_id)
    profile = get_student_profile(session, student_account_id)
    if profile is None:
        profile = StudentProfile(student_account_id=student_account_id, profile_version=1)
        session.add(profile)
    else:
        profile.profile_version += 1

    basics = _dict_from_payload(payload, "basics")
    profile.school_name = str(basics.get("school_name") or account.school.name)
    profile.major = str(basics.get("major") or account.major or "")
    profile.grade = str(basics.get("grade") or account.grade or "")
    profile.graduation_date = account.graduation_date
    profile.availability = _dict_from_payload(payload, "availability")
    profile.internships = _list_from_payload(payload, "internships")
    profile.projects = _list_from_payload(payload, "projects")
    profile.skills = _list_from_payload(payload, "skills")
    profile.certificates = _list_from_payload(payload, "certificates")
    profile.languages = _list_from_payload(payload, "languages")
    profile.target_directions = _list_from_payload(payload, "target_directions")
    profile.confirmed_fields = _list_from_payload(payload, "confirmed_fields") or list(payload.keys())
    profile.low_confidence_fields = _list_from_payload(payload, "low_confidence_fields")
    session.flush()
    logger.info(
        format_log(
            "profile.match_payload_upserted",
            student_account_id=student_account_id,
            profile_version=profile.profile_version,
            school_name=profile.school_name,
            major=profile.major,
            grade=profile.grade,
            skills_count=len(profile.skills or []),
            internship_count=len(profile.internships or []),
            project_count=len(profile.projects or []),
            target_directions=summarize_values(profile.target_directions),
            confirmed_fields=summarize_values(profile.confirmed_fields),
            low_confidence_fields=summarize_values(profile.low_confidence_fields),
            availability=summarize_mapping(profile.availability),
        )
    )
    return profile
