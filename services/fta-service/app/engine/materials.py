"""Decide each material's originating status (conservative by default, FR-9)."""

from datetime import date

from app.constants import EvidenceStatus
from app.engine.formatting import format_hs
from app.engine.types import MaterialInput, MaterialStatus


def classify_material(
    material: MaterialInput, parties: tuple[str, ...], as_of: date
) -> MaterialStatus:
    """Classify one material as originating or not.

    A material counts as originating only when it comes from a cumulation party
    and a current supplier declaration is on file. Unknown origin or missing
    evidence makes it non-originating; such cases are marked curable.

    Args:
        material: The BOM line.
        parties: Country codes whose materials count as originating.
        as_of: Assessment date, used to check declaration expiry.

    Returns:
        The material's status and the reason for it.
    """
    country = material.origin_country
    if country is None:
        return MaterialStatus(material, False, "origin unknown", True)
    if country not in parties:
        return MaterialStatus(material, False, f"{country} is not a party", False)
    if material.evidence is not EvidenceStatus.RECEIVED:
        return MaterialStatus(material, False, "no supplier declaration on file", True)
    expiry = material.declaration_expiry
    if expiry is not None and expiry < as_of:
        reason = f"supplier declaration expired on {expiry.isoformat()}"
        return MaterialStatus(material, False, reason, True)
    return MaterialStatus(material, True, f"{country}, declaration on file", False)


def assume_evidence(status: MaterialStatus) -> MaterialStatus:
    """Return the status the material would have if its missing evidence arrived.

    Args:
        status: A conservative status.

    Returns:
        An originating status for curable materials; the input otherwise.
    """
    if not status.is_curable:
        return status
    return MaterialStatus(status.material, True, "assumed with evidence", False)


def describe_material(material: MaterialInput) -> str:
    """Short trace prefix for a material, e.g. ``material 3, zip, HS 9607.11``.

    Args:
        material: The BOM line.

    Returns:
        Human-readable identifier.
    """
    code = format_hs(material.hs6) if material.hs6 else "no HS code"
    prefix = "HS " if material.hs6 else ""
    return f"material {material.line_no}, {material.material}, {prefix}{code}"
