"""What an invoice costs: subtotal, discounts and total.

The expected amounts come from `toolshop_api_tests.pricing`, which writes the pricing rules down
as a pure function; the plain-cart test also checks hard numbers so the oracle is not trusted
blindly.
"""

from __future__ import annotations

import pytest

from tests.api.conftest import CartFactory, Customer, ProductPool
from toolshop_api_tests.carts import CartApi
from toolshop_api_tests.models import Invoice
from toolshop_api_tests.pricing import ExpectedAmounts, expected_amounts, priced_lines

pytestmark = pytest.mark.regression

TOLERANCE = 1e-6


def assert_amounts(invoice: Invoice, expected: ExpectedAmounts) -> None:
    assert invoice.subtotal == pytest.approx(expected.subtotal, abs=TOLERANCE)
    assert invoice.additional_discount_amount == pytest.approx(
        expected.additional_discount_amount, abs=TOLERANCE
    )
    assert invoice.eco_discount_percentage == expected.eco_discount_percentage
    assert invoice.eco_discount_amount == pytest.approx(expected.eco_discount_amount, abs=TOLERANCE)
    assert invoice.total == pytest.approx(expected.total, abs=TOLERANCE)


def invoice_for(
    customer: Customer, carts: CartApi, cart_id: str
) -> tuple[Invoice, ExpectedAmounts]:
    """Create the invoice and compute what the pricing rules say it should cost."""
    cart = carts.cart(cart_id)
    invoice = customer.invoices.create(cart_id)
    return invoice, expected_amounts(priced_lines(cart), cart.additional_discount_percentage)


@pytest.mark.case("PRI-001")
@pytest.mark.smoke
@pytest.mark.risk("high")
def test_a_plain_invoice_costs_the_sum_of_price_times_quantity(
    make_cart: CartFactory, customer: Customer, pool: ProductPool
) -> None:
    cart_id = make_cart((pool.ordinary, 2), (pool.other, 1))

    invoice = customer.invoices.create(cart_id)

    price = pool.ordinary.price * 2 + pool.other.price
    assert invoice.subtotal == pytest.approx(price, abs=TOLERANCE)
    assert invoice.total == pytest.approx(price, abs=TOLERANCE)
    assert invoice.additional_discount_amount == 0
    assert invoice.eco_discount_amount == 0


@pytest.mark.case("PRI-002")
@pytest.mark.risk("high")
def test_invoice_lines_mirror_the_cart_lines(
    make_cart: CartFactory, customer: Customer, pool: ProductPool
) -> None:
    cart_id = make_cart((pool.ordinary, 2), (pool.other, 3))
    invoice = customer.invoices.create(cart_id)

    lines = customer.invoices.invoice(invoice.id).invoicelines

    assert sorted((line.quantity, line.unit_price) for line in lines) == sorted(
        [(2, pool.ordinary.price), (3, pool.other.price)]
    )


@pytest.mark.case("PRI-003")
@pytest.mark.risk("high")
def test_a_cart_with_a_rental_and_a_regular_product_is_invoiced_15_percent_less(
    carts: CartApi, make_cart: CartFactory, customer: Customer, pool: ProductPool
) -> None:
    cart_id = make_cart((pool.ordinary, 1), (pool.rental, 1))

    invoice, expected = invoice_for(customer, carts, cart_id)

    assert invoice.additional_discount_percentage == 15
    assert invoice.additional_discount_amount == pytest.approx(invoice.subtotal * 0.15)
    assert_amounts(invoice, expected)


ECO_CASES = [
    pytest.param([("eco", 1)], 5, id="only-eco"),
    pytest.param([("ordinary", 1)], 0, id="only-regular"),
    pytest.param([("eco", 1), ("ordinary", 1)], 0, id="half-eco-one-of-two"),
    pytest.param([("eco", 2), ("ordinary", 2)], 0, id="exactly-half-eco"),
    pytest.param([("eco", 1), ("ordinary", 2)], 0, id="a-third-eco"),
    pytest.param([("eco", 2), ("ordinary", 1)], 5, id="two-thirds-eco"),
    pytest.param([("eco", 3), ("ordinary", 2)], 5, id="three-fifths-eco"),
]


@pytest.mark.case("PRI-004")
@pytest.mark.risk("high")
@pytest.mark.parametrize(("mix", "expected_percentage"), ECO_CASES)
def test_the_eco_discount_needs_more_than_half_of_the_units_to_be_eco_friendly(
    carts: CartApi,
    make_cart: CartFactory,
    customer: Customer,
    pool: ProductPool,
    mix: list[tuple[str, int]],
    expected_percentage: int,
) -> None:
    product = {"eco": pool.eco, "ordinary": pool.ordinary}
    cart_id = make_cart(*[(product[kind], quantity) for kind, quantity in mix])

    invoice, expected = invoice_for(customer, carts, cart_id)

    assert invoice.eco_discount_percentage == expected_percentage
    assert_amounts(invoice, expected)


@pytest.mark.case("PRI-005")
@pytest.mark.risk("medium")
def test_the_eco_discount_is_taken_off_the_price_after_the_additional_discount(
    carts: CartApi, make_cart: CartFactory, customer: Customer, pool: ProductPool
) -> None:
    cart_id = make_cart((pool.eco, 2), (pool.rental, 1))

    invoice, expected = invoice_for(customer, carts, cart_id)

    after_additional = invoice.subtotal - invoice.additional_discount_amount
    assert invoice.additional_discount_percentage == 15
    assert invoice.eco_discount_percentage == 5
    assert invoice.eco_discount_amount == pytest.approx(after_additional * 0.05, abs=TOLERANCE)
    assert_amounts(invoice, expected)


@pytest.mark.case("PRI-006")
@pytest.mark.risk("high")
def test_a_location_discount_lowers_the_line_price_on_the_invoice(
    carts: CartApi, make_cart: CartFactory, customer: Customer, pool: ProductPool
) -> None:
    cart_id = make_cart((pool.location_offer, 2), lat=52, lng=5)

    invoice, expected = invoice_for(customer, carts, cart_id)

    [line] = customer.invoices.invoice(invoice.id).invoicelines
    assert line.discount_percentage == 20
    assert line.discounted_price == round(pool.location_offer.price * 0.8, 2)
    assert invoice.subtotal == pytest.approx(2 * line.discounted_price, abs=TOLERANCE)
    assert_amounts(invoice, expected)


@pytest.mark.case("PRI-007")
@pytest.mark.risk("medium")
@pytest.mark.defect("DEF-027")
@pytest.mark.xfail(
    strict=True,
    reason="DEF-027 (candidate): invoice amounts are not rounded to cents (for example 36.5845)",
)
def test_invoice_amounts_are_rounded_to_whole_cents(
    make_cart: CartFactory, customer: Customer, pool: ProductPool
) -> None:
    cart_id = make_cart((pool.eco, 2), (pool.ordinary, 1))

    invoice = customer.invoices.create(cart_id)

    for amount in (invoice.subtotal, invoice.eco_discount_amount, invoice.total):
        assert round(amount, 2) == amount
