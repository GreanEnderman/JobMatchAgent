from __future__ import annotations

import uuid
from datetime import datetime

from sqlalchemy import Boolean, ForeignKey, Index, Integer, String, Text
from sqlalchemy.orm import Mapped, mapped_column
from sqlalchemy.types import JSON, DateTime, Uuid

from app.models.base import Base, TimestampMixin, UUIDPrimaryKeyMixin, enum_type
from app.models.enums import JobQualityStatus, JobSourceType, JobStatus, JobType


class Job(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    __tablename__ = "jobs"
    __table_args__ = (
        Index("ix_jobs_city", "city"),
        Index("ix_jobs_job_type", "job_type"),
        Index("ix_jobs_status", "status"),
        Index("ix_jobs_source_type", "source_type"),
    )

    title: Mapped[str] = mapped_column(String(300), nullable=False)
    company_name: Mapped[str] = mapped_column(String(200), nullable=False)
    city: Mapped[str | None] = mapped_column(String(120))
    country: Mapped[str | None] = mapped_column(String(120))
    location_text: Mapped[str | None] = mapped_column(String(300))
    is_remote: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    remote_type: Mapped[str | None] = mapped_column(String(40))
    industry: Mapped[str | None] = mapped_column(String(120))
    job_category: Mapped[str | None] = mapped_column(String(120))
    description: Mapped[str] = mapped_column(Text, nullable=False)
    requirements: Mapped[str | None] = mapped_column(Text)
    skills: Mapped[list[object]] = mapped_column(JSON, default=list, nullable=False)
    must_have_skills: Mapped[list[object]] = mapped_column(JSON, default=list, nullable=False)
    nice_to_have_skills: Mapped[list[object]] = mapped_column(JSON, default=list, nullable=False)
    salary_min: Mapped[int | None] = mapped_column(Integer)
    salary_max: Mapped[int | None] = mapped_column(Integer)
    salary_currency: Mapped[str | None] = mapped_column(String(16))
    salary_text: Mapped[str | None] = mapped_column(String(200))
    job_type: Mapped[JobType] = mapped_column(
        enum_type(JobType),
        default=JobType.OTHER,
        nullable=False,
    )
    source_type: Mapped[JobSourceType] = mapped_column(
        enum_type(JobSourceType),
        default=JobSourceType.ATS,
        nullable=False,
    )
    source_url: Mapped[str | None] = mapped_column(String(1000))
    publish_time: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    deadline: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    status: Mapped[JobStatus] = mapped_column(
        enum_type(JobStatus),
        default=JobStatus.RECRUITING,
        nullable=False,
    )
    quality_status: Mapped[JobQualityStatus] = mapped_column(
        enum_type(JobQualityStatus),
        default=JobQualityStatus.NORMAL,
        nullable=False,
    )
    inferred_seniority: Mapped[str | None] = mapped_column(String(40))
    inferred_domains: Mapped[list[object]] = mapped_column(JSON, default=list, nullable=False)
    job_metadata: Mapped[dict[str, object]] = mapped_column("metadata", JSON, default=dict, nullable=False)


class JobSourceMapping(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    __tablename__ = "job_source_mappings"
    __table_args__ = (
        Index("ix_job_source_mappings_job_id", "job_id"),
        Index("ix_job_source_mappings_source_type", "source_type"),
    )

    job_id: Mapped[uuid.UUID] = mapped_column(Uuid, ForeignKey("jobs.id"), nullable=False)
    source_type: Mapped[JobSourceType] = mapped_column(enum_type(JobSourceType), nullable=False)
    source_name: Mapped[str | None] = mapped_column(String(120))
    source_url: Mapped[str | None] = mapped_column(String(1000))
