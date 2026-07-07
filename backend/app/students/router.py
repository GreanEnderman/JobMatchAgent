from __future__ import annotations

from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from app.core.database import get_session
from app.models.students import ResumeSubmission, StudentPreference, StudentProfile
from app.recommendations.service import recalculate_recommendations
from app.students.preferences import (
    StudentServiceError,
    calculate_preference_completion,
    get_student_preference,
    upsert_student_preference,
)
from app.students.profiles import (
    build_profile_impact_summary,
    calculate_profile_completion,
    get_student_profile,
    upsert_student_profile_from_confirmed_resume,
)
from app.students.resumes import (
    create_text_resume_submission,
    get_latest_resume_submission,
    get_resume_submission_or_raise,
)
from app.students.schemas import (
    ProfileConfirmRequest,
    ResumeSubmissionResponse,
    ResumeTextSubmissionRequest,
    StudentPreferenceResponse,
    StudentPreferenceUpdateRequest,
    StudentProfileResponse,
)

router = APIRouter(prefix="/student", tags=["student"])


def _status_for_error(error_code: str) -> int:
    if error_code.endswith("_not_found"):
        return 404
    if error_code.endswith("_mismatch"):
        return 403
    if error_code in {"preference_required", "profile_required"}:
        return 409
    return 400


def _target_directions(preference: StudentPreference | None) -> list[object]:
    if preference is None:
        return []
    directions = dict(preference.constraints or {}).get("target_directions")
    return list(directions) if isinstance(directions, list) else []


def _serialize_preference(student_account_id: UUID, preference: StudentPreference | None) -> StudentPreferenceResponse:
    completion = calculate_preference_completion(preference).to_response()
    if preference is None:
        return StudentPreferenceResponse(
            student_account_id=student_account_id,
            target_cities=[],
            target_industries=[],
            target_job_types=[],
            target_directions=[],
            company_preferences={},
            salary_expectation=None,
            accept_remote=None,
            accept_relocation=None,
            accept_small_company=None,
            prefer_large_company=None,
            constraints={},
            preference_tags=[],
            completion=completion,
            updated_at=None,
        )
    return StudentPreferenceResponse(
        student_account_id=preference.student_account_id,
        target_cities=list(preference.target_cities or []),
        target_industries=list(preference.target_industries or []),
        target_job_types=list(preference.target_job_types or []),
        target_directions=_target_directions(preference),
        company_preferences=dict(preference.company_preferences or {}),
        salary_expectation=preference.salary_expectation,
        accept_remote=preference.accept_remote,
        accept_relocation=preference.accept_relocation,
        accept_small_company=preference.accept_small_company,
        prefer_large_company=preference.prefer_large_company,
        constraints=dict(preference.constraints or {}),
        preference_tags=list(preference.preference_tags or []),
        completion=completion,
        updated_at=preference.updated_at,
    )


def _serialize_resume_submission(submission: ResumeSubmission) -> ResumeSubmissionResponse:
    return ResumeSubmissionResponse(
        id=submission.id,
        student_account_id=submission.student_account_id,
        source_type=submission.source_type.value,
        file_name=submission.file_name,
        file_size=submission.file_size,
        parse_status=submission.parse_status.value,
        parsed_payload=dict(submission.parsed_payload or {}),
        confirmed_payload=dict(submission.confirmed_payload or {}),
        error_message=submission.error_message,
        parser_version=submission.parser_version,
        created_at=submission.created_at,
        updated_at=submission.updated_at,
    )


def _serialize_profile(profile: StudentProfile, preference: StudentPreference | None) -> StudentProfileResponse:
    return StudentProfileResponse(
        student_account_id=profile.student_account_id,
        school_name=profile.school_name,
        major=profile.major,
        grade=profile.grade,
        graduation_date=profile.graduation_date,
        availability=dict(profile.availability or {}),
        internships=list(profile.internships or []),
        projects=list(profile.projects or []),
        skills=list(profile.skills or []),
        certificates=list(profile.certificates or []),
        languages=list(profile.languages or []),
        target_directions=list(profile.target_directions or []),
        confirmed_fields=list(profile.confirmed_fields or []),
        low_confidence_fields=list(profile.low_confidence_fields or []),
        profile_version=profile.profile_version,
        completion=calculate_profile_completion(profile, preference).to_response(),
        impact_summary=build_profile_impact_summary(profile, preference),
        updated_at=profile.updated_at,
    )


