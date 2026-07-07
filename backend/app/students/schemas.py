from __future__ import annotations

from datetime import date, datetime
from uuid import UUID

from pydantic import BaseModel, Field


class StudentPreferenceUpdateRequest(BaseModel):
    target_cities: list[str] = Field(default_factory=list)
    target_industries: list[str] = Field(default_factory=list)
    target_job_types: list[str] = Field(default_factory=list)
    target_directions: list[str] = Field(default_factory=list)
    company_preferences: dict[str, object] = Field(default_factory=dict)
    salary_expectation: str | None = None
    accept_remote: bool | None = None
    accept_relocation: bool | None = None
    accept_small_company: bool | None = None
    prefer_large_company: bool | None = None
    constraints: dict[str, object] = Field(default_factory=dict)


class CompletionResponse(BaseModel):
    score: int
    completed_items: list[str]
    missing_items: list[str]


class StudentPreferenceResponse(BaseModel):
    student_account_id: UUID
    target_cities: list[object]
    target_industries: list[object]
    target_job_types: list[object]
    target_directions: list[object]
    company_preferences: dict[str, object]
    salary_expectation: str | None
    accept_remote: bool | None
    accept_relocation: bool | None
    accept_small_company: bool | None
    prefer_large_company: bool | None
    constraints: dict[str, object]
    preference_tags: list[object]
    completion: CompletionResponse
    updated_at: datetime | None


class ResumeTextSubmissionRequest(BaseModel):
    student_account_id: UUID
    raw_text: str


class ResumeSubmissionResponse(BaseModel):
    id: UUID
    student_account_id: UUID
    source_type: str
    file_name: str | None
    file_size: int | None
    parse_status: str
    parsed_payload: dict[str, object]
    confirmed_payload: dict[str, object]
    error_message: str | None
    parser_version: str
    created_at: datetime
    updated_at: datetime


class StudentProfileResponse(BaseModel):
    student_account_id: UUID
    school_name: str | None
    major: str | None
    grade: str | None
    graduation_date: date | None
    availability: dict[str, object]
    internships: list[object]
    projects: list[object]
    skills: list[object]
    certificates: list[object]
    languages: list[object]
    target_directions: list[object]
    confirmed_fields: list[object]
    low_confidence_fields: list[object]
    profile_version: int
    completion: CompletionResponse
    impact_summary: list[str]
    updated_at: datetime | None


class ProfileConfirmRequest(BaseModel):
    student_account_id: UUID
    resume_submission_id: UUID
    confirmed_payload: dict[str, object]
    recalculate: bool = True
