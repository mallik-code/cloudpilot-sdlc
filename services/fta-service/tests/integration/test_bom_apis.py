"""BOM upload, validation, replace and read."""

import io
from typing import Any

import pytest
from fastapi.testclient import TestClient
from openpyxl import Workbook

from tests.conftest import ASHA, GOOD_BOM, RAVI, create_product

pytestmark = pytest.mark.integration
BAD_ROW = "Bad,6203,x,-1,India,,maybe\n"


def _upload(
    client: TestClient, product_id: str, body: bytes, **kwargs: str
) -> dict[str, Any]:
    name = kwargs.get("name", "bom.csv")
    content_type = kwargs.get("content_type", "text/csv")
    query = kwargs.get("query", "")
    response = client.post(
        f"/v1/products/{product_id}/bom{query}",
        headers=ASHA,
        files={"file": (name, body, content_type)},
    )
    return {"status": response.status_code, "json": response.json()}


def test_dry_run_returns_row_errors_without_saving(client: TestClient) -> None:
    product_id = create_product(client)
    result = _upload(
        client, product_id, (GOOD_BOM + BAD_ROW).encode(), query="?dry_run=true"
    )
    data = result["json"]["data"]
    assert result["status"] == 200
    assert data["is_saved"] is False
    assert data["row_count"] == 4
    assert len(data["rows"]) == 3
    messages = {(e["row"], e["column"]): e["message"] for e in data["errors"]}
    assert messages[(4, "hs_code")] == (
        "Row 4: HS code '6203' must have 6 digits, for example 620342."
    )
    assert (4, "quantity") in messages
    assert (4, "value_inr") in messages
    assert (4, "origin_country") in messages
    assert (4, "origin_evidence") in messages
    bom = client.get(f"/v1/products/{product_id}/bom", headers=ASHA).json()["data"]
    assert bom["lines"] == []


def test_save_with_errors_is_422_with_row_fields(client: TestClient) -> None:
    product_id = create_product(client)
    result = _upload(client, product_id, (GOOD_BOM + BAD_ROW).encode())
    assert result["status"] == 422
    meta = result["json"]["meta"]
    assert meta["error_code"] == "BOM_HAS_ERRORS"
    assert "rows.4.hs_code" in {e["field"] for e in meta["errors"]}


def test_save_replaces_bom_and_advances_step(client: TestClient) -> None:
    product_id = create_product(client)
    result = _upload(client, product_id, GOOD_BOM.encode())
    assert result["json"]["data"]["is_saved"] is True
    bom = client.get(f"/v1/products/{product_id}/bom", headers=ASHA).json()["data"]
    assert [line["hs6"] for line in bom["lines"]] == ["520942", "960711", "960621"]
    assert bom["total_value_inr"] == "440.00"
    assert bom["lines"][2]["origin_country"] is None
    product = client.get(f"/v1/products/{product_id}", headers=ASHA).json()["data"]
    assert product["next_step"] == "hs"
    assert product["bom_line_count"] == 3


def test_xlsx_upload(client: TestClient) -> None:
    workbook = Workbook()
    sheet = workbook.active
    assert sheet is not None
    sheet.append(["Material", "HS Code", "Quantity", "Value INR", "Origin Country"])
    sheet.append(["Cotton fabric", "520942", 1.4, 410, "IN"])
    buffer = io.BytesIO()
    workbook.save(buffer)
    product_id = create_product(client)
    result = _upload(
        client,
        product_id,
        buffer.getvalue(),
        name="bom.xlsx",
        content_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
    )
    assert result["status"] == 200, result
    assert result["json"]["data"]["rows"][0]["value_inr"] == "410.00"


def test_unsupported_and_unreadable_files(client: TestClient) -> None:
    product_id = create_product(client)
    wrong_type = _upload(
        client, product_id, b"x", name="bom.pdf", content_type="application/pdf"
    )
    assert wrong_type["status"] == 400
    assert wrong_type["json"]["meta"]["error_code"] == "UNSUPPORTED_FILE_TYPE"
    broken = _upload(
        client,
        product_id,
        b"not a zip",
        name="bom.xlsx",
        content_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
    )
    assert broken["status"] == 400


def test_missing_columns_and_empty_file(client: TestClient) -> None:
    product_id = create_product(client)
    result = _upload(
        client, product_id, b"material,quantity\nZip,1\n", query="?dry_run=true"
    )
    missing = {e["column"] for e in result["json"]["data"]["errors"]}
    assert {"hs_code", "value_inr", "origin_country"} <= missing
    header_only = GOOD_BOM.splitlines()[0] + "\n"
    empty = _upload(client, product_id, header_only.encode(), query="?dry_run=true")
    assert (
        empty["json"]["data"]["errors"][0]["message"]
        == "The file has no material rows."
    )


def test_unknown_hs_code_and_bad_expiry(client: TestClient) -> None:
    product_id = create_product(client)
    body = (
        "material,hs_code,quantity,value_inr,origin_country,origin_evidence,"
        "declaration_expiry\nThing,999998,1,10.005,uk,requested,31/03/2027\n"
    )
    result = _upload(client, product_id, body.encode(), query="?dry_run=true")
    codes = {e["column"]: e["code"] for e in result["json"]["data"]["errors"]}
    assert codes == {
        "hs_code": "INVALID",
        "value_inr": "FORMAT",
        "declaration_expiry": "FORMAT",
    }


def test_replace_bom_with_json_lines(client: TestClient) -> None:
    product_id = create_product(client)
    lines = [
        {
            "material": "Zip",
            "hs_code": "960711",
            "quantity": "1",
            "value_inr": "22.00",
            "origin_country": "CN",
        },
    ]
    ok = client.put(
        f"/v1/products/{product_id}/bom", headers=ASHA, json={"lines": lines}
    )
    assert ok.status_code == 200
    assert ok.json()["data"]["lines"][0]["origin_evidence"] == "none"
    lines[0]["hs_code"] = "999998"
    bad = client.put(
        f"/v1/products/{product_id}/bom", headers=ASHA, json={"lines": lines}
    )
    assert bad.status_code == 422
    assert bad.json()["meta"]["errors"][0]["field"] == "lines.0.hs_code"


def test_other_exporter_cannot_upload(client: TestClient) -> None:
    product_id = create_product(client)
    response = client.post(
        f"/v1/products/{product_id}/bom",
        headers=RAVI,
        files={"file": ("bom.csv", GOOD_BOM.encode(), "text/csv")},
    )
    assert response.status_code == 404
