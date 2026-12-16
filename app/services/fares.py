"""Demo discounts apply only to bus legs. Keep the operator's full fare intact."""
from decimal import Decimal, ROUND_HALF_UP
from typing import Literal

FareTier = Literal["standard", "student", "social"]


def cents(amount):
    return int((Decimal(str(amount)) * 100).quantize(Decimal("1"), rounding=ROUND_HALF_UP))


def fare_cents(amount, mode, tier):
    base = cents(amount)
    if mode.upper() != "BUS" or tier == "standard":
        return base
    if tier == "student":
        return (base + 1) // 2
    if tier == "social":
        return 0
    raise ValueError("Unknown fare tier.")


def bus_price(amount, tier):
    return fare_cents(amount, "BUS", tier) / 100
