from datetime import UTC, datetime

from app.models.enums import RecommendationLevel
from app.models.jobs import Job
from app.models.students import StudentProfile
from app.recommendations.scoring import role_fuzzy_match, role_tokens, score_job_for_student


def test_role_matcher_ports_vendor_semantics() -> None:
    assert role_fuzzy_match("Senior AI Engineer", "AI Engineer Senior")
    assert not role_fuzzy_match("Full Stack Engineer Foundation", "Full Stack Engineer Guarded Releases")
    assert "engineer" in role_tokens("Senior AI Engineer")


def test_vendor_scoring_prefers_high_match_case(session, student_account_id) -> None:  # type: ignore[no-untyped-def]
    preference = session.query(__import__("app.models.students", fromlist=["StudentPreference"]).StudentPreference).one()
    job = session.query(Job).filter(Job.city == "Shanghai").one()
    profile = StudentProfile(
        student_account_id=student_account_id,
        school_name="Test University",
        major="Computer Science",
        grade="2026",
        skills=["Python", "RAG", "AWS"],
        projects=[{"title": "AI Engineer Project"}],
        internships=[{"title": "AI Engineer Intern"}],
        target_directions=["AI Engineer"],
        availability={},
        certificates=[],
        languages=[],
        confirmed_fields=[],
        low_confidence_fields=[],
    )

    scored = score_job_for_student(
        preference=preference,
        profile=profile,
        job=job,
        now=datetime(2026, 6, 15, tzinfo=UTC),
    )

    assert scored.level in {RecommendationLevel.HIGH_MATCH, RecommendationLevel.WORTH_TRYING}
    assert scored.score >= 70
    assert scored.match_reasons


def test_vendor_scoring_rejects_onsite_salary_mismatch_case(session) -> None:  # type: ignore[no-untyped-def]
    models = __import__("app.models.students", fromlist=["StudentPreference"])
    preference = session.query(models.StudentPreference).one()
    preference.salary_expectation = "180-220"
    preference.accept_remote = True
    job = session.query(Job).filter(Job.city == "New York").one()

    scored = score_job_for_student(
        preference=preference,
        profile=None,
        job=job,
        now=datetime(2026, 6, 15, tzinfo=UTC),
    )

    assert scored.level is RecommendationLevel.NOT_RECOMMENDED
    assert scored.recommendation_band == "reject"
