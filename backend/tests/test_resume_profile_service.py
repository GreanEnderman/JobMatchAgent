from app.models.enums import ResumeParseStatus
from app.students.profiles import upsert_student_profile_from_confirmed_resume
from app.students.resumes import create_text_resume_submission


def test_create_text_resume_submission_parses_payload(session, student_account_id) -> None:  # type: ignore[no-untyped-def]
    submission = create_text_resume_submission(
        session,
        student_account_id,
        "Test University\n专业: Computer Science\n实习经历\nAI Intern\nPython SQL Tableau",
    )

    assert submission.parse_status is ResumeParseStatus.PARSED
    assert submission.parsed_payload["education"]


def test_confirmed_resume_creates_student_profile(session, student_account_id) -> None:  # type: ignore[no-untyped-def]
    submission = create_text_resume_submission(
        session,
        student_account_id,
        "Test University\n专业: Computer Science\n项目经历\nAI Project\nPython RAG AWS",
    )
    profile = upsert_student_profile_from_confirmed_resume(
        session,
        student_account_id=student_account_id,
        submission=submission,
        confirmed_payload={
            "education": {"school_name": "Test University", "major": "Computer Science", "grade": "2026"},
            "skills": ["Python", "RAG", "AWS"],
            "projects": [{"title": "AI Project"}],
            "target_directions": ["AI Engineer"],
        },
    )

    assert profile.profile_version >= 1
    assert "Python" in profile.skills
