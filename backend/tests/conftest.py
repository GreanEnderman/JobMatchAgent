from __future__ import annotations

import uuid
from collections.abc import Generator

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import Session, sessionmaker
from sqlalchemy.pool import StaticPool

from app.core.database import get_session
from app.main import app
from app.models import Base
from app.models.enums import JobSourceType, JobStatus, JobType, UserRole
from app.models.jobs import Job
from app.models.students import StudentPreference
from app.models.users import School, StudentAccount, User


@pytest.fixture()
def session() -> Generator[Session, None, None]:
    engine = create_engine(
        "sqlite:///:memory:",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )
    TestingSessionLocal = sessionmaker(bind=engine, autocommit=False, autoflush=False)
    Base.metadata.create_all(bind=engine)
    db = TestingSessionLocal()
    try:
        school = School(name="Test University")
        user = User(role=UserRole.STUDENT, name="Test Student", email="student@example.com")
        db.add_all([school, user])
        db.flush()
        account = StudentAccount(
            user_id=user.id,
            school_id=school.id,
            major="Computer Science",
            grade="2026",
        )
        db.add(account)
        db.flush()
        db.add(
            StudentPreference(
                student_account_id=account.id,
                target_cities=["Shanghai"],
                target_industries=["AI"],
                target_job_types=[JobType.INTERNSHIP.value],
                constraints={"target_directions": ["AI Engineer"]},
            )
        )
        db.add_all(
            [
                Job(
                    title="AI Engineer Intern",
                    company_name="Example AI",
                    city="Shanghai",
                    country="China",
                    location_text="Shanghai, China",
                    is_remote=True,
                    remote_type="remote",
                    description="Python RAG AWS internship role",
                    requirements="Python, RAG, AWS",
                    skills=["Python", "RAG", "AWS"],
                    must_have_skills=["Python", "RAG", "AWS"],
                    salary_min=180,
                    salary_max=220,
                    salary_currency="CNY",
                    job_type=JobType.INTERNSHIP,
                    source_type=JobSourceType.ATS,
                    source_url="https://boards.greenhouse.io/example/jobs/1",
                    status=JobStatus.RECRUITING,
                    inferred_seniority="junior",
                ),
                Job(
                    title="Onsite Data Platform Manager",
                    company_name="Example Data",
                    city="New York",
                    country="USA",
                    location_text="New York, USA",
                    is_remote=False,
                    remote_type="onsite",
                    description="Spark Scala leadership role",
                    requirements="Spark, Scala, leadership",
                    skills=["Spark", "Scala", "Leadership"],
                    must_have_skills=["Spark", "Scala", "Leadership", "Management"],
                    salary_min=140,
                    salary_max=160,
                    salary_currency="USD",
                    job_type=JobType.FULLTIME,
                    source_type=JobSourceType.ATS,
                    source_url="https://jobs.lever.co/example/2",
                    status=JobStatus.RECRUITING,
                    inferred_seniority="staff",
                ),
            ]
        )
        db.commit()
        yield db
    finally:
        db.close()


@pytest.fixture()
def client(session: Session) -> Generator[TestClient, None, None]:
    def override_get_session() -> Generator[Session, None, None]:
        yield session

    app.dependency_overrides[get_session] = override_get_session
    try:
        yield TestClient(app)
    finally:
        app.dependency_overrides.clear()


@pytest.fixture()
def student_account_id(session: Session) -> uuid.UUID:
    account = session.query(StudentAccount).one()
    return account.id
