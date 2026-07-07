from __future__ import annotations

from collections.abc import Generator
import json
import uuid

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import Session, sessionmaker
from sqlalchemy.pool import StaticPool

from app.core.config import get_settings
from app.core.database import get_session
from app.jobs import source_sync
from app.main import app
from app.models import Base
from app.models.enums import JobType, UserRole
from app.models.jobs import Job
from app.models.students import StudentPreference, StudentProfile
from app.models.users import School, StudentAccount, User


@pytest.fixture()
def sync_session(monkeypatch: pytest.MonkeyPatch) -> Generator[Session, None, None]:
    monkeypatch.setenv(
        "JOB_SYNC_SOURCES",
        json.dumps(
            [
                {
                    "provider": "greenhouse",
                    "name": "China Greenhouse",
                    "careers_url": "https://job-boards.greenhouse.io/china-greenhouse",
                    "api": "https://boards-api.greenhouse.io/v1/boards/china-greenhouse/jobs",
                },
                {
                    "provider": "ashby",
                    "name": "Global Ashby",
                    "careers_url": "https://jobs.ashbyhq.com/global-ashby",
                },
            ]
        ),
    )
    get_settings.cache_clear()
    engine = create_engine(
        "sqlite:///:memory:",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )
    testing_session_local = sessionmaker(bind=engine, autocommit=False, autoflush=False)
    Base.metadata.create_all(bind=engine)
    db = testing_session_local()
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
                target_job_types=[JobType.INTERNSHIP.value, JobType.FULLTIME.value],
                constraints={"target_directions": ["AI Engineer"]},
                accept_remote=True,
            )
        )
        db.add(
            StudentProfile(
                student_account_id=account.id,
                school_name="Test University",
                major="Computer Science",
                grade="2026",
                availability={"type": "internship"},
                internships=[{"title": "AI Intern", "detail": "Built internal ranking tools with Python and SQL"}],
                projects=[{"title": "RAG Search", "detail": "Built recommendation workflows with FastAPI"}],
                skills=["Python", "SQL", "FastAPI", "RAG", "React"],
                certificates=[],
                languages=["English"],
                target_directions=["AI Engineer"],
                confirmed_fields=["education", "skills", "projects"],
                low_confidence_fields=[],
                profile_version=1,
            )
        )
        db.commit()
        yield db
    finally:
        get_settings.cache_clear()
        db.close()


@pytest.fixture()
def sync_client(sync_session: Session, monkeypatch: pytest.MonkeyPatch) -> Generator[TestClient, None, None]:
    def override_get_session() -> Generator[Session, None, None]:
        yield sync_session

    def fake_fetch(url: str, *, timeout: int = 10):  # type: ignore[no-untyped-def]
        if url.endswith('/jobs') and "china-greenhouse" in url:
            return {
                "jobs": [
                    {
                        "id": 1,
                        "title": "AI Engineer Intern",
                        "absolute_url": "https://boards.greenhouse.io/china-greenhouse/jobs/1",
                        "location": {"name": "Shanghai, China"},
                        "first_published": "2026-06-15T12:00:00Z",
                    }
                ]
            }
        if url.endswith('/jobs/1?content=true') and "china-greenhouse" in url:
            return {
                "company_name": "China Greenhouse",
                "location": {"name": "Shanghai, China"},
                "content": """
                    <h2>About the role</h2>
                    <p>Build AI product features with the search and recommendation team.</p>
                    <h2>Responsibilities</h2>
                    <ul><li>Ship FastAPI services</li><li>Work with React product surfaces</li></ul>
                    <h2>Requirements</h2>
                    <ul><li>Strong Python fundamentals</li><li>Experience with SQL and APIs</li></ul>
                    <h2>Nice to have</h2>
                    <ul><li>Exposure to RAG workflows</li></ul>
                """,
                "departments": [{"name": "Applied AI"}],
                "offices": [{"name": "Shanghai, Pudong"}],
                "metadata": [
                    {"name": "Openings", "value": "2 openings"},
                    {"name": "Benefits", "value": ["mentor support", "return offer track"]},
                    {"name": "Recruiter", "value": "Luna Chen"},
                ],
            }
        if "global-ashby" in url:
            return {
                "jobs": [
                    {
                        "title": "Backend Engineer",
                        "jobUrl": "https://jobs.ashbyhq.com/global-ashby/job-1",
                        "location": "Singapore",
                        "publishedAt": "2026-06-14T10:00:00Z",
                        "descriptionPlain": "About the role\nBuild APIs for internal tools.\nResponsibilities\n- Own Python services\n- Maintain SQL pipelines\nRequirements\n- Python\n- SQL\nNice to have\n- AWS",
                        "employmentType": "fulltime",
                        "workplaceType": "hybrid",
                        "teamName": "Core Platform",
                        "departmentName": "Engineering",
                        "benefits": ["annual health check"],
                        "customFields": [
                            {"title": "Openings", "value": "3"},
                            {"title": "Benefits", "value": ["annual health check", "flex time"]},
                        ],
                    }
                ]
            }
        raise AssertionError(f"unexpected url {url}")

    app.dependency_overrides[get_session] = override_get_session
    monkeypatch.setattr("app.jobs.source_sync._fetch_json", fake_fetch)
    try:
        yield TestClient(app)
    finally:
        app.dependency_overrides.clear()


