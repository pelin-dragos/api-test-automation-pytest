"""Shopping cart: lines, quantities, limits and the discounts a cart can carry."""

from __future__ import annotations

from collections.abc import Callable

import httpx
import pytest

from tests.api.conftest import CartFactory, ProductPool
from toolshop_api_tests.carts import CartApi
from toolshop_api_tests.catalogue import CatalogueApi
from toolshop_api_tests.models import ProductDetail

pytestmark = pytest.mark.regression

MAX_QUANTITY = 999_999_999
THOR_ONLY_ONE = "You can only have one Thor Hammer in the cart."


@pytest.mark.case("CRT-001")
@pytest.mark.risk("high")
def test_a_new_cart_is_empty_and_has_no_discount(carts: CartApi, make_cart: CartFactory) -> None:
    cart = carts.cart(make_cart())

    assert cart.cart_items == []
    assert cart.additional_discount_percentage is None


@pytest.mark.case("CRT-002")
@pytest.mark.smoke
@pytest.mark.risk("high")
def test_an_added_product_appears_in_the_cart_with_its_catalogue_data(
    carts: CartApi, make_cart: CartFactory, pool: ProductPool
) -> None:
    cart = carts.cart(make_cart((pool.ordinary, 2)))

    [item] = cart.cart_items
    assert item.quantity == 2
    assert item.product_id == pool.ordinary.id
    assert item.product.name == pool.ordinary.name
    assert item.product.price == pool.ordinary.price


@pytest.mark.case("CRT-003")
@pytest.mark.risk("high")
def test_adding_the_same_product_again_adds_to_its_quantity(
    carts: CartApi, make_cart: CartFactory, pool: ProductPool
) -> None:
    cart_id = make_cart((pool.ordinary, 2))

    assert carts.add_item(cart_id, pool.ordinary.id, 3).status_code == 200

    cart = carts.cart(cart_id)
    assert len(cart.cart_items) == 1
    assert cart.quantity_of(pool.ordinary.id) == 5


@pytest.mark.case("CRT-004")
@pytest.mark.risk("medium")
def test_different_products_get_separate_lines(
    carts: CartApi, make_cart: CartFactory, pool: ProductPool
) -> None:
    cart = carts.cart(make_cart((pool.ordinary, 1), (pool.other, 4)))

    assert {item.product_id for item in cart.cart_items} == {pool.ordinary.id, pool.other.id}
    assert cart.quantity_of(pool.other.id) == 4


@pytest.mark.case("CRT-005")
@pytest.mark.risk("high")
def test_setting_the_quantity_replaces_it(
    carts: CartApi, make_cart: CartFactory, pool: ProductPool
) -> None:
    cart_id = make_cart((pool.ordinary, 2))

    assert carts.set_quantity(cart_id, pool.ordinary.id, 7).status_code == 200

    assert carts.cart(cart_id).quantity_of(pool.ordinary.id) == 7


@pytest.mark.case("CRT-006")
@pytest.mark.risk("high")
def test_removing_a_product_leaves_the_other_lines(
    carts: CartApi, make_cart: CartFactory, pool: ProductPool
) -> None:
    cart_id = make_cart((pool.ordinary, 1), (pool.other, 1))

    assert carts.remove_item(cart_id, pool.ordinary.id).status_code == 204

    cart = carts.cart(cart_id)
    assert [item.product_id for item in cart.cart_items] == [pool.other.id]


@pytest.mark.case("CRT-007")
@pytest.mark.risk("medium")
def test_removing_a_product_that_is_not_in_the_cart_changes_nothing(
    carts: CartApi, make_cart: CartFactory, pool: ProductPool
) -> None:
    cart_id = make_cart((pool.ordinary, 2))

    response = carts.remove_item(cart_id, pool.other.id)

    assert response.status_code == 204
    assert carts.cart(cart_id).quantity_of(pool.ordinary.id) == 2


@pytest.mark.case("CRT-008")
@pytest.mark.risk("high")
def test_a_deleted_cart_is_gone(carts: CartApi, make_cart: CartFactory) -> None:
    cart_id = make_cart()

    assert carts.delete(cart_id).status_code == 204

    assert carts.get(cart_id).status_code == 404
    assert carts.delete(cart_id).status_code == 404


@pytest.mark.case("CRT-009")
@pytest.mark.risk("high")
@pytest.mark.negative
@pytest.mark.parametrize("quantity", [0, -1, 1.5, "abc", MAX_QUANTITY + 1, None])
def test_an_invalid_quantity_is_rejected_and_nothing_is_added(
    carts: CartApi, make_cart: CartFactory, pool: ProductPool, quantity: object
) -> None:
    cart_id = make_cart()

    response = carts.add_item(cart_id, pool.ordinary.id, quantity)

    assert response.status_code == 422
    assert "quantity" in response.json()["errors"]
    assert carts.cart(cart_id).cart_items == []


