import pytest

from toolshop_api_tests.models import Cart
from toolshop_api_tests.pricing import PricedLine, expected_amounts, priced_lines


def test_a_plain_cart_costs_price_times_quantity() -> None:
    lines = [PricedLine(14.15, 2), PricedLine(12.01, 1)]

    amounts = expected_amounts(lines, None)

    assert amounts.subtotal == pytest.approx(40.31)
    assert amounts.total == pytest.approx(40.31)
    assert amounts.additional_discount_amount == 0
    assert amounts.eco_discount_percentage == 0


def test_a_discounted_line_uses_its_discounted_price() -> None:
    amounts = expected_amounts([PricedLine(10.0, 2, discounted_price=8.0)], None)

    assert amounts.subtotal == pytest.approx(16.0)


def test_the_additional_discount_is_a_percentage_of_the_subtotal() -> None:
    amounts = expected_amounts([PricedLine(100.0, 1)], 15)

    assert amounts.additional_discount_amount == pytest.approx(15.0)
    assert amounts.total == pytest.approx(85.0)


@pytest.mark.parametrize(
    ("eco_units", "other_units", "expected_percentage"),
    [(1, 0, 5), (0, 1, 0), (1, 1, 0), (2, 2, 0), (2, 1, 5), (3, 2, 5), (1, 2, 0)],
)
def test_the_eco_discount_needs_more_than_half_of_the_units(
    eco_units: int, other_units: int, expected_percentage: int
) -> None:
    lines = [PricedLine(10.0, eco_units, "B"), PricedLine(10.0, other_units, "D")]

    amounts = expected_amounts([line for line in lines if line.quantity], None)

    assert amounts.eco_discount_percentage == expected_percentage


def test_the_eco_discount_applies_after_the_additional_discount() -> None:
    amounts = expected_amounts([PricedLine(100.0, 1, "A")], 15)

    assert amounts.eco_discount_amount == pytest.approx(85.0 * 0.05)
    assert amounts.total == pytest.approx(85.0 - 85.0 * 0.05)


def test_an_empty_cart_costs_nothing() -> None:
    amounts = expected_amounts([], None)

    assert amounts.total == 0
    assert amounts.eco_discount_percentage == 0


def test_priced_lines_are_built_from_the_cart_lines() -> None:
    cart = Cart.model_validate(
        {
            "id": "c1",
            "additional_discount_percentage": None,
            "cart_items": [
                {
                    "id": "i1",
                    "quantity": 2,
                    "product_id": "p1",
                    "discount_percentage": 20,
                    "discounted_price": 8.0,
                    "product": {
                        "id": "p1",
                        "name": "Hammer",
                        "price": 10.0,
                        "is_rental": False,
                        "is_location_offer": True,
                        "co2_rating": "B",
                    },
                }
            ],
        }
    )

    assert priced_lines(cart) == [PricedLine(10.0, 2, "B", 8.0)]
    assert cart.quantity_of("p1") == 2
    assert cart.quantity_of("missing") == 0
