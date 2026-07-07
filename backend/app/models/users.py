from __future__ import annotations

import uuid
from datetime import date

from sqlalchemy import Date, ForeignKey, Index, String
from sqlalchemy.orm import Mapped, mapped_column, relationship
from sqlalchemy.types import Uuid

from app.models.base import Base, TimestampMixin, UUIDPrimaryKeyMixin, enum_type
from app.models.enums import AccountStatus, UserRole


class User(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    __tablename__ = "users"

    role: Mapped[UserRole] = mapped_column(enum_type(UserRole), nullable=False)
    name: Mapped[str] = mapped_column(String(120), nullable=False)
    email: Mapped[str | None] = mapped_column(String(255), unique=True)
    status: Mapped[AccountStatus] = mapped_column(
        enum_type(AccountStatus),
        default=AccountStatus.ACTIVE,
        nullable=False,
    )

    student_account: Mapped["StudentAccount | None"] = relationship(back_populates="user")


class School(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    __tablename__ = "schools"

    name: Mapped[str] = mapped_column(String(200), nullable=False, unique=True)

    student_accounts: Mapped[list["StudentAccount"]] = relationship(back_populates="school")


class StudentAccount(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    __tablename__ = "student_accounts"
    __table_args__ = (
        Index("ix_student_accounts_school_id", "school_id"),
        Index("ix_student_accounts_major", "major"),
        Index("ix_student_accounts_grade", "grade"),
    )

    user_id: Mapped[uuid.UUID] = mapped_column(
        Uuid,
        ForeignKey("users.id"),
        nullable=False,
        unique=True,
    )
    school_id: Mapped[uuid.UUID] = mapped_column(Uuid, ForeignKey("schools.id"), nullable=False)
    student_number: Mapped[str | None] = mapped_column(String(80))
    major: Mapped[str | None] = mapped_column(String(160))
    grade: Mapped[str | None] = mapped_column(String(80))
    graduation_date: Mapped[date | None] = mapped_column(Date)

    user: Mapped[User] = relationship(back_populates="student_account")
    school: Mapped[School] = relationship(back_populates="student_accounts")
