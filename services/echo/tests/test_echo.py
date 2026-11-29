import pytest
from fastapi.testclient import TestClient

from echo_service.main import create_app
from echo_service.schemas.echo import MAX_DELAY_MS
from tests.conftest import MakeSettings


def test_echo_returns_service_identity(client: TestClient) -> None:
    body = client.get("/anything").json()

    assert body["service"] == {
        "service": "svc-test",
        "revision": "svc-test-00001-abc",
        "region": "test-region1",
        "project_id": "test-project",
    }


def test_echo_reflects_path_query_and_headers(client: TestClient) -> None:
    response = client.get("/a/b/c?x=1&x=2&empty=", headers={"X-Canary": "true"})

    request = response.json()["request"]
    assert response.status_code == 200
    assert request["method"] == "GET"
    assert request["path"] == "/a/b/c"
    assert request["query"] == {"x": ["1", "2"], "empty": [""]}
    assert request["headers"]["x-canary"] == "true"
    assert request["body"] is None


def test_root_path_is_echoed(client: TestClient) -> None:
    assert client.get("/").json()["request"]["path"] == "/"


@pytest.mark.parametrize("method", ["POST", "PUT", "PATCH", "DELETE"])
def test_echo_accepts_body_for_write_methods(client: TestClient, method: str) -> None:
    response = client.request(
        method, "/orders", content=b'{"id": 1}', headers={"content-type": "application/json"}
    )

    body = response.json()["request"]["body"]
    assert response.status_code == 200
    assert response.json()["request"]["method"] == method
    assert body == {
        "size_bytes": 9,
        "truncated": False,
        "content_type": "application/json",
        "text": '{"id": 1}',
    }


def test_large_body_is_truncated_but_fully_counted(make_settings: MakeSettings) -> None:
    with TestClient(create_app(make_settings(max_echo_body_bytes=4))) as client:
        body = client.post("/", content=b"0123456789").json()["request"]["body"]

    assert body["size_bytes"] == 10
    assert body["truncated"] is True
    assert body["text"] == "0123"


def test_head_and_options_are_supported(client: TestClient) -> None:
    assert client.head("/x").status_code == 200
    assert client.options("/x").status_code == 200


def test_sensitive_headers_are_redacted(client: TestClient) -> None:
    headers = client.get(
        "/", headers={"Authorization": "Bearer secret", "Cookie": "session=secret"}
    ).json()["request"]["headers"]

    assert headers["authorization"] == "[redacted]"
    assert headers["cookie"] == "[redacted]"


def test_forwarded_for_chain_is_parsed(client: TestClient) -> None:
    client_info = client.get(
        "/", headers={"X-Forwarded-For": "6.6.6.6, 203.0.113.7, 34.111.1.1"}
    ).json()["client"]

    assert client_info["forwarded_for"] == ["6.6.6.6", "203.0.113.7", "34.111.1.1"]
    assert client_info["likely_client_ip"] == "203.0.113.7"


def test_forwarded_proto_is_reported_as_scheme(client: TestClient) -> None:
    request = client.get("/", headers={"X-Forwarded-Proto": "https"}).json()["request"]

    assert request["scheme"] == "https"


def test_response_carries_identity_headers(client: TestClient) -> None:
    response = client.get("/")

    assert response.headers["x-echo-service"] == "svc-test"
    assert response.headers["x-echo-revision"] == "svc-test-00001-abc"
    assert response.headers["x-echo-region"] == "test-region1"


def test_trace_id_is_returned_when_trace_header_present(client: TestClient) -> None:
    trace_id = "4bf92f3577b34da6a3ce929d0e0e4736"
    response = client.get("/", headers={"X-Cloud-Trace-Context": f"{trace_id}/1;o=1"})

    assert response.headers["x-echo-trace-id"] == trace_id


def test_status_param_sets_response_status(client: TestClient) -> None:
    response = client.get("/?status=418")

    assert response.status_code == 419  # deliberately broken: ruleset demo
    assert response.json()["request"]["path"] == "/"


@pytest.mark.parametrize("status", ["204", "304", "199", "600", "abc"])
def test_invalid_status_param_is_rejected(client: TestClient, status: str) -> None:
    assert client.get(f"/?status={status}").status_code == 422


def test_cache_control_defaults_to_no_store(client: TestClient) -> None:
    assert client.get("/").headers["cache-control"] == "no-store"


def test_cache_control_param_is_applied(client: TestClient) -> None:
    response = client.get("/", params={"cache_control": "public, max-age=60"})

    assert response.headers["cache-control"] == "public, max-age=60"


def test_cache_control_with_unsafe_characters_is_rejected(client: TestClient) -> None:
    response = client.get("/", params={"cache_control": "public\r\nSet-Cookie: x=1"})

    assert response.status_code == 422


def test_delay_param_is_bounded(client: TestClient) -> None:
    assert client.get("/?delay_ms=5").status_code == 200
    assert client.get(f"/?delay_ms={MAX_DELAY_MS + 1}").status_code == 422
    assert client.get("/?delay_ms=-1").status_code == 422


def test_fail_rate_one_always_returns_503(make_settings: MakeSettings) -> None:
    with TestClient(create_app(make_settings(fail_rate=1.0))) as client:
        response = client.get("/", headers={"X-Cloud-Trace-Context": "a" * 32})

    assert response.status_code == 503
    assert response.json()["error"] == "simulated_failure"
    assert response.json()["trace_id"] == "a" * 32
    assert response.headers["x-echo-region"] == "test-region1"


def test_unhandled_error_returns_safe_500(
    client: TestClient, monkeypatch: pytest.MonkeyPatch
) -> None:
    def boom(*_: object, **__: object) -> None:
        raise RuntimeError("database password is hunter2")

    monkeypatch.setattr("echo_service.api.routes.echo.build_echo_response", boom)
    with TestClient(client.app, raise_server_exceptions=False) as safe_client:
        response = safe_client.get("/")

    assert response.status_code == 500
    assert response.json()["error"] == "internal_error"
    assert "hunter2" not in response.text


def test_openapi_schema_has_unique_operation_ids(client: TestClient) -> None:
    paths = client.get("/openapi.json").json()["paths"]
    operation_ids = [op["operationId"] for path in paths.values() for op in path.values()]

    assert len(operation_ids) == len(set(operation_ids))
