"""HS confirmation, rules, assessments, idempotency, worksheet and DGFT payload."""

import pytest
from fastapi.testclient import TestClient

from tests.conftest import ASHA, RAVI, create_product, ready_product

pytestmark = pytest.mark.integration


def test_classify_then_confirm_a_suggestion(client: TestClient) -> None:
    product_id = create_product(client)
    classify = client.post(
        "/v1/classify",
        headers=ASHA,
        json={"description": "Men's woven cotton trousers", "product_id": product_id},
    )
    data = classify.json()["data"]
    assert classify.status_code == 200
    assert data["label"] == "Suggested by AI, please check"
    assert len(data["candidates"]) == 3
    assert data["threshold"] == 0.7
    chosen = data["candidates"][0]["code"]
    confirm = client.put(
        f"/v1/products/{product_id}/hs",
        headers=ASHA,
        json={
            "hs6": chosen,
            "source": "ai_suggestion",
            "suggestion_id": data["suggestion_id"],
        },
    )
    product = confirm.json()["data"]
    assert product["confirmed_hs6"] == chosen
    assert product["hs_source"] == "ai_suggestion"
    assert product["hs_confirmed_by"] == "asha@example.com"


def test_confirm_rules(client: TestClient) -> None:
    product_id = create_product(client)
    url = f"/v1/products/{product_id}/hs"
    no_suggestion = client.put(
        url, headers=ASHA, json={"hs6": "620342", "source": "ai_suggestion"}
    )
    assert no_suggestion.status_code == 422
    assert no_suggestion.json()["meta"]["errors"][0]["field"] == "suggestion_id"
    unknown = client.put(url, headers=ASHA, json={"hs6": "999998", "source": "manual"})
    assert unknown.json()["meta"]["error_code"] == "HS_CODE_UNKNOWN"
    suggestion_id = client.post(
        "/v1/classify", headers=ASHA, json={"description": "steel bolts with nuts"}
    ).json()["data"]["suggestion_id"]
    not_offered = client.put(
        url,
        headers=ASHA,
        json={
            "hs6": "620342",
            "source": "ai_suggestion",
            "suggestion_id": suggestion_id,
        },
    )
    assert not_offered.json()["meta"]["error_code"] == "HS_CODE_NOT_SUGGESTED"
    other = client.put(
        url,
        headers=RAVI,
        json={"hs6": "620342", "source": "manual"},
    )
    assert other.status_code == 404


def test_rule_lookup(client: TestClient) -> None:
    rule = client.get("/v1/rules/uk-ceta/620342", headers=ASHA).json()["data"]
    assert rule["rule_id"] == "UKCETA-62-01"
    assert rule["is_verified"] is False
    assert rule["criteria"]["type"] == "ANY"
    missing = client.get("/v1/rules/uk-ceta/010121", headers=ASHA)
    assert missing.status_code == 404
    assert missing.json()["meta"]["message"] == "The requested rule was not found."


def test_assessment_needs_bom_and_hs(client: TestClient) -> None:
    product_id = create_product(client)
    url = f"/v1/products/{product_id}/assessments"
    no_hs = client.post(url, headers=ASHA)
    assert no_hs.status_code == 400
    assert no_hs.json()["meta"]["error_code"] == "HS_CODE_NOT_CONFIRMED"
    client.put(
        f"/v1/products/{product_id}/hs",
        headers=ASHA,
        json={"hs6": "620342", "source": "manual"},
    )
    no_bom = client.post(url, headers=ASHA)
    assert no_bom.json()["meta"]["error_code"] == "BOM_MISSING"


def test_out_of_scope_hs_code(client: TestClient) -> None:
    product_id = ready_product(client, hs6="010121")
    response = client.post(f"/v1/products/{product_id}/assessments", headers=ASHA)
    assert response.status_code == 400
    assert response.json()["meta"]["error_code"] == "RULE_NOT_FOUND"


