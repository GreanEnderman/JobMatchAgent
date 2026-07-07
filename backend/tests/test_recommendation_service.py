from app.recommendations.service import list_recommendations, recalculate_recommendations


def test_recalculate_recommendations_uses_enabled_ats_jobs(session, student_account_id) -> None:  # type: ignore[no-untyped-def]
    summary = recalculate_recommendations(session, student_account_id=student_account_id)

    assert summary["candidate_count"] == 1
    assert summary["eligible_count"] >= 1
    page = list_recommendations(session, student_account_id=student_account_id)
    assert all(item.score >= 0 for item in page.items)