@pytest.mark.case("CRT-010")
@pytest.mark.risk("high")
@pytest.mark.negative
@pytest.mark.parametrize(
    ("body", "field"),
    [
        ({"quantity": 1}, "product_id"),
        ({"product_id": "does-not-exist", "quantity": 1}, "product_id"),
        ({"product_id": None, "quantity": 1}, "product_id"),
        ({}, "product_id"),
    ],
    ids=["missing-product", "unknown-product", "null-product", "empty-body"],
)
def test_a_missing_or_unknown_product_is_rejected(
    carts: CartApi, make_cart: CartFactory, body: dict[str, object], field: str
) -> None:
    response = carts.post_item(make_cart(), body)

    assert response.status_code == 422
    assert field in response.json()["errors"]


@pytest.mark.case("CRT-011")
@pytest.mark.risk("medium")
@pytest.mark.negative
@pytest.mark.parametrize(
    "operation",
    [
        lambda carts, product: carts.get("no-such-cart"),
        lambda carts, product: carts.add_item("no-such-cart", product, 1),
        lambda carts, product: carts.set_quantity("no-such-cart", product, 1),
        lambda carts, product: carts.remove_item("no-such-cart", product),
        lambda carts, product: carts.delete("no-such-cart"),
    ],
    ids=["get", "add", "set-quantity", "remove-item", "delete"],
)
def test_every_operation_on_an_unknown_cart_is_a_404(
    carts: CartApi,
    pool: ProductPool,
    operation: Callable[[CartApi, str], httpx.Response],
) -> None:
    assert operation(carts, pool.ordinary.id).status_code == 404


@pytest.mark.case("CRT-012")
@pytest.mark.risk("low")
def test_a_quantity_sent_as_a_numeric_string_is_accepted(
    carts: CartApi, make_cart: CartFactory, pool: ProductPool
) -> None:
    # Observed behaviour: "3" is converted to 3.
    cart_id = make_cart()

    assert carts.add_item(cart_id, pool.ordinary.id, "3").status_code == 200

    assert carts.cart(cart_id).quantity_of(pool.ordinary.id) == 3


@pytest.mark.case("CRT-013")
@pytest.mark.risk("medium")
def test_the_largest_allowed_quantity_in_one_request_is_accepted(
    carts: CartApi, make_cart: CartFactory, pool: ProductPool
) -> None:
    cart_id = make_cart()

    assert carts.add_item(cart_id, pool.ordinary.id, MAX_QUANTITY).status_code == 200

    assert carts.cart(cart_id).quantity_of(pool.ordinary.id) == MAX_QUANTITY


@pytest.mark.case("CRT-014")
@pytest.mark.risk("high")
@pytest.mark.negative
def test_only_one_thor_hammer_fits_in_a_cart(
    carts: CartApi, make_cart: CartFactory, pool: ProductPool
) -> None:
    cart_id = make_cart((pool.thor, 1))

    again = carts.add_item(cart_id, pool.thor.id, 1)
    several = carts.set_quantity(cart_id, pool.thor.id, 2)

    assert again.status_code == several.status_code == 400
    assert again.json()["message"] == several.json()["message"] == THOR_ONLY_ONE
    assert carts.cart(cart_id).quantity_of(pool.thor.id) == 1


@pytest.mark.case("CRT-015")
@pytest.mark.risk("medium")
@pytest.mark.negative
def test_several_thor_hammers_cannot_be_added_in_one_request(
    carts: CartApi, make_cart: CartFactory, pool: ProductPool
) -> None:
    cart_id = make_cart()

    response = carts.add_item(cart_id, pool.thor.id, 2)

    assert response.status_code == 400
    assert carts.cart(cart_id).cart_items == []


@pytest.mark.case("CRT-016")
@pytest.mark.risk("high")
def test_a_cart_with_a_rental_and_a_regular_product_gets_a_15_percent_discount(
    carts: CartApi, make_cart: CartFactory, pool: ProductPool
) -> None:
    cart = carts.cart(make_cart((pool.ordinary, 1), (pool.rental, 1)))

    assert cart.additional_discount_percentage == 15


@pytest.mark.case("CRT-017")
@pytest.mark.risk("medium")
@pytest.mark.parametrize("only", ["regular", "rental"])
def test_a_cart_with_only_one_kind_of_product_gets_no_additional_discount(
    carts: CartApi, make_cart: CartFactory, pool: ProductPool, only: str
) -> None:
    product = pool.ordinary if only == "regular" else pool.rental

    cart = carts.cart(make_cart((product, 2)))

    assert cart.additional_discount_percentage is None


@pytest.mark.case("CRT-018")
@pytest.mark.risk("medium")
def test_removing_the_rental_takes_the_additional_discount_away(
    carts: CartApi, make_cart: CartFactory, pool: ProductPool
) -> None:
    cart_id = make_cart((pool.ordinary, 1), (pool.rental, 1))

    carts.remove_item(cart_id, pool.rental.id)

    assert carts.cart(cart_id).additional_discount_percentage is None


LOCATION_DISCOUNTS = [
    pytest.param(41, 74, 5, id="new-york"),
    pytest.param(19, 73, 10, id="mumbai"),
    pytest.param(35, 139, 15, id="tokyo"),
    pytest.param(52, 5, 20, id="amsterdam"),
    pytest.param(54, 5, 20, id="amsterdam-latitude-at-the-limit"),
    pytest.param(52, 7, 20, id="amsterdam-longitude-at-the-limit"),
    pytest.param(54.5, 5, 0, id="just-outside-latitude"),
    pytest.param(52, 7.5, 0, id="just-outside-longitude"),
    pytest.param(0.5, 0.5, 0, id="far-away"),
]


