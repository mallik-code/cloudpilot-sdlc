"""The route table: every endpoint, its contract metadata and error statuses."""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass, field
from typing import Any

from fastapi import APIRouter

from app.core.envelope import contract_error_responses
from app.handlers.ask_post import ask_post
from app.handlers.assessment_get import assessment_get
from app.handlers.assessment_list import assessment_list
from app.handlers.assessment_post import assessment_post
from app.handlers.audit_list import audit_list
from app.handlers.bom_get import bom_get
from app.handlers.bom_put import bom_put
from app.handlers.bom_upload_post import bom_upload_post
from app.handlers.classify_post import classify_post
from app.handlers.dgft_payload_get import dgft_payload_get
from app.handlers.exporter_get import exporter_get
from app.handlers.exporter_patch import exporter_patch
from app.handlers.extract_post import extract_post
from app.handlers.health_get import health_get, version_get
from app.handlers.hs_put import hs_put
from app.handlers.product_delete import product_delete
from app.handlers.product_get import product_get
from app.handlers.product_list import product_list
from app.handlers.product_patch import product_patch
from app.handlers.product_post import product_post
from app.handlers.rule_get import rule_get
from app.handlers.worksheet_get import worksheet_get

OPENAPI_TAGS = [
    {"name": "exporter", "description": "The signed-in exporter's profile."},
    {
        "name": "products",
        "description": "Products and their progress through the steps.",
    },
    {"name": "bom", "description": "Bills of materials: upload, validate, replace."},
    {
        "name": "classification",
        "description": "HS suggestions (AI) and human confirmation.",
    },
    {"name": "rules", "description": "Product-specific rules of origin."},
    {"name": "assessments", "description": "Origin checks, history and worksheets."},
    {"name": "assistant", "description": "Document reading and rules Q&A (AI)."},
]
COMMON_ERRORS = (401, 422, 429, 500)


@dataclass(frozen=True)
class RouteSpec:
    """One endpoint's contract."""

    method: str
    path: str
    endpoint: Callable[..., Any]
    operation_id: str
    summary: str
    tag: str
    status_code: int = 200
    errors: tuple[int, ...] = ()
    extra: dict[str, Any] = field(default_factory=dict)


_PDF_OR_JSON = {
    200: {
        "description": "Worksheet file",
        "content": {"application/pdf": {}, "application/json": {}},
    }
}