def test_dev_sync_jobs_imports_real_sources(sync_client: TestClient, sync_session: Session) -> None:
    response = sync_client.post("/dev/sync-jobs")

    assert response.status_code == 200
    payload = response.json()
    assert payload["ok"] is True
    assert payload["summary"]["sources"] == 2
    assert payload["summary"]["created"] == 2
    jobs = sync_session.query(Job).all()
    assert any(job.job_metadata.get("responsibilities") for job in jobs)
    assert any(job.job_metadata.get("benefits") for job in jobs)


def test_recommendations_use_synced_jobs(sync_client: TestClient, sync_session: Session) -> None:
    sync_client.post("/dev/sync-jobs")
    account = sync_session.query(StudentAccount).one()

    recalc = sync_client.post(f"/student/recommendations/recalculate?student_account_id={account.id}")
    assert recalc.status_code == 200
    summary = recalc.json()
    assert summary["candidate_count"] == 2
    assert summary["recommended_count"] >= 1

    listing = sync_client.get(f"/student/recommendations?student_account_id={account.id}")
    assert listing.status_code == 200
    items = listing.json()["items"]
    assert items
    assert {item["title"] for item in items} == {"AI Engineer Intern", "Backend Engineer"}

def test_dev_sync_jobs_continues_when_greenhouse_detail_times_out(
    sync_client: TestClient,
    sync_session: Session,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    def fake_fetch_with_timeout(url: str, *, timeout: int = 10):  # type: ignore[no-untyped-def]
        if url.endswith('/jobs') and "china-greenhouse" in url:
            return {
                "jobs": [
                    {
                        "id": 1,
                        "title": "AI Engineer Intern",
                        "absolute_url": "https://boards.greenhouse.io/china-greenhouse/jobs/1",
                        "location": {"name": "Shanghai, China"},
                        "first_published": "2026-06-15T12:00:00Z",
                    }
                ]
            }
        if url.endswith('/jobs/1?content=true') and "china-greenhouse" in url:
            raise TimeoutError("The read operation timed out")
        if "global-ashby" in url:
            return {
                "jobs": [
                    {
                        "title": "Backend Engineer",
                        "jobUrl": "https://jobs.ashbyhq.com/global-ashby/job-1",
                        "location": "Singapore",
                        "publishedAt": "2026-06-14T10:00:00Z",
                        "descriptionPlain": "About the role\nBuild APIs for internal tools.\nResponsibilities\n- Own Python services\n- Maintain SQL pipelines\nRequirements\n- Python\n- SQL\nNice to have\n- AWS",
                        "employmentType": "fulltime",
                        "workplaceType": "hybrid",
                        "teamName": "Core Platform",
                        "departmentName": "Engineering",
                        "benefits": ["annual health check"],
                        "customFields": [
                            {"title": "Openings", "value": "3"},
                            {"title": "Benefits", "value": ["annual health check", "flex time"]},
                        ],
                    }
                ]
            }
        raise AssertionError(f"unexpected url {url}")

    monkeypatch.setattr(source_sync, "_fetch_json", fake_fetch_with_timeout)

    response = sync_client.post("/dev/sync-jobs")

    assert response.status_code == 200
    payload = response.json()
    assert payload["ok"] is True
    assert payload["summary"]["created"] == 2
    greenhouse_job = sync_session.query(Job).filter_by(title="AI Engineer Intern").one()
    assert greenhouse_job.company_name == "China Greenhouse"
    assert greenhouse_job.source_url == "https://boards.greenhouse.io/china-greenhouse/jobs/1"
    assert greenhouse_job.description is not None
    assert "Source provider: greenhouse" in greenhouse_job.description
    assert greenhouse_job.job_metadata.get("responsibilities") in (None, [])