@pytest.mark.case("CRT-019")
@pytest.mark.risk("high")
@pytest.mark.parametrize(("lat", "lng", "expected"), LOCATION_DISCOUNTS)
def test_a_cart_near_a_known_city_gets_that_citys_discount(
    carts: CartApi,
    make_cart: CartFactory,
    pool: ProductPool,
    lat: float,
    lng: float,
    expected: int,
) -> None:
    # A city counts as "near" when both coordinates are within 2 degrees of it, limits included.
    cart = carts.cart(make_cart((pool.location_offer, 1), lat=lat, lng=lng))

    [item] = cart.cart_items
    assert item.discount_percentage == expected


@pytest.mark.case("CRT-020")
@pytest.mark.risk("medium")
def test_a_cart_without_coordinates_has_no_location_discount(
    carts: CartApi, make_cart: CartFactory, pool: ProductPool
) -> None:
    cart = carts.cart(make_cart((pool.location_offer, 1)))

    [item] = cart.cart_items
    assert item.discount_percentage is None
    assert item.discounted_price is None


@pytest.mark.case("CRT-021")
@pytest.mark.risk("high")
def test_the_discounted_price_is_the_price_minus_the_percentage_rounded_to_cents(
    carts: CartApi, make_cart: CartFactory, pool: ProductPool
) -> None:
    cart = carts.cart(make_cart((pool.location_offer, 1), lat=52, lng=5))

    [item] = cart.cart_items
    assert item.discounted_price == round(pool.location_offer.price * 0.8, 2)


@pytest.mark.case("CRT-022")
@pytest.mark.risk("low")
def test_coordinates_sent_when_adding_an_item_are_ignored(
    carts: CartApi, make_cart: CartFactory, pool: ProductPool
) -> None:
    # Observed behaviour: only the coordinates given when the cart is created count.
    cart_id = make_cart()

    carts.post_item(
        cart_id, {"product_id": pool.location_offer.id, "quantity": 1, "lat": 52, "lng": 5}
    )

    [item] = carts.cart(cart_id).cart_items
    assert item.discount_percentage is None


@pytest.mark.case("CRT-023")
@pytest.mark.risk("medium")
@pytest.mark.negative
@pytest.mark.defect("DEF-023")
@pytest.mark.xfail(
    strict=True,
    reason="DEF-023 (candidate): setting the quantity of a product that is not in the cart "
    "answers 200 'item added or updated' but changes nothing",
)
def test_a_success_answer_to_a_quantity_change_means_the_cart_has_that_quantity(
    carts: CartApi, make_cart: CartFactory, pool: ProductPool
) -> None:
    cart_id = make_cart((pool.ordinary, 1))

    response = carts.set_quantity(cart_id, pool.other.id, 4)

    assert response.status_code != 200 or carts.cart(cart_id).quantity_of(pool.other.id) == 4


@pytest.mark.case("CRT-024")
@pytest.mark.risk("medium")
@pytest.mark.defect("DEF-024")
@pytest.mark.xfail(
    strict=True,
    reason="DEF-024 (candidate): the location discount is applied to products that are not "
    "location offers",
)
def test_the_location_discount_applies_only_to_location_offer_products(
    carts: CartApi, make_cart: CartFactory, pool: ProductPool
) -> None:
    cart = carts.cart(make_cart((pool.not_location_offer, 1), lat=52, lng=5))

    [item] = cart.cart_items
    assert not item.discount_percentage


@pytest.mark.case("CRT-025")
@pytest.mark.risk("medium")
@pytest.mark.defect("DEF-025")
@pytest.mark.xfail(
    strict=True,
    reason="DEF-025 (candidate): London (longitude 0) never gets its 25% discount because "
    "longitude 0 is treated as missing",
)
def test_a_cart_in_london_gets_the_london_discount(
    carts: CartApi, make_cart: CartFactory, pool: ProductPool
) -> None:
    cart = carts.cart(make_cart((pool.location_offer, 1), lat=51, lng=0))

    [item] = cart.cart_items
    assert item.discount_percentage == 25


@pytest.mark.case("CRT-026")
@pytest.mark.risk("high")
@pytest.mark.negative
@pytest.mark.defect("DEF-026")
@pytest.mark.xfail(
    strict=True,
    reason="DEF-026 (candidate): stock is never checked; a cart accepts more units than exist",
)
def test_more_units_than_are_in_stock_cannot_be_added(
    carts: CartApi, catalogue: CatalogueApi, make_cart: CartFactory, pool: ProductPool
) -> None:
    detail = ProductDetail.model_validate_json(catalogue.product(pool.ordinary.id).content)
    assert detail.stock is not None
    cart_id = make_cart()

    response = carts.add_item(cart_id, pool.ordinary.id, detail.stock + 1)

    assert 400 <= response.status_code < 500
