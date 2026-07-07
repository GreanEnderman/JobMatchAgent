from __future__ import annotations

import uuid

from sqlalchemy import CheckConstraint, ForeignKey, Index, Integer, String, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column
from sqlalchemy.types import JSON, Uuid

from app.models.base import Base, TimestampMixin, UUIDPrimaryKeyMixin, enum_type
from app.models.enums import RecommendationLevel


class Recommendation(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    __tablename__ = "recommendations"
    __table_args__ = (
        CheckConstraint("score >= 0 AND score <= 100", name="score_between_0_and_100"),
        UniqueConstraint(
            "student_account_id",
            "job_id",
            "scoring_version",
            name="uq_recommendations_student_job_scoring_version",
        ),
        Index("ix_recommendations_student_account_id", "student_account_id"),
        Index("ix_recommendations_job_id", "job_id"),
        Index("ix_recommendations_level", "level"),
    )

    student_account_id: Mapped[uuid.UUID] = mapped_column(
        Uuid,
        ForeignKey("student_accounts.id"),
        nullable=False,
    )
    student_profile_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid,
        ForeignKey("student_profiles.id"),
    )
    job_id: Mapped[uuid.UUID] = mapped_column(Uuid, ForeignKey("jobs.id"), nullable=False)
    score: Mapped[int] = mapped_column(Integer, nullable=False)
    level: Mapped[RecommendationLevel] = mapped_column(
        enum_type(RecommendationLevel),
        nullable=False,
    )
    match_reasons: Mapped[list[object]] = mapped_column(JSON, default=list, nullable=False)
    missing_requirements: Mapped[list[object]] = mapped_column(JSON, default=list, nullable=False)
    risk_warnings: Mapped[list[object]] = mapped_column(JSON, default=list, nullable=False)
    suggested_action: Mapped[str | None] = mapped_column(String(200))
    scoring_version: Mapped[str] = mapped_column(String(80), nullable=False)
    explanation_version: Mapped[str | None] = mapped_column(String(80))
    status: Mapped[str] = mapped_column(String(40), default="active", nullable=False)
