"""AI endpoints, rate limits, unexpected errors and the OpenAPI contract."""

import pytest
from fastapi.testclient import TestClient

from app.core.service_locator import service_locator
from app.main import create_app
from app.services.product_service import ProductService
from tests.conftest import ASHA, make_settings

pytestmark = pytest.mark.integration


def test_ask_answers_with_citation(client: TestClient) -> None:
    response = client.post(
        "/v1/ask",
        headers=ASHA,
        json={"question": "How is regional value content calculated?"},
    )
    data = response.json()["data"]
    assert data["is_found"] is True
    assert data["citations"][0]["passage_id"] == "ROO-05"
    assert data["citations"][0]["number"] == 1


def test_ask_declines_when_not_in_agreement(client: TestClient) -> None:
    response = client.post(
        "/v1/ask", headers=ASHA, json={"question": "What is the capital of France?"}
    )
    data = response.json()["data"]
    assert response.status_code == 200
    assert data == {
        **data,
        "is_found": False,
        "answer": "Not found in the agreement.",
        "citations": [],
    }


def test_extract_returns_note_with_fake_model(client: TestClient) -> None:
    response = client.post(
        "/v1/extract",
        headers=ASHA,
        files={"file": ("invoice.pdf", b"%PDF-1.4", "application/pdf")},
    )
    data = response.json()["data"]
    assert response.status_code == 200
    assert data["requires_confirmation"] is True
    assert data["lines"] == []
    unsupported = client.post(
        "/v1/extract", headers=ASHA, files={"file": ("a.txt", b"x", "text/plain")}
    )
    assert unsupported.json()["meta"]["error_code"] == "UNSUPPORTED_DOCUMENT_TYPE"


def test_oversized_body_is_413() -> None:
    service_locator.clear()
    app = create_app(make_settings(MAX_UPLOAD_BYTES=2048, MAX_JSON_BYTES=1024))
    with TestClient(app) as small:
        big = small.post(
            "/v1/extract",
            headers=ASHA,
            files={"file": ("invoice.pdf", b"0" * 200_000, "application/pdf")},
        )
        assert big.status_code == 413
        assert big.json()["meta"]["error_code"] == "PAYLOAD_TOO_LARGE"
        within_http = small.post(
            "/v1/extract",
            headers=ASHA,
            files={"file": ("invoice.pdf", b"0" * 4000, "application/pdf")},
        )
        assert within_http.status_code == 413
    service_locator.clear()


def test_rate_limit_returns_429_with_retry_after() -> None:
    service_locator.clear()
    app = create_app(make_settings(RATE_LIMIT_PER_MINUTE=60, RATE_LIMIT_BURST=2))
    with TestClient(app) as limited:
        statuses = [
            limited.get("/v1/products", headers=ASHA).status_code for _ in range(3)
        ]
        assert statuses == [200, 200, 429]
        blocked = limited.get("/v1/products", headers=ASHA)
        assert blocked.json()["meta"]["error_code"] == "RATE_LIMITED"
        assert int(blocked.headers["Retry-After"]) >= 1
        assert limited.get("/healthz").status_code == 200
    service_locator.clear()


def test_unexpected_error_is_generic_500(client: TestClient) -> None:
    class Exploding:
        def list_products(self, *args: object) -> None:
            raise RuntimeError("database password is hunter2")

    service_locator.register(ProductService, Exploding())
    response = client.get("/v1/products", headers=ASHA)
    assert response.status_code == 500
    meta = response.json()["meta"]
    assert meta["error_code"] == "INTERNAL_ERROR"
    assert meta["message"] == (
        "An unexpected error occurred. Please contact support if this issue persists."
    )
    assert "hunter2" not in response.text


def test_cors_allows_only_configured_origin(client: TestClient) -> None:
    allowed = client.options(
        "/v1/products",
        headers={
            "Origin": "http://localhost:5173",
            "Access-Control-Request-Method": "GET",
        },
    )
    assert allowed.headers["access-control-allow-origin"] == "http://localhost:5173"
    denied = client.options(
        "/v1/products",
        headers={
            "Origin": "https://evil.example",
            "Access-Control-Request-Method": "GET",
        },
    )
    assert "access-control-allow-origin" not in denied.headers


def test_openapi_contract(client: TestClient) -> None:
    spec = client.get("/openapi.json").json()
    assert "HTTPValidationError" not in str(spec)
    assert "BearerAuth" in spec["components"]["securitySchemes"]
    operation_ids = []
    for path, methods in spec["paths"].items():
        assert path.startswith("/v1/")
        for operation in methods.values():
            operation_ids.append(operation["operationId"])
            assert operation["summary"]
            assert operation["tags"]
            for status in ("401", "422", "429", "500"):
                schema = operation["responses"][status]["content"]["application/json"]
                assert schema["schema"]["$ref"].endswith("ErrorEnvelope")
    assert len(operation_ids) == len(set(operation_ids)) == 21
