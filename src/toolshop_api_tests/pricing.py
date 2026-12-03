"""The invoice pricing rules, written down as a pure function used as a test oracle.

The rules come from observing the API and reading the application's behaviour (there is no
requirements document), and each one is covered by a test that checks the real API against this
oracle:

1. Each line costs `quantity x unit price`, or the line's discounted price when the cart gave
   that line a location discount.
2. A cart that holds both a rental and a regular product gets an additional 15% discount on
   the subtotal (`additional_discount_percentage`, decided by the cart).
3. If MORE than half of the units are eco-friendly (CO2 rating A or B), a further 5% is taken
   off what remains after rule 2.

Amounts are not rounded here: the application does not round them either (see DEF-027).
"""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass

from toolshop_api_tests.models import Cart

ECO_RATINGS = frozenset({"A", "B"})
ECO_DISCOUNT_PERCENTAGE = 5.0


@dataclass(frozen=True)
class PricedLine:
    unit_price: float
    quantity: int
    co2_rating: str | None = None
    discounted_price: float | None = None  # set when the cart line carries a location discount


@dataclass(frozen=True)
class ExpectedAmounts:
    subtotal: float
    additional_discount_amount: float
    eco_discount_percentage: float
    eco_discount_amount: float
    total: float


def expected_amounts(
    lines: Sequence[PricedLine], additional_discount_percentage: float | None
) -> ExpectedAmounts:
    subtotal = sum(
        line.quantity * (line.discounted_price if line.discounted_price else line.unit_price)
        for line in lines
    )
    additional = subtotal * (additional_discount_percentage or 0) / 100

    units = sum(line.quantity for line in lines)
    eco_units = sum(line.quantity for line in lines if line.co2_rating in ECO_RATINGS)
    eco_percentage = ECO_DISCOUNT_PERCENTAGE if units and eco_units / units > 0.5 else 0.0
    eco_amount = (subtotal - additional) * eco_percentage / 100

    return ExpectedAmounts(
        subtotal=subtotal,
        additional_discount_amount=additional,
        eco_discount_percentage=eco_percentage,
        eco_discount_amount=eco_amount,
        total=subtotal - additional - eco_amount,
    )


def priced_lines(cart: Cart) -> list[PricedLine]:
    """The cart's lines in the form the pricing rules work on."""
    return [
        PricedLine(
            unit_price=item.product.price,
            quantity=item.quantity,
            co2_rating=item.product.co2_rating,
            discounted_price=item.discounted_price,
        )
        for item in cart.cart_items
    ]
