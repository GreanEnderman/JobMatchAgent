from __future__ import annotations

from collections.abc import Sequence
from threading import Lock
from uuid import UUID

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.core.database import SessionLocal, engine
from app.models import Base
from app.models.enums import JobSourceType, JobStatus, JobType, ResumeParseStatus, ResumeSubmissionSourceType, UserRole
from app.models.jobs import Job
from app.models.students import ResumeSubmission, StudentPreference, StudentProfile
from app.models.users import School, StudentAccount, User

DEV_STUDENT_EMAIL = "dev-student@jobmatch.local"
DEV_SCHOOL_NAME = "JobMatch Dev University"
DEV_USER_ID = UUID("11111111-1111-1111-1111-111111111111")
DEV_SCHOOL_ID = UUID("22222222-2222-2222-2222-222222222222")
DEV_STUDENT_ACCOUNT_ID = UUID("00000000-0000-0000-0000-000000000000")
_seed_lock = Lock()
_seeded = False


def _ensure_school(session: Session) -> School:
    school = session.get(School, DEV_SCHOOL_ID) or session.scalar(
        select(School).where(School.name == DEV_SCHOOL_NAME)
    )
    if school is None:
        school = School(id=DEV_SCHOOL_ID, name=DEV_SCHOOL_NAME)
        session.add(school)
        session.flush()
    return school


def _ensure_student_account(session: Session) -> StudentAccount:
    user = session.get(User, DEV_USER_ID) or session.scalar(select(User).where(User.email == DEV_STUDENT_EMAIL))
    if user is None:
        user = User(id=DEV_USER_ID, role=UserRole.STUDENT, name="Dev Student", email=DEV_STUDENT_EMAIL)
        session.add(user)
        session.flush()

    account = session.get(StudentAccount, DEV_STUDENT_ACCOUNT_ID) or session.scalar(
        select(StudentAccount).where(StudentAccount.user_id == user.id)
    )
    if account is None:
        school = _ensure_school(session)
        account = StudentAccount(
            id=DEV_STUDENT_ACCOUNT_ID,
            user_id=user.id,
            school_id=school.id,
            major="Computer Science",
            grade="2026",
        )
        session.add(account)
        session.flush()
    return account


def _ensure_preference(session: Session, account: StudentAccount) -> None:
    preference = session.scalar(
        select(StudentPreference).where(StudentPreference.student_account_id == account.id)
    )
    if preference is not None:
        return

    session.add(
        StudentPreference(
            student_account_id=account.id,
            target_cities=["Shanghai", "Shenzhen"],
            target_industries=["AI", "Enterprise Software"],
            target_job_types=[JobType.INTERNSHIP.value, JobType.CAMPUS_FULLTIME.value],
            company_preferences={"stage": ["growth", "late_stage"]},
            salary_expectation="8k-15k CNY/month",
            accept_remote=True,
            accept_relocation=True,
            accept_small_company=True,
            prefer_large_company=False,
            constraints={"target_directions": ["AI Engineer", "Backend Engineer"]},
            preference_tags=["china-first", "ats-priority"],
        )
    )


def _ensure_profile(session: Session, account: StudentAccount) -> None:
    profile = session.scalar(select(StudentProfile).where(StudentProfile.student_account_id == account.id))
    if profile is not None:
        return

    session.add(
        StudentProfile(
            student_account_id=account.id,
            school_name=DEV_SCHOOL_NAME,
            major="Computer Science",
            grade="2026",
            availability={"internship": "immediate", "weekly_days": 5},
            internships=[
                {
                    "company": "Example AI Lab",
                    "title": "ML Engineer Intern",
                    "highlights": ["Built RAG workflow", "Improved retrieval quality"],
                }
            ],
            projects=[
                {
                    "name": "Campus Job Recommender",
                    "highlights": ["FastAPI", "Next.js", "vector retrieval"],
                }
            ],
            skills=["Python", "FastAPI", "SQL", "RAG", "AWS"],
            certificates=[],
            languages=["Chinese", "English"],
            target_directions=["AI Engineer", "Backend Engineer"],
            confirmed_fields=["school_name", "major", "skills", "projects"],
            low_confidence_fields=[],
            profile_version=1,
        )
    )


def _ensure_resume_submission(session: Session, account: StudentAccount) -> None:
    submission = session.scalar(
        select(ResumeSubmission).where(ResumeSubmission.student_account_id == account.id)
    )
    if submission is not None:
        return

    parsed_payload = {
        "school_name": DEV_SCHOOL_NAME,
        "major": "Computer Science",
        "grade": "2026",
        "skills": ["Python", "FastAPI", "SQL", "RAG", "AWS"],
        "projects": [{"name": "Campus Job Recommender"}],
    }
    session.add(
        ResumeSubmission(
            student_account_id=account.id,
            source_type=ResumeSubmissionSourceType.PASTED_TEXT,
            raw_text="Dev resume seed for /match local verification.",
            parse_status=ResumeParseStatus.CONFIRMED,
            parsed_payload=parsed_payload,
            confirmed_payload=parsed_payload,
            parser_version="seed-v1",
        )
    )


def _ensure_jobs(session: Session) -> None:
    existing_titles = {
        value
        for value in session.scalars(
            select(Job.title).where(Job.source_url.in_(_seed_job_source_urls()))
        )
    }
    for job in _seed_jobs():
        if job.title in existing_titles:
            continue
        session.add(job)


