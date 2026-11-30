"""Exact conversions between API rupee amounts and stored paise. No floats."""

from decimal import Decimal

PAISE_PER_RUPEE = Decimal(100)


def rupees_to_paise(amount: Decimal) -> int:
    """Convert a rupee amount with at most two decimals to whole paise.

    Args:
        amount: Rupees, validated upstream to two decimal places.

    Returns:
        Whole paise.

    Raises:
        ValueError: If the amount has fractional paise.
    """
    paise = amount * PAISE_PER_RUPEE
    if paise != paise.to_integral_value():
        raise ValueError("amount has more than two decimal places")
    return int(paise)


def paise_to_rupees(paise: int) -> Decimal:
    """Convert whole paise to a two-decimal rupee amount.

    Args:
        paise: Whole paise.

    Returns:
        Rupees, quantised to two decimal places.
    """
    return (Decimal(paise) / PAISE_PER_RUPEE).quantize(Decimal("0.01"))
