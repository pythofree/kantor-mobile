"""Obliczenia pieniężne: wyłącznie Decimal, nigdy float."""
from decimal import ROUND_HALF_UP, Decimal

CENT = Decimal("0.01")
RATE_PLACES = Decimal("0.0001")  # NBP podaje kursy z 4 miejscami po przecinku


def round_money(value: Decimal) -> Decimal:
    """Zaokrąglenie kwoty do 0,01 metodą ROUND_HALF_UP (np. 431.205 → 431.21)."""
    return value.quantize(CENT, rounding=ROUND_HALF_UP)
