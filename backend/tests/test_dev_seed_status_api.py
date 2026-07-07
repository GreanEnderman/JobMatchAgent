from fastapi.testclient import TestClient

from app.main import app


def test_dev_seed_status_endpoint() -> None:
    client = TestClient(app)
    response = client.get("/dev/seed-status")

    assert response.status_code == 200
    payload = response.json()
    assert payload["app_env"] == "local"
    assert payload["seed"]["student_account_id"] == "00000000-0000-0000-0000-000000000000"
    assert payload["seed"]["has_preference"] is True
    assert payload["seed"]["has_profile"] in {True, False}
    assert payload["seed"]["china_ats_job_count"] >= 1
