"""Integer money helpers.

Prices are stored as paise (1 rupee = 100 paise). Binary floating point cannot
represent 0.10 exactly, so currency never uses float.
"""

from decimal import Decimal, ROUND_HALF_UP

PAISE_PER_RUPEE = 100
_RUPEE_QUANTUM = Decimal("0.01")


def to_paise(amount: Decimal) -> int:
    """Convert a rupee amount to paise, allowing at most two decimal places."""
    if not isinstance(amount, Decimal):
        raise TypeError("Money amounts must be decimal.Decimal, not float")
    if amount < 0:
        raise ValueError("Money amounts cannot be negative")
    exponent = amount.as_tuple().exponent
    if isinstance(exponent, int) and exponent < -2:
        raise ValueError("Money amounts support at most two decimal places")
    quantized = amount.quantize(_RUPEE_QUANTUM, rounding=ROUND_HALF_UP)
    return int(quantized * PAISE_PER_RUPEE)


def from_paise(paise: int) -> Decimal:
    """Convert paise to a rupee Decimal with two decimal places."""
    if isinstance(paise, bool) or not isinstance(paise, int):
        raise TypeError("Paise must be an int")
    if paise < 0:
        raise ValueError("Paise cannot be negative")
    return (Decimal(paise) / Decimal(PAISE_PER_RUPEE)).quantize(_RUPEE_QUANTUM)


def apply_basis_points(amount_paise: int, basis_points: int) -> int:
    """Return `amount_paise * basis_points / 10000`, rounded half up.

    100 basis points is 1%. The half-up step is the added 5000 before integer
    division by 10000.
    """
    if isinstance(amount_paise, bool) or not isinstance(amount_paise, int):
        raise TypeError("amount_paise must be an int")
    if isinstance(basis_points, bool) or not isinstance(basis_points, int):
        raise TypeError("basis_points must be an int")
    if amount_paise < 0 or basis_points < 0:
        raise ValueError("Tax inputs cannot be negative")
    return (amount_paise * basis_points + 5_000) // 10_000
