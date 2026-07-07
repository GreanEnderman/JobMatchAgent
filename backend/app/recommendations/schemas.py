from __future__ import annotations

from datetime import datetime
from uuid import UUID

from pydantic import BaseModel, Field


class RecommendationRecalculateResponse(BaseModel):
    student_account_id: UUID
    task_run_id: UUID
    candidate_count: int
    recommended_count: int
    high_match_count: int
    scoring_version: str
    explanation_version: str


class StudentRecommendationItem(BaseModel):
    id: UUID
    job_id: UUID
    title: str
    company_name: str
    city: str | None
    job_type: str
    score: int
    level: str
    match_reasons: list[object]
    missing_requirements: list[object]
    risk_warnings: list[object]
    suggested_action: str | None
    deadline: datetime | None
    posted_at: datetime | None
    saved: bool
    ignored: bool
    applied: bool


class StudentRecommendationListResponse(BaseModel):
    items: list[StudentRecommendationItem]
    total: int
    limit: int
    offset: int
    has_more: bool


class StudentRecommendationDetailResponse(BaseModel):
    item: StudentRecommendationItem
    description: str
    requirements: str | None
    skills: list[object]
    source_url: str | None


class RecommendationFeedbackRequest(BaseModel):
    student_account_id: UUID
    action: str
    metadata: dict[str, object] = Field(default_factory=dict)


class RecommendationFeedbackResponse(BaseModel):
    recommendation_id: UUID
    saved: bool
    ignored: bool
    applied: bool
