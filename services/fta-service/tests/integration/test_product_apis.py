"""Products: lifecycle, isolation, validation, pagination, envelope and trace id."""

import uuid

import pytest
from fastapi.testclient import TestClient

from tests.conftest import ASHA, RAVI, create_product

pytestmark = pytest.mark.integration


def test_product_lifecycle_create_update_delete_then_404(client: TestClient) -> None:
    product_id = create_product(client)
    got = client.get(f"/v1/products/{product_id}", headers=ASHA).json()
    assert got["meta"]["status"] == "SUCCESS"
    assert got["data"]["next_step"] == "bom"
    assert got["data"]["fob_inr"] == "900.00"

    patched = client.patch(
        f"/v1/products/{product_id}", headers=ASHA, json={"fob_inr": "950.50"}
    )
    assert patched.status_code == 200
    assert patched.json()["data"]["fob_inr"] == "950.50"

    assert client.delete(f"/v1/products/{product_id}", headers=ASHA).status_code == 204
    missing = client.get(f"/v1/products/{product_id}", headers=ASHA)
    assert missing.status_code == 404
    assert missing.json()["meta"]["error_code"] == "NOT_FOUND"
    assert missing.json()["meta"]["message"] == "The requested product was not found."


def test_other_exporter_gets_404_not_403(client: TestClient) -> None:
    product_id = create_product(client)
    response = client.get(f"/v1/products/{product_id}", headers=RAVI)
    assert response.status_code == 404
    assert client.get("/v1/products", headers=RAVI).json()["data"]["items"] == []


def test_missing_and_bad_tokens_are_401(client: TestClient) -> None:
    for headers in ({}, {"Authorization": "Bearer nonsense"}):
        response = client.get("/v1/products", headers=headers)
        assert response.status_code == 401
        meta = response.json()["meta"]
        assert meta["error_code"] == "UNAUTHENTICATED"
        assert meta["message"] == "Authentication required."
        assert response.json()["data"] is None


def test_validation_errors_name_each_field_without_echoing_input(
    client: TestClient,
) -> None:
    secret = "<script>alert(1)</script>" * 30
    response = client.post(
        "/v1/products",
        headers=ASHA,
        json={
            "name": secret,
            "description": "ab",
            "fob_inr": "-1",
            "ex_works_inr": "1.234",
            "unexpected": 1,
        },
    )
    assert response.status_code == 422
    meta = response.json()["meta"]
    assert meta["error_code"] == "VALIDATION_ERROR"
    assert meta["message"] == "The request has invalid fields."
    codes = {e["field"]: e["code"] for e in meta["errors"]}
    assert codes == {
        "name": "LENGTH",
        "description": "LENGTH",
        "fob_inr": "RANGE",
        "ex_works_inr": "FORMAT",
        "unexpected": "UNKNOWN_FIELD",
    }
    assert "<script>" not in response.text
    assert "alert" not in response.text


def test_missing_required_field_and_cross_field_rule(client: TestClient) -> None:
    missing = client.post("/v1/products", headers=ASHA, json={"name": "x"})
    assert {e["code"] for e in missing.json()["meta"]["errors"]} == {"REQUIRED"}
    crossed = client.post(
        "/v1/products",
        headers=ASHA,
        json={
            "name": "a",
            "description": "abcd",
            "fob_inr": "10",
            "ex_works_inr": "20",
        },
    )
    assert crossed.json()["meta"]["errors"] == [
        {
            "field": "ex_works_inr",
            "code": "RANGE",
            "message": "Invalid ex_works_inr: must not be more than fob_inr.",
        }
    ]


def test_patch_cannot_push_ex_works_above_fob(client: TestClient) -> None:
    product_id = create_product(client)
    response = client.patch(
        f"/v1/products/{product_id}", headers=ASHA, json={"ex_works_inr": "5000"}
    )
    assert response.status_code == 422
    assert response.json()["meta"]["errors"][0]["field"] == "ex_works_inr"


def test_empty_patch_changes_nothing(client: TestClient) -> None:
    product_id = create_product(client)
    response = client.patch(f"/v1/products/{product_id}", headers=ASHA, json={})
    assert response.status_code == 200


def test_pagination_with_cursor(client: TestClient) -> None:
    for index in range(3):
        create_product(client, name=f"P{index}")
    first = client.get("/v1/products?limit=2", headers=ASHA).json()["data"]
    assert len(first["items"]) == 2
    assert first["has_more"] is True
    second = client.get(
        f"/v1/products?limit=2&cursor={first['next_cursor']}", headers=ASHA
    ).json()["data"]
    assert len(second["items"]) == 1
    assert second["has_more"] is False
    bad = client.get("/v1/products?cursor=%%%", headers=ASHA)
    assert bad.status_code == 422
    assert bad.json()["meta"]["errors"][0]["field"] == "query.cursor"


def test_malformed_product_id_is_422(client: TestClient) -> None:
    response = client.get("/v1/products/not-a-uuid", headers=ASHA)
    assert response.status_code == 422
    assert response.json()["meta"]["errors"][0]["field"] == "path.product_id"


def test_trace_id_generated_echoed_and_validated(client: TestClient) -> None:
    generated = client.get("/v1/products", headers=ASHA)
    trace_id = generated.json()["meta"]["trace_id"]
    assert uuid.UUID(trace_id)
    assert generated.headers["trace-id"] == trace_id

    supplied = str(uuid.uuid4())
    echoed = client.get("/v1/products", headers={**ASHA, "trace-id": supplied})
    assert echoed.json()["meta"]["trace_id"] == supplied

    bad = client.get("/v1/products", headers={**ASHA, "trace-id": "nope"})
    assert bad.status_code == 422
    assert bad.json()["meta"]["errors"][0]["field"] == "headers.trace-id"


def test_security_headers_present(client: TestClient) -> None:
    response = client.get("/v1/products", headers=ASHA)
    assert response.headers["X-Content-Type-Options"] == "nosniff"
    assert response.headers["X-Frame-Options"] == "DENY"
    assert "max-age" in response.headers["Strict-Transport-Security"]


def test_exporter_profile_create_and_update(client: TestClient) -> None:
    profile = client.get("/v1/me", headers=ASHA).json()["data"]
    assert profile["email"] == "asha@example.com"
    assert profile["name"] == ""
    updated = client.patch(
        "/v1/me", headers=ASHA, json={"name": "Asha Garments", "iec": "ABCDE1234F"}
    ).json()["data"]
    assert updated["iec"] == "ABCDE1234F"
    bad = client.patch("/v1/me", headers=ASHA, json={"iec": "short"})
    assert bad.status_code == 422
    assert client.patch("/v1/me", headers=ASHA, json={}).status_code == 200


def test_unknown_route_and_method(client: TestClient) -> None:
    assert (
        client.get("/v1/nope", headers=ASHA).json()["meta"]["error_code"] == "NOT_FOUND"
    )
    assert client.put("/v1/products", headers=ASHA).status_code == 405


def test_health_and_version(client: TestClient) -> None:
    assert client.get("/healthz").json() == {"status": "ok"}
    assert client.get("/health").json() == {"status": "ok"}
    assert client.get("/version").json()["service"] == "fta-service"
