from __future__ import annotations

from pydantic import BaseModel, ConfigDict, Field


class ParsedPreferenceLLMResult(BaseModel):
    model_config = ConfigDict(extra="forbid")

    target_cities: list[str] = Field(default_factory=list)
    target_job_types: list[str] = Field(default_factory=list)
    target_directions: list[str] = Field(default_factory=list)
    target_industries: list[str] = Field(default_factory=list)
    salary_expectation: str | None = None
    accept_remote: bool | None = None
    exclusions: list[str] = Field(default_factory=list)
    confidence: float | None = None
    raw_summary: str | None = None


class ParsedResumeLLMResult(BaseModel):
    model_config = ConfigDict(extra="forbid")

    basic_info: dict[str, object] = Field(default_factory=dict)
    education: dict[str, object] = Field(default_factory=dict)
    skills: list[str] = Field(default_factory=list)
    internships: list[dict[str, object]] = Field(default_factory=list)
    projects: list[dict[str, object]] = Field(default_factory=list)
    certificates: list[str] = Field(default_factory=list)
    languages: list[str] = Field(default_factory=list)
    low_confidence_fields: list[dict[str, object]] = Field(default_factory=list)
    parser_notes: list[str] = Field(default_factory=list)
    confidence: float | None = None
