from __future__ import annotations

import uuid
from datetime import date

from sqlalchemy import Date, ForeignKey, Index, Integer, String, Text
from sqlalchemy.orm import Mapped, mapped_column
from sqlalchemy.types import JSON, Uuid

from app.models.base import Base, TimestampMixin, UUIDPrimaryKeyMixin, enum_type
from app.models.enums import ResumeParseStatus, ResumeSubmissionSourceType


class StudentPreference(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    __tablename__ = "student_preferences"
    __table_args__ = (Index("ix_student_preferences_student_account_id", "student_account_id"),)

    student_account_id: Mapped[uuid.UUID] = mapped_column(
        Uuid,
        ForeignKey("student_accounts.id"),
        nullable=False,
        unique=True,
    )
    target_cities: Mapped[list[object]] = mapped_column(JSON, default=list, nullable=False)
    target_industries: Mapped[list[object]] = mapped_column(JSON, default=list, nullable=False)
    target_job_types: Mapped[list[object]] = mapped_column(JSON, default=list, nullable=False)
    company_preferences: Mapped[dict[str, object]] = mapped_column(JSON, default=dict, nullable=False)
    salary_expectation: Mapped[str | None] = mapped_column(String(200))
    accept_remote: Mapped[bool | None]
    accept_relocation: Mapped[bool | None]
    accept_small_company: Mapped[bool | None]
    prefer_large_company: Mapped[bool | None]
    constraints: Mapped[dict[str, object]] = mapped_column(JSON, default=dict, nullable=False)
    preference_tags: Mapped[list[object]] = mapped_column(JSON, default=list, nullable=False)


class StudentProfile(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    __tablename__ = "student_profiles"
    __table_args__ = (Index("ix_student_profiles_student_account_id", "student_account_id"),)

    student_account_id: Mapped[uuid.UUID] = mapped_column(
        Uuid,
        ForeignKey("student_accounts.id"),
        nullable=False,
        unique=True,
    )
    school_name: Mapped[str | None] = mapped_column(String(200))
    major: Mapped[str | None] = mapped_column(String(160))
    grade: Mapped[str | None] = mapped_column(String(80))
    graduation_date: Mapped[date | None] = mapped_column(Date)
    availability: Mapped[dict[str, object]] = mapped_column(JSON, default=dict, nullable=False)
    internships: Mapped[list[object]] = mapped_column(JSON, default=list, nullable=False)
    projects: Mapped[list[object]] = mapped_column(JSON, default=list, nullable=False)
    skills: Mapped[list[object]] = mapped_column(JSON, default=list, nullable=False)
    certificates: Mapped[list[object]] = mapped_column(JSON, default=list, nullable=False)
    languages: Mapped[list[object]] = mapped_column(JSON, default=list, nullable=False)
    target_directions: Mapped[list[object]] = mapped_column(JSON, default=list, nullable=False)
    confirmed_fields: Mapped[list[object]] = mapped_column(JSON, default=list, nullable=False)
    low_confidence_fields: Mapped[list[object]] = mapped_column(JSON, default=list, nullable=False)
    profile_version: Mapped[int] = mapped_column(Integer, default=1, nullable=False)


class ResumeSubmission(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    __tablename__ = "resume_submissions"
    __table_args__ = (
        Index("ix_resume_submissions_student_account_id", "student_account_id"),
        Index("ix_resume_submissions_parse_status", "parse_status"),
        Index("ix_resume_submissions_created_at", "created_at"),
    )

    student_account_id: Mapped[uuid.UUID] = mapped_column(
        Uuid,
        ForeignKey("student_accounts.id"),
        nullable=False,
    )
    source_type: Mapped[ResumeSubmissionSourceType] = mapped_column(
        enum_type(ResumeSubmissionSourceType),
        nullable=False,
    )
    file_name: Mapped[str | None] = mapped_column(String(255))
    file_size: Mapped[int | None] = mapped_column(Integer)
    raw_text: Mapped[str | None] = mapped_column(Text)
    parse_status: Mapped[ResumeParseStatus] = mapped_column(
        enum_type(ResumeParseStatus),
        default=ResumeParseStatus.PENDING,
        nullable=False,
    )
    parsed_payload: Mapped[dict[str, object]] = mapped_column(JSON, default=dict, nullable=False)
    confirmed_payload: Mapped[dict[str, object]] = mapped_column(JSON, default=dict, nullable=False)
    error_message: Mapped[str | None] = mapped_column(Text)
    parser_version: Mapped[str] = mapped_column(String(80), nullable=False)
