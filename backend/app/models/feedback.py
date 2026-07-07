from __future__ import annotations

import uuid

from sqlalchemy import ForeignKey, Index
from sqlalchemy.orm import Mapped, mapped_column
from sqlalchemy.types import JSON, Uuid

from app.models.base import Base, TimestampMixin, UUIDPrimaryKeyMixin, enum_type
from app.models.enums import FeedbackAction


class JobFeedback(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    __tablename__ = "job_feedback"
    __table_args__ = (
        Index("ix_job_feedback_student_account_id", "student_account_id"),
        Index("ix_job_feedback_job_id", "job_id"),
        Index("ix_job_feedback_recommendation_id", "recommendation_id"),
        Index("ix_job_feedback_action", "action"),
    )

    student_account_id: Mapped[uuid.UUID] = mapped_column(
        Uuid,
        ForeignKey("student_accounts.id"),
        nullable=False,
    )
    job_id: Mapped[uuid.UUID] = mapped_column(Uuid, ForeignKey("jobs.id"), nullable=False)
    recommendation_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid,
        ForeignKey("recommendations.id"),
    )
    action: Mapped[FeedbackAction] = mapped_column(enum_type(FeedbackAction), nullable=False)
    feedback_metadata: Mapped[dict[str, object]] = mapped_column(
        "metadata",
        JSON,
        default=dict,
        nullable=False,
    )
