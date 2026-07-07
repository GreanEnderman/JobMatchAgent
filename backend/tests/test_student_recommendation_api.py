def test_recommendation_flow_endpoints(client, student_account_id) -> None:  # type: ignore[no-untyped-def]
    recalc = client.post(
        f"/student/recommendations/recalculate?student_account_id={student_account_id}"
    )
    assert recalc.status_code == 200

    listing = client.get(f"/student/recommendations?student_account_id={student_account_id}")
    assert listing.status_code == 200
    payload = listing.json()
    assert payload["items"]

    recommendation_id = payload["items"][0]["id"]
    detail = client.get(
        f"/student/recommendations/{recommendation_id}?student_account_id={student_account_id}"
    )
    assert detail.status_code == 200

    feedback = client.post(
        f"/student/recommendations/{recommendation_id}/feedback",
        json={
            "student_account_id": str(student_account_id),
            "action": "saved",
            "metadata": {},
        },
    )
    assert feedback.status_code == 200
    assert feedback.json()["saved"] is True
