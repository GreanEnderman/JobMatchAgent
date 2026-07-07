from sqlalchemy import create_engine, select
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from app.dev.seed import DEV_STUDENT_EMAIL, seed_dev_data
from app.models.jobs import Job
from app.models.students import StudentPreference, StudentProfile
from app.models.users import StudentAccount, User


def test_seed_dev_data_creates_student_and_jobs(monkeypatch) -> None:
    engine = create_engine(
        "sqlite:///:memory:",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )
    session_local = sessionmaker(bind=engine, autocommit=False, autoflush=False)

    monkeypatch.setattr("app.dev.seed.engine", engine)
    monkeypatch.setattr("app.dev.seed.SessionLocal", session_local)
    monkeypatch.setattr("app.dev.seed._seeded", False)

    student_account_id = seed_dev_data()

    with session_local() as session:
        user = session.scalar(select(User).where(User.email == DEV_STUDENT_EMAIL))
        assert user is not None

        account = session.scalar(select(StudentAccount).where(StudentAccount.user_id == user.id))
        assert account is not None
        assert str(account.id) == student_account_id

        preference = session.scalar(
            select(StudentPreference).where(StudentPreference.student_account_id == account.id)
        )
        assert preference is not None
        assert "Shanghai" in preference.target_cities

        profile = session.scalar(
            select(StudentProfile).where(StudentProfile.student_account_id == account.id)
        )
        assert profile is not None
        assert "Python" in profile.skills

        jobs = session.scalars(select(Job)).all()
        assert len(jobs) == 3
