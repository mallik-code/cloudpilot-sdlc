"""Display helpers for trace text. Rounding happens here only, never in the maths."""

from decimal import ROUND_HALF_UP, Decimal

PAISE_PER_RUPEE = 100
_HS_LEVEL_NAMES = {2: "chapter", 4: "heading", 6: "subheading"}
_TWO_PLACES = Decimal("0.01")


def format_inr(paise: int) -> str:
    """Format paise as rupees with Indian digit grouping.

    Args:
        paise: Amount in paise.

    Returns:
        Text such as ``INR 1,25,000.00``.
    """
    sign = "-" if paise < 0 else ""
    rupees, rem = divmod(abs(paise), PAISE_PER_RUPEE)
    digits = str(rupees)
    if len(digits) > 3:
        head, tail = digits[:-3], digits[-3:]
        groups: list[str] = []
        while len(head) > 2:
            groups.insert(0, head[-2:])
            head = head[:-2]
        groups.insert(0, head)
        digits = ",".join([*groups, tail])
    return f"{sign}INR {digits}.{rem:02d}"


def format_hs(code: str) -> str:
    """Format an HS code at its own precision (``62``, ``62.03``, ``6203.42``).

    Args:
        code: Two, four or six digits.

    Returns:
        The dotted display form.
    """
    if len(code) == 4:
        return f"{code[:2]}.{code[2:]}"
    if len(code) == 6:
        return f"{code[:4]}.{code[4:]}"
    return code


def hs_level_name(digits: int) -> str:
    """Name the HS level for a prefix length.

    Args:
        digits: 2, 4 or 6.

    Returns:
        ``chapter``, ``heading`` or ``subheading``.
    """
    return _HS_LEVEL_NAMES[digits]


def format_percent(value: Decimal) -> str:
    """Format a percentage to two decimal places, rounding half up.

    Args:
        value: Percentage value.

    Returns:
        Text such as ``96.67%``.
    """
    return f"{value.quantize(_TWO_PLACES, rounding=ROUND_HALF_UP)}%"


def format_threshold(value: Decimal) -> str:
    """Format a rule threshold without trailing zeros (``50%``, ``42.5%``).

    Args:
        value: Threshold percentage from the rules data.

    Returns:
        Compact percentage text.
    """
    return f"{value.normalize():f}%"
