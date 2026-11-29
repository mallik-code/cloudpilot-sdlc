from fastapi.testclient import TestClient

from echo_service.main import create_app
from tests.conftest import MakeSettings


def test_health_reports_identity(client: TestClient) -> None:
    response = client.get("/health")

    assert response.status_code == 200
    assert response.json() == {
        "status": "ok",
        "service": "svc-test",
        "revision": "svc-test-00001-abc",
    }


def test_ready_reports_ok(client: TestClient) -> None:
    response = client.get("/ready")

    assert response.status_code == 200
    assert response.json()["status"] == "ok"


def test_version_reports_build_provenance(make_settings: MakeSettings) -> None:
    settings = make_settings(git_sha="abc1234", build_time="2026-11-29T10:00:00Z")

    with TestClient(create_app(settings)) as client:
        body = client.get("/version").json()

    assert body["git_sha"] == "abc1234"
    assert body["build_time"] == "2026-11-29T10:00:00Z"
    assert body["version"] == "0.1.0"


def test_health_is_not_swallowed_by_catch_all(client: TestClient) -> None:
    assert "request" not in client.get("/health").json()
