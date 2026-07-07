from datetime import timedelta

from app.models.base import utc_now
from app.models.jobs import Job
from app.models.students import ResumeSubmission, StudentPreference, StudentProfile


def test_match_profile_endpoints(client, session, student_account_id) -> None:  # type: ignore[no-untyped-def]
    session.add(
        ResumeSubmission(
            student_account_id=student_account_id,
            source_type="pasted_text",
            raw_text="Fudan University\nMajor: Computer Science\nPython RAG internship project",
            parse_status="parsed",
            parsed_payload={},
            confirmed_payload={},
            parser_version="rules-v1",
        )
    )
    session.add(
        StudentProfile(
            student_account_id=student_account_id,
            school_name="Fudan University",
            major="Computer Science",
            grade="2026",
            availability={"type": "internship"},
            internships=[{"title": "AI Intern", "detail": "Worked on retrieval"}],
            projects=[{"title": "RAG Assistant", "detail": "Built with Python"}],
            skills=["Python", "RAG"],
            certificates=[],
            languages=["English"],
            target_directions=["AI Engineer"],
            confirmed_fields=["education", "skills"],
            low_confidence_fields=[],
            profile_version=1,
        )
    )
    session.commit()

    input_response = client.get(f"/match/profile/input?student_account_id={student_account_id}")
    assert input_response.status_code == 200
    input_payload = input_response.json()
    assert input_payload["state"] == "filled"
    assert "Python RAG internship project" in input_payload["background_text"]
    assert "Shanghai" in input_payload["preference_text"]

    resume_response = client.get(f"/match/profile/resume?student_account_id={student_account_id}")
    assert resume_response.status_code == 200
    resume_payload = resume_response.json()
    assert resume_payload["basics"]["school_name"] == "Fudan University"
    assert resume_payload["skills"] == ["Python", "RAG"]
    assert resume_payload["internships"][0]["title"] == "AI Intern"


def test_match_write_and_run_endpoints(client, session, student_account_id) -> None:  # type: ignore[no-untyped-def]
    update_response = client.put(
        f"/match/profile/input?student_account_id={student_account_id}",
        json={
            "background_text": "Computer Science student with Python internship experience",
            "preference_text": "Shanghai, internship, AI Engineer, remote",
        },
    )
    assert update_response.status_code == 200
    update_payload = update_response.json()
    assert update_payload["state"] == "filled"
    assert "Shanghai" in update_payload["preference_text"]

    preference = session.query(StudentPreference).filter_by(student_account_id=student_account_id).one()
    assert preference.target_cities == ["\u4e0a\u6d77"]
    assert preference.target_job_types == ["internship"]
    assert preference.constraints["target_directions"] == ["algorithm"]
    assert preference.constraints["parser_mode"] == "hybrid"
    assert preference.constraints["parser_status"] == "fallback"
    assert preference.constraints["fallback_used"] is True

    run_response = client.post(
        f"/match/profile/input/start-matching?student_account_id={student_account_id}",
        json={
            "background_text": "Computer Science student with Python internship experience",
            "preference_text": "Shanghai, internship, AI Engineer, remote",
        },
    )
    assert run_response.status_code == 200
    run_payload = run_response.json()
    assert run_payload["status"] == "succeeded"
    assert run_payload["next_href"] == "/match/recommendations"

    task_run_id = run_payload["task_run_id"]
    task_response = client.get(
        f"/match/recommendation-runs/{task_run_id}?student_account_id={student_account_id}"
    )
    assert task_response.status_code == 200
    assert task_response.json()["status"] == "succeeded"


def test_match_recommendation_endpoints(client, student_account_id) -> None:  # type: ignore[no-untyped-def]
    recalc = client.post(
        f"/student/recommendations/recalculate?student_account_id={student_account_id}"
    )
    assert recalc.status_code == 200

    listing = client.get(f"/match/recommendations?student_account_id={student_account_id}")
    assert listing.status_code == 200
    payload = listing.json()
    assert payload["state"] == "default"
    assert payload["items"]
    assert payload["overview"]["total"] >= 1
    assert payload["items"][0]["score_tone"] in {"dark", "blue"}
    assert payload["items"][0]["logo_text"]
    assert payload["items"][0]["reason_icon"] in {"spark", "bolt", "rocket"}
    assert payload["items"][0]["tags"]

    recommendation_id = payload["items"][0]["recommendation_id"]
    detail = client.get(
        f"/match/recommendations/{recommendation_id}?student_account_id={student_account_id}"
    )
    assert detail.status_code == 200
    detail_payload = detail.json()
    assert detail_payload["recommendation_id"] == recommendation_id
    assert detail_payload["title"]
    assert detail_payload["description"]
    assert detail_payload["header"]["title"] == detail_payload["title"]
    assert detail_payload["score_label"]
    assert detail_payload["recommendation_cards"]
    assert detail_payload["requirement_cards"]
    assert detail_payload["work_content"]
    assert detail_payload["ideal_profile"]
    assert detail_payload["recruiter"]["initials"]
    assert detail_payload["facts"]
    assert detail_payload["skill_tags"]

    save_response = client.post(
        f"/match/recommendations/{recommendation_id}/save?student_account_id={student_account_id}"
    )
    assert save_response.status_code == 200
    assert save_response.json()["saved"] is True

    apply_response = client.post(
        f"/match/recommendations/{recommendation_id}/apply?student_account_id={student_account_id}"
    )
    assert apply_response.status_code == 200
    assert apply_response.json()["applied"] is True

    ignore_response = client.post(
        f"/match/recommendations/{recommendation_id}/ignore?student_account_id={student_account_id}"
    )
    assert ignore_response.status_code == 200
    assert ignore_response.json()["ignored"] is True


def test_match_recommendation_detail_handles_sqlite_naive_publish_time(
    client, session, student_account_id
) -> None:  # type: ignore[no-untyped-def]
    job = session.query(Job).filter_by(source_url="https://boards.greenhouse.io/example/jobs/1").one()
    job.publish_time = utc_now() - timedelta(days=7)
    session.commit()
    session.expire_all()

    recalc = client.post(
        f"/student/recommendations/recalculate?student_account_id={student_account_id}"
    )
    assert recalc.status_code == 200

    listing = client.get(f"/match/recommendations?student_account_id={student_account_id}")
    assert listing.status_code == 200
    recommendation_id = listing.json()["items"][0]["recommendation_id"]

    detail = client.get(
        f"/match/recommendations/{recommendation_id}?student_account_id={student_account_id}"
    )
    assert detail.status_code == 200
    assert detail.json()["header"]["published_text"] == "7_days_ago"


