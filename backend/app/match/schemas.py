from __future__ import annotations

from datetime import date, datetime
from uuid import UUID

from pydantic import BaseModel, Field


class MatchValidationResponse(BaseModel):
    is_valid: bool
    blocking_reasons: list[str] = Field(default_factory=list)
    suggested_next_state: str


class MatchInputDraftResponse(BaseModel):
    student_account_id: UUID
    state: str
    mode: str
    background_text: str
    preference_text: str
    validation: MatchValidationResponse
    completed_items: list[str] = Field(default_factory=list)
    missing_items: list[str] = Field(default_factory=list)
    updated_at: datetime | None = None


class MatchInputDraftUpdateRequest(BaseModel):
    background_text: str = ""
    preference_text: str = ""
    target_cities: list[str] = Field(default_factory=list)
    target_industries: list[str] = Field(default_factory=list)
    target_job_types: list[str] = Field(default_factory=list)
    target_directions: list[str] = Field(default_factory=list)
    salary_expectation: str | None = None
    accept_remote: bool | None = None
    accept_relocation: bool | None = None
    accept_small_company: bool | None = None
    prefer_large_company: bool | None = None


class MatchResumeBasics(BaseModel):
    school_name: str | None = None
    major: str | None = None
    grade: str | None = None
    graduation_date: date | None = None


class MatchResumeSectionItem(BaseModel):
    title: str
    detail: str | None = None


class MatchResumeDraftResponse(BaseModel):
    student_account_id: UUID
    state: str
    basics: MatchResumeBasics
    skills: list[str] = Field(default_factory=list)
    internships: list[MatchResumeSectionItem] = Field(default_factory=list)
    projects: list[MatchResumeSectionItem] = Field(default_factory=list)
    certificates: list[str] = Field(default_factory=list)
    languages: list[str] = Field(default_factory=list)
    target_directions: list[str] = Field(default_factory=list)
    completion_score: int
    validation: MatchValidationResponse
    completed_items: list[str] = Field(default_factory=list)
    missing_items: list[str] = Field(default_factory=list)
    latest_resume_submission_id: UUID | None = None
    updated_at: datetime | None = None


class MatchResumeDraftUpdateRequest(BaseModel):
    basics: MatchResumeBasics
    availability: dict[str, object] = Field(default_factory=dict)
    internships: list[dict[str, object]] = Field(default_factory=list)
    projects: list[dict[str, object]] = Field(default_factory=list)
    skills: list[str] = Field(default_factory=list)
    certificates: list[str] = Field(default_factory=list)
    languages: list[str] = Field(default_factory=list)
    target_directions: list[str] = Field(default_factory=list)
    confirmed_fields: list[str] = Field(default_factory=list)
    recalculate: bool = True


class MatchRecommendationOverview(BaseModel):
    total: int
    saved_count: int
    applied_count: int
    high_match_count: int


class MatchRecommendationTag(BaseModel):
    label: str
    tone: str


class MatchRecommendationCard(BaseModel):
    recommendation_id: UUID
    title: str
    company_name: str
    city: str | None = None
    country: str | None = None
    salary_text: str | None = None
    score: int
    level: str
    score_tone: str
    action_label: str
    action_tone: str
    logo_text: str
    logo_tone: str
    reason_tone: str
    reason_icon: str
    tags: list[MatchRecommendationTag] = Field(default_factory=list)
    reasons: list[str] = Field(default_factory=list)
    risks: list[str] = Field(default_factory=list)
    suggested_action: str | None = None
    saved: bool
    applied: bool
    source_url: str | None = None


class MatchRecommendationListResponse(BaseModel):
    student_account_id: UUID
    state: str
    overview: MatchRecommendationOverview
    status_title: str | None = None
    status_description: str | None = None
    items: list[MatchRecommendationCard] = Field(default_factory=list)


class MatchDetailHeader(BaseModel):
    title: str
    company_name: str
    city: str | None = None
    district: str | None = None
    published_text: str | None = None
    salary_text: str | None = None
    openings_text: str | None = None
    benefits: list[str] = Field(default_factory=list)


class MatchDetailInsight(BaseModel):
    title: str
    text: str
    icon: str


class MatchDetailRequirementCard(BaseModel):
    title: str
    text: str
    icon: str


class MatchDetailRecruiter(BaseModel):
    name: str
    role: str
    quote: str
    initials: str


class MatchDetailFact(BaseModel):
    label: str
    value: str


class MatchRecommendationDetailResponse(BaseModel):
    student_account_id: UUID
    recommendation_id: UUID
    state: str
    title: str
    company_name: str
    city: str | None = None
    country: str | None = None
    salary_text: str | None = None
    score: int
    level: str
    action_label: str
    header: MatchDetailHeader
    score_label: str
    summary: str
    recruiter: MatchDetailRecruiter
    facts: list[MatchDetailFact] = Field(default_factory=list)
    recommendation_cards: list[MatchDetailInsight] = Field(default_factory=list)
    requirement_cards: list[MatchDetailRequirementCard] = Field(default_factory=list)
    work_content: list[str] = Field(default_factory=list)
    ideal_profile: list[str] = Field(default_factory=list)
    description: str
    requirements: str | None = None
    skills: list[str] = Field(default_factory=list)
    skill_tags: list[str] = Field(default_factory=list)
    reasons: list[str] = Field(default_factory=list)
    missing_requirements: list[str] = Field(default_factory=list)
    risk_warnings: list[str] = Field(default_factory=list)
    expired: bool = False
    suggested_action: str | None = None
    saved: bool
    applied: bool
    source_url: str | None = None


class MatchRecommendationRunResponse(BaseModel):
    task_run_id: UUID
    student_account_id: UUID
    status: str
    progress_stage: str
    next_href: str | None = None
    error_code: str | None = None


class MatchRecommendationActionResponse(BaseModel):
    recommendation_id: UUID
    state: str
    saved: bool
    ignored: bool
    applied: bool




