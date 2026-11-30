"""Map domain records to API views. Pure functions; money converted from paise."""

from __future__ import annotations

from app.helpers.money import paise_to_rupees
from app.models.api import (
    AssessmentSummary,
    AuditEventView,
    BomLineView,
    ExporterView,
    NextStep,
    ProductView,
)
from app.models.assessment import Assessment
from app.models.domain import AuditEvent, BomLine, Exporter, Product


def next_step(product: Product) -> NextStep:
    """Return the first incomplete step: BOM, then HS code, then check.

    A BOM or HS change after the last check sends the product back to "check".

    Args:
        product: The product.

    Returns:
        ``bom``, ``hs``, ``check`` or ``done``.
    """
    if product.bom_line_count == 0:
        return "bom"
    if product.confirmed_hs6 is None:
        return "hs"
    checked = product.last_checked_at
    if checked is None:
        return "check"
    changes = [t for t in (product.bom_updated_at, product.hs_confirmed_at) if t]
    return "check" if any(t > checked for t in changes) else "done"


def product_view(product: Product) -> ProductView:
    """Build the API view of a product.

    Args:
        product: Stored product.

    Returns:
        The view.
    """
    return ProductView(
        product_id=product.product_id,
        name=product.name,
        description=product.description,
        declared_hs6=product.declared_hs6,
        confirmed_hs6=product.confirmed_hs6,
        hs_source=product.hs_source,
        hs_confirmed_by=product.hs_confirmed_by,
        hs_confirmed_at=product.hs_confirmed_at,
        fob_inr=paise_to_rupees(product.fob_paise),
        ex_works_inr=paise_to_rupees(product.ex_works_paise),
        currency=product.currency,
        destination=product.destination,
        agreement=product.agreement,
        bom_line_count=product.bom_line_count,
        bom_updated_at=product.bom_updated_at,
        latest_verdict=product.latest_verdict,
        latest_assessment_id=product.latest_assessment_id,
        last_checked_at=product.last_checked_at,
        created_at=product.created_at,
        updated_at=product.updated_at,
        next_step=next_step(product),
    )


def bom_line_view(line: BomLine) -> BomLineView:
    """Build the API view of a BOM line.

    Args:
        line: Stored line.

    Returns:
        The view.
    """
    return BomLineView(
        line_no=line.line_no,
        material=line.material,
        hs6=line.hs6,
        quantity=line.quantity,
        value_inr=paise_to_rupees(line.value_paise),
        origin_country=line.origin_country,
        supplier=line.supplier,
        origin_evidence=line.evidence,
        declaration_expiry=line.declaration_expiry,
    )


def exporter_view(exporter: Exporter, email: str | None) -> ExporterView:
    """Build the API view of the exporter profile.

    Args:
        exporter: Stored exporter.
        email: Sign-in email from the token.

    Returns:
        The view.
    """
    return ExporterView(
        exporter_id=exporter.exporter_id,
        name=exporter.name,
        iec=exporter.iec,
        email=email,
    )


def assessment_summary(assessment: Assessment) -> AssessmentSummary:
    """Build one history row.

    Args:
        assessment: Stored assessment.

    Returns:
        The summary.
    """
    return AssessmentSummary(
        assessment_id=assessment.assessment_id,
        created_at=assessment.created_at,
        verdict=assessment.verdict,
        rule_id=assessment.rule.rule_id,
        rules_version=assessment.rules_version,
        rules_verified=assessment.rules_verified,
        engine_version=assessment.engine_version,
    )


def audit_event_view(event: AuditEvent) -> AuditEventView:
    """Build the API view of an audit event.

    Args:
        event: Stored event.

    Returns:
        The view.
    """
    return AuditEventView(
        event_id=event.event_id,
        event_type=event.event_type.value,
        actor=event.actor,
        at=event.at,
        summary=event.summary,
    )