@router.get("/preferences", response_model=StudentPreferenceResponse)
def get_student_preferences_endpoint(
    student_account_id: UUID,
    session: Session = Depends(get_session),
) -> StudentPreferenceResponse:
    try:
        preference = get_student_preference(session, student_account_id)
    except StudentServiceError as exc:
        raise HTTPException(status_code=_status_for_error(str(exc)), detail=str(exc)) from exc
    return _serialize_preference(student_account_id, preference)


@router.put("/preferences", response_model=StudentPreferenceResponse)
def update_student_preferences_endpoint(
    student_account_id: UUID,
    payload: StudentPreferenceUpdateRequest,
    session: Session = Depends(get_session),
) -> StudentPreferenceResponse:
    try:
        preference = upsert_student_preference(session, student_account_id, payload)
        session.commit()
    except StudentServiceError as exc:
        session.rollback()
        raise HTTPException(status_code=_status_for_error(str(exc)), detail=str(exc)) from exc
    return _serialize_preference(student_account_id, preference)


@router.post("/resume-submissions/text", response_model=ResumeSubmissionResponse)
def create_text_resume_submission_endpoint(
    payload: ResumeTextSubmissionRequest,
    session: Session = Depends(get_session),
) -> ResumeSubmissionResponse:
    try:
        submission = create_text_resume_submission(session, payload.student_account_id, payload.raw_text)
        session.commit()
    except StudentServiceError as exc:
        session.rollback()
        raise HTTPException(status_code=_status_for_error(str(exc)), detail=str(exc)) from exc
    return _serialize_resume_submission(submission)


@router.get("/resume-submissions/latest", response_model=ResumeSubmissionResponse | None)
def get_latest_resume_submission_endpoint(
    student_account_id: UUID,
    session: Session = Depends(get_session),
) -> ResumeSubmissionResponse | None:
    try:
        submission = get_latest_resume_submission(session, student_account_id)
    except StudentServiceError as exc:
        raise HTTPException(status_code=_status_for_error(str(exc)), detail=str(exc)) from exc
    return _serialize_resume_submission(submission) if submission is not None else None


@router.get("/profile", response_model=StudentProfileResponse | None)
def get_student_profile_endpoint(
    student_account_id: UUID,
    session: Session = Depends(get_session),
) -> StudentProfileResponse | None:
    try:
        profile = get_student_profile(session, student_account_id)
        preference = get_student_preference(session, student_account_id)
    except StudentServiceError as exc:
        raise HTTPException(status_code=_status_for_error(str(exc)), detail=str(exc)) from exc
    return _serialize_profile(profile, preference) if profile is not None else None


@router.post("/profile/confirm", response_model=StudentProfileResponse)
def confirm_student_profile_endpoint(
    payload: ProfileConfirmRequest,
    session: Session = Depends(get_session),
) -> StudentProfileResponse:
    try:
        submission = get_resume_submission_or_raise(session, payload.resume_submission_id)
        profile = upsert_student_profile_from_confirmed_resume(
            session,
            student_account_id=payload.student_account_id,
            submission=submission,
            confirmed_payload=payload.confirmed_payload,
        )
        preference = get_student_preference(session, payload.student_account_id)
        if payload.recalculate:
            recalculate_recommendations(session, student_account_id=payload.student_account_id)
        session.commit()
    except StudentServiceError as exc:
        session.rollback()
        raise HTTPException(status_code=_status_for_error(str(exc)), detail=str(exc)) from exc
    return _serialize_profile(profile, preference)