def _seed_job_source_urls() -> Sequence[str]:
    return (
        "https://boards.greenhouse.io/example/jobs/seed-1",
        "https://jobs.lever.co/example/seed-2",
        "https://boards.greenhouse.io/example/jobs/seed-3",
    )


def _seed_jobs() -> list[Job]:
    return [
        Job(
            title="AI Engineer Intern",
            company_name="Example AI",
            city="Shanghai",
            country="China",
            location_text="Shanghai, China",
            is_remote=True,
            remote_type="remote",
            description="Python RAG AWS internship role for production AI features.",
            requirements="Python, RAG, AWS",
            skills=["Python", "RAG", "AWS"],
            must_have_skills=["Python", "RAG", "AWS"],
            salary_min=180,
            salary_max=220,
            salary_currency="CNY",
            job_type=JobType.INTERNSHIP,
            source_type=JobSourceType.ATS,
            source_url="https://boards.greenhouse.io/example/jobs/seed-1",
            status=JobStatus.RECRUITING,
            inferred_seniority="junior",
        ),
        Job(
            title="Backend Engineer Campus Hire",
            company_name="Example Cloud",
            city="Shenzhen",
            country="China",
            location_text="Shenzhen, China",
            is_remote=False,
            remote_type="onsite",
            description="Backend role focused on APIs, SQL, and cloud services.",
            requirements="Python, SQL, API development",
            skills=["Python", "SQL", "APIs"],
            must_have_skills=["Python", "SQL"],
            salary_min=20,
            salary_max=28,
            salary_currency="CNY",
            salary_text="20k-28k CNY/month",
            job_type=JobType.CAMPUS_FULLTIME,
            source_type=JobSourceType.ATS,
            source_url="https://jobs.lever.co/example/seed-2",
            status=JobStatus.RECRUITING,
            inferred_seniority="junior",
        ),
        Job(
            title="Data Platform Manager",
            company_name="Example Data",
            city="New York",
            country="USA",
            location_text="New York, USA",
            is_remote=False,
            remote_type="onsite",
            description="Leadership-heavy data platform role.",
            requirements="Spark, Scala, leadership",
            skills=["Spark", "Scala", "Leadership"],
            must_have_skills=["Spark", "Scala", "Leadership", "Management"],
            salary_min=140,
            salary_max=160,
            salary_currency="USD",
            job_type=JobType.FULLTIME,
            source_type=JobSourceType.ATS,
            source_url="https://boards.greenhouse.io/example/jobs/seed-3",
            status=JobStatus.RECRUITING,
            inferred_seniority="staff",
        ),
    ]


def seed_dev_data() -> str:
    global _seeded
    if _seeded:
        return str(DEV_STUDENT_ACCOUNT_ID)

    with _seed_lock:
        if _seeded:
            return str(DEV_STUDENT_ACCOUNT_ID)

        Base.metadata.create_all(bind=engine)
        with SessionLocal() as session:
            account = _ensure_student_account(session)
            _ensure_school(session)
            _ensure_preference(session, account)
            _ensure_profile(session, account)
            _ensure_resume_submission(session, account)
            if not get_settings().job_sync_sources:
                _ensure_jobs(session)
            session.commit()

        _seeded = True
        return str(DEV_STUDENT_ACCOUNT_ID)


def get_dev_seed_snapshot(session: Session) -> dict[str, object]:
    account = session.get(StudentAccount, DEV_STUDENT_ACCOUNT_ID)
    user = session.get(User, DEV_USER_ID)
    preference = session.scalar(
        select(StudentPreference).where(StudentPreference.student_account_id == DEV_STUDENT_ACCOUNT_ID)
    )
    profile = session.scalar(
        select(StudentProfile).where(StudentProfile.student_account_id == DEV_STUDENT_ACCOUNT_ID)
    )
    resume_submission = session.scalar(
        select(ResumeSubmission).where(ResumeSubmission.student_account_id == DEV_STUDENT_ACCOUNT_ID)
    )
    jobs = session.scalars(select(Job).where(Job.source_url.in_(_seed_job_source_urls()))).all()
    china_ats_jobs = [
        job
        for job in jobs
        if (job.country or "").lower() == "china" and job.source_type is JobSourceType.ATS
    ]
    return {
        "student_account_id": str(DEV_STUDENT_ACCOUNT_ID),
        "student_email": DEV_STUDENT_EMAIL,
        "student_name": user.name if user is not None else None,
        "school_name": profile.school_name if profile is not None else DEV_SCHOOL_NAME,
        "has_preference": preference is not None,
        "has_profile": profile is not None,
        "has_resume_submission": resume_submission is not None,
        "seed_job_count": len(jobs),
        "china_ats_job_count": len(china_ats_jobs),
        "seed_job_titles": [job.title for job in jobs],
        "target_cities": list(preference.target_cities or []) if preference is not None else [],
        "target_directions": list(profile.target_directions or []) if profile is not None else [],
    }


def main() -> None:
    student_account_id = seed_dev_data()
    print(f"DEV_STUDENT_ACCOUNT_ID={student_account_id}")


if __name__ == "__main__":
    main()
