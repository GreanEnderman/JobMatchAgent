from __future__ import annotations

import uuid
from datetime import datetime

from sqlalchemy import ForeignKey, Index, Integer, String, Text
from sqlalchemy.orm import Mapped, mapped_column
from sqlalchemy.types import JSON, DateTime, Uuid

from app.models.base import Base, TimestampMixin, UUIDPrimaryKeyMixin, enum_type
from app.models.enums import TaskRunStatus, TaskTriggerSource


class TaskRun(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    __tablename__ = "task_runs"
    __table_args__ = (
        Index("ix_task_runs_task_type", "task_type"),
        Index("ix_task_runs_status", "status"),
    )

    task_id: Mapped[str] = mapped_column(String(100), nullable=False, unique=True)
    task_type: Mapped[str] = mapped_column(String(80), nullable=False)
    trigger_source: Mapped[TaskTriggerSource] = mapped_column(
        enum_type(TaskTriggerSource),
        nullable=False,
    )
    status: Mapped[TaskRunStatus] = mapped_column(
        enum_type(TaskRunStatus),
        default=TaskRunStatus.QUEUED,
        nullable=False,
    )
    input_summary: Mapped[dict[str, object]] = mapped_column(JSON, default=dict, nullable=False)
    output_summary: Mapped[dict[str, object]] = mapped_column(JSON, default=dict, nullable=False)
    error_reason: Mapped[str | None] = mapped_column(Text)
    started_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    finished_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    related_entity_type: Mapped[str | None] = mapped_column(String(80))
    related_entity_id: Mapped[uuid.UUID | None] = mapped_column(Uuid)


class RecommendationRunLog(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    __tablename__ = "recommendation_run_logs"
    __table_args__ = (
        Index("ix_recommendation_run_logs_task_run_id", "task_run_id"),
        Index("ix_recommendation_run_logs_student_account_id", "student_account_id"),
    )

    task_run_id: Mapped[uuid.UUID | None] = mapped_column(Uuid, ForeignKey("task_runs.id"))
    student_account_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid,
        ForeignKey("student_accounts.id"),
    )
    student_profile_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid,
        ForeignKey("student_profiles.id"),
    )
    scoring_version: Mapped[str] = mapped_column(String(80), nullable=False)
    explanation_version: Mapped[str | None] = mapped_column(String(80))
    candidate_count: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    recommended_count: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    high_match_count: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    input_summary: Mapped[dict[str, object]] = mapped_column(JSON, default=dict, nullable=False)
    output_summary: Mapped[dict[str, object]] = mapped_column(JSON, default=dict, nullable=False)
    error_reason: Mapped[str | None] = mapped_column(Text)