ROUTES: tuple[RouteSpec, ...] = (
    RouteSpec(
        "GET",
        "/v1/me",
        exporter_get,
        "getExporterProfile",
        "Get my exporter profile",
        "exporter",
    ),
    RouteSpec(
        "PATCH",
        "/v1/me",
        exporter_patch,
        "updateExporterProfile",
        "Update my exporter profile",
        "exporter",
    ),
    RouteSpec(
        "GET",
        "/v1/products",
        product_list,
        "listProducts",
        "List my products",
        "products",
    ),
    RouteSpec(
        "POST",
        "/v1/products",
        product_post,
        "createProduct",
        "Create a product",
        "products",
        status_code=201,
    ),
    RouteSpec(
        "GET",
        "/v1/products/{product_id}",
        product_get,
        "getProductById",
        "Get a product",
        "products",
        errors=(404,),
    ),
    RouteSpec(
        "PATCH",
        "/v1/products/{product_id}",
        product_patch,
        "updateProduct",
        "Update a product",
        "products",
        errors=(404,),
    ),
    RouteSpec(
        "DELETE",
        "/v1/products/{product_id}",
        product_delete,
        "deleteProduct",
        "Delete a product",
        "products",
        status_code=204,
        errors=(404,),
    ),
    RouteSpec(
        "GET",
        "/v1/products/{product_id}/audit-events",
        audit_list,
        "listAuditEvents",
        "List a product's audit trail",
        "products",
        errors=(404,),
    ),
    RouteSpec(
        "GET",
        "/v1/products/{product_id}/bom",
        bom_get,
        "getBom",
        "Get the bill of materials",
        "bom",
        errors=(404,),
    ),
    RouteSpec(
        "POST",
        "/v1/products/{product_id}/bom",
        bom_upload_post,
        "uploadBom",
        "Upload and validate a BOM file",
        "bom",
        errors=(400, 404, 413),
    ),
    RouteSpec(
        "PUT",
        "/v1/products/{product_id}/bom",
        bom_put,
        "replaceBom",
        "Replace the BOM with confirmed lines",
        "bom",
        errors=(404,),
    ),
    RouteSpec(
        "POST",
        "/v1/classify",
        classify_post,
        "classifyDescription",
        "Suggest HS codes",
        "classification",
        errors=(404, 503),
    ),
    RouteSpec(
        "PUT",
        "/v1/products/{product_id}/hs",
        hs_put,
        "confirmHsCode",
        "Confirm the product's HS code",
        "classification",
        errors=(400, 404),
    ),
    RouteSpec(
        "GET",
        "/v1/rules/{agreement}/{hs6}",
        rule_get,
        "getRule",
        "Get the product-specific rule",
        "rules",
        errors=(404,),
    ),
    RouteSpec(
        "POST",
        "/v1/products/{product_id}/assessments",
        assessment_post,
        "runAssessment",
        "Run the origin check",
        "assessments",
        status_code=201,
        errors=(400, 404, 409),
    ),
    RouteSpec(
        "GET",
        "/v1/products/{product_id}/assessments",
        assessment_list,
        "listAssessments",
        "List a product's assessments",
        "assessments",
        errors=(404,),
    ),
    RouteSpec(
        "GET",
        "/v1/assessments/{assessment_id}",
        assessment_get,
        "getAssessmentById",
        "Get an assessment",
        "assessments",
        errors=(404,),
    ),
    RouteSpec(
        "GET",
        "/v1/assessments/{assessment_id}/worksheet",
        worksheet_get,
        "getWorksheet",
        "Download the origin worksheet",
        "assessments",
        errors=(404, 503),
        extra={"responses": _PDF_OR_JSON},
    ),
    RouteSpec(
        "GET",
        "/v1/assessments/{assessment_id}/dgft-payload",
        dgft_payload_get,
        "getDgftPayload",
        "Get the DGFT hand-off payload",
        "assessments",
        errors=(404,),
    ),
    RouteSpec(
        "POST",
        "/v1/extract",
        extract_post,
        "extractDocument",
        "Read BOM fields from a document",
        "assistant",
        errors=(400, 413, 503),
    ),
    RouteSpec(
        "POST",
        "/v1/ask",
        ask_post,
        "askRules",
        "Ask about the rules of origin",
        "assistant",
        errors=(503,),
    ),
)


def build_router() -> APIRouter:
    """Create the API router from the route table.

    Returns:
        The router.
    """
    router = APIRouter()
    # Cloud Run reserves some paths ending in "z" (e.g. /healthz) at its front end,
    # so /health is the probe there; /healthz serves local and compose runs.
    for health_path in ("/healthz", "/health"):
        router.add_api_route(
            health_path, health_get, methods=["GET"], include_in_schema=False
        )
    router.add_api_route(
        "/version", version_get, methods=["GET"], include_in_schema=False
    )
    for spec in ROUTES:
        responses: dict[int | str, dict[str, Any]] = contract_error_responses(
            *sorted({*COMMON_ERRORS, *spec.errors})
        )
        responses.update(spec.extra.get("responses", {}))
        router.add_api_route(
            spec.path,
            spec.endpoint,
            methods=[spec.method],
            status_code=spec.status_code,
            operation_id=spec.operation_id,
            summary=spec.summary,
            tags=[spec.tag],
            responses=responses,
            response_model_exclude_none=False,
        )
    return router