def test_run_assessment_full_result_and_history(client: TestClient) -> None:
    product_id = ready_product(client)
    response = client.post(f"/v1/products/{product_id}/assessments", headers=ASHA)
    assert response.status_code == 201
    result = response.json()["data"]
    assert result["verdict"] == "QUALIFIES"
    assert result["value_content"]["rvc_percent"] == "96.67"
    assert result["rule"]["rule_id"] == "UKCETA-62-01"
    assert result["engine_version"] == "1.0.0"
    assert result["rules_version"] == "2026.11-draft"
    assert result["disclaimer"].startswith("Indicative")
    assert [m["is_originating"] for m in result["materials"]] == [True, False, False]
    assert result["materials"][1]["shift"] == "PASS"

    product = client.get(f"/v1/products/{product_id}", headers=ASHA).json()["data"]
    assert product["latest_verdict"] == "QUALIFIES"
    assert product["next_step"] == "done"

    history = client.get(f"/v1/products/{product_id}/assessments", headers=ASHA).json()
    assert history["data"]["items"][0]["assessment_id"] == result["assessment_id"]

    fetched = client.get(f"/v1/assessments/{result['assessment_id']}", headers=ASHA)
    assert fetched.json()["data"]["trace"] == result["trace"]
    hidden = client.get(f"/v1/assessments/{result['assessment_id']}", headers=RAVI)
    assert hidden.status_code == 404


def test_idempotency_key_replays_original(client: TestClient) -> None:
    product_id = ready_product(client)
    url = f"/v1/products/{product_id}/assessments"
    headers = {**ASHA, "Idempotency-Key": "retry-key-0001"}
    first = client.post(url, headers=headers)
    second = client.post(url, headers=headers)
    assert first.status_code == 201
    assert second.status_code == 200
    assert (
        first.json()["data"]["assessment_id"] == second.json()["data"]["assessment_id"]
    )
    history = client.get(url, headers=ASHA).json()["data"]["items"]
    assert len(history) == 1
    bad = client.post(url, headers={**ASHA, "Idempotency-Key": "x"})
    assert bad.status_code == 422
    assert bad.json()["meta"]["errors"][0]["field"] == "headers.idempotency-key"


def test_failed_run_releases_idempotency_key(client: TestClient) -> None:
    product_id = create_product(client)
    url = f"/v1/products/{product_id}/assessments"
    headers = {**ASHA, "Idempotency-Key": "retry-key-0002"}
    assert client.post(url, headers=headers).status_code == 400
    client.put(
        f"/v1/products/{product_id}/hs",
        headers=ASHA,
        json={"hs6": "620342", "source": "manual"},
    )
    client.put(
        f"/v1/products/{product_id}/bom",
        headers=ASHA,
        json={
            "lines": [
                {
                    "material": "Zip",
                    "hs_code": "960711",
                    "quantity": "1",
                    "value_inr": "22.00",
                    "origin_country": "CN",
                }
            ]
        },
    )
    assert client.post(url, headers=headers).status_code == 201


def test_worksheet_downloads_and_dgft_payload(client: TestClient) -> None:
    product_id = ready_product(client)
    client.patch(
        "/v1/me", headers=ASHA, json={"name": "Asha Garments", "iec": "ABCDE1234F"}
    )
    assessment_id = client.post(
        f"/v1/products/{product_id}/assessments", headers=ASHA
    ).json()["data"]["assessment_id"]
    base = f"/v1/assessments/{assessment_id}"

    pdf = client.get(f"{base}/worksheet?format=pdf", headers=ASHA)
    assert pdf.headers["content-type"] == "application/pdf"
    assert pdf.content.startswith(b"%PDF")
    assert "attachment" in pdf.headers["content-disposition"]
    again = client.get(f"{base}/worksheet", headers=ASHA)
    assert again.content == pdf.content

    as_json = client.get(f"{base}/worksheet?format=json", headers=ASHA).json()
    assert as_json["schema_version"] == "fta-worksheet/1"
    assert "exporter_id" not in as_json
    assert client.get(f"{base}/worksheet?format=xml", headers=ASHA).status_code == 422

    payload = client.get(f"{base}/dgft-payload", headers=ASHA).json()["data"]
    assert payload["status"] == "DRAFT_NOT_SUBMITTED"
    assert payload["exporter"] == {"name": "Asha Garments", "iec": "ABCDE1234F"}
    assert payload["product"]["hs6"] == "620342"


def test_audit_trail_records_each_step(client: TestClient) -> None:
    product_id = ready_product(client)
    client.post(f"/v1/products/{product_id}/assessments", headers=ASHA)
    events = client.get(f"/v1/products/{product_id}/audit-events", headers=ASHA).json()
    types = [e["event_type"] for e in events["data"]]
    assert types == [
        "product_created",
        "bom_replaced",
        "hs_confirmed",
        "assessment_created",
    ]
    assert "410" not in str(events)
