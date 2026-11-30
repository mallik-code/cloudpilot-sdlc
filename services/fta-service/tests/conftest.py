"""Shared fixtures: an in-memory app with dev auth and a deterministic fake model."""

from __future__ import annotations

from collections.abc import Iterator
from datetime import UTC, date, datetime
from pathlib import Path
from typing import Any

import pytest
from fastapi.testclient import TestClient

from app.constants import AGREEMENT_UK_CETA, EvidenceStatus
from app.core.config import Settings
from app.core.service_locator import service_locator
from app.engine.types import EngineInput, MaterialInput, ProductInput
from app.main import create_app
from app.rules.rule_book import AgreementRules, RuleBook

SERVICE_ROOT = Path(__file__).resolve().parents[1]
ASHA = {"Authorization": "Bearer dev:asha@example.com"}
RAVI = {"Authorization": "Bearer dev:ravi@example.com"}

GOOD_BOM = (
    "material,hs_code,quantity,value_inr,origin_country,supplier,origin_evidence\n"
    "Cotton fabric,520942,1.4,410.00,IN,Asha Mills,yes\n"
    "Zip,9607.11,1,22.00,CN,ZipCo,no\n"
    "Buttons,960621,6,8.00,,,\n"
)


def make_settings(**overrides: Any) -> Settings:
    """Settings for tests: memory stores, fake AI, dev auth, generous limits."""
    values: dict[str, Any] = {
        "RATE_LIMIT_PER_MINUTE": 6000,
        "RATE_LIMIT_BURST": 1000,
        "LOG_LEVEL": "WARNING",
        **overrides,
    }
    return Settings(**values)


@pytest.fixture
def client() -> Iterator[TestClient]:
    """A fresh app (fresh in-memory data) per test."""
    service_locator.clear()
    app = create_app(make_settings())
    with TestClient(app, raise_server_exceptions=False) as test_client:
        yield test_client
    service_locator.clear()


@pytest.fixture(scope="session")
def uk_ceta() -> AgreementRules:
    """The shipped uk-ceta rules data."""
    rules = RuleBook.load(SERVICE_ROOT / "rules").get(AGREEMENT_UK_CETA)
    assert rules is not None
    return rules


def material(
    line_no: int,
    hs6: str | None,
    value_paise: int,
    origin: str | None,
    evidence: EvidenceStatus = EvidenceStatus.RECEIVED,
    expiry: date | None = None,
) -> MaterialInput:
    """Build an engine material with a readable default name."""
    return MaterialInput(
        line_no, f"m{line_no}", hs6, value_paise, origin, evidence, expiry
    )


def engine_input(
    rules: AgreementRules,
    hs6: str,
    fob_paise: int,
    materials: list[MaterialInput],
    as_of: date = date(2026, 11, 30),
) -> EngineInput:
    """Build an engine input using the shipped rule for the HS code."""
    rule = rules.find_rule(hs6)
    assert rule is not None
    return EngineInput(
        ProductInput("test product", hs6, fob_paise),
        tuple(materials),
        rule,
        rules.params,
        as_of,
    )


def create_product(
    client: TestClient, headers: dict[str, str] = ASHA, **fields: Any
) -> str:
    """Create a product through the API and return its id."""
    body = {
        "name": "Men's trousers",
        "description": "Men's woven cotton trousers with zip and buttons",
        "fob_inr": "900.00",
        "ex_works_inr": "850.00",
        **fields,
    }
    response = client.post("/v1/products", headers=headers, json=body)
    assert response.status_code == 201, response.text
    return str(response.json()["data"]["product_id"])


def ready_product(client: TestClient, hs6: str = "620342") -> str:
    """Create a product with a saved BOM and confirmed HS code."""
    product_id = create_product(client)
    upload = client.post(
        f"/v1/products/{product_id}/bom",
        headers=ASHA,
        files={"file": ("bom.csv", GOOD_BOM.encode(), "text/csv")},
    )
    assert upload.status_code == 200, upload.text
    confirm = client.put(
        f"/v1/products/{product_id}/hs",
        headers=ASHA,
        json={"hs6": hs6, "source": "manual"},
    )
    assert confirm.status_code == 200, confirm.text
    return product_id


FIXED_NOW = datetime(2026, 11, 30, 10, 0, tzinfo=UTC)
