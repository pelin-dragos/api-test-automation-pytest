"""Favourite products: a private list per customer."""

from __future__ import annotations

import pytest

from tests.api.conftest import Customer
from toolshop_api_tests.favorites import FavoritesApi
from toolshop_api_tests.models import Product

pytestmark = pytest.mark.regression


def favorites_of(customer: Customer) -> FavoritesApi:
    return FavoritesApi(customer.client)


@pytest.mark.case("FAV-001")
@pytest.mark.risk("high")
def test_a_customer_can_add_a_product_to_their_favourites(
    customer: Customer, all_products: list[Product]
) -> None:
    product = all_products[0]

    favourite = favorites_of(customer).add(product.id)

    assert favourite.user_id == customer.id
    assert favourite.product_id == product.id
    assert favourite.id in favorites_of(customer).favorite_ids()


@pytest.mark.case("FAV-002")
@pytest.mark.risk("high")
def test_a_customer_sees_only_their_own_favourites(
    customer: Customer, other_customer: Customer, all_products: list[Product]
) -> None:
    mine = favorites_of(customer).add(all_products[0].id)
    theirs = favorites_of(other_customer).add(all_products[1].id)

    visible = favorites_of(customer).favorite_ids()

    assert mine.id in visible
    assert theirs.id not in visible


@pytest.mark.case("FAV-003")
@pytest.mark.risk("medium")
@pytest.mark.negative
def test_the_same_product_cannot_be_a_favourite_twice(
    customer: Customer, all_products: list[Product]
) -> None:
    favorites_of(customer).add(all_products[0].id)

    response = favorites_of(customer).post(all_products[0].id)

    assert response.status_code == 422
    assert response.json()["message"] == "Duplicate Entry"


@pytest.mark.case("FAV-004")
@pytest.mark.risk("medium")
@pytest.mark.negative
@pytest.mark.parametrize("product_id", ["no-such-product", None], ids=["unknown", "missing"])
def test_an_unknown_or_missing_product_cannot_be_a_favourite(
    customer: Customer, product_id: str | None
) -> None:
    response = favorites_of(customer).post(product_id)

    assert response.status_code == 422
    assert "product_id" in response.json()


@pytest.mark.case("FAV-005")
@pytest.mark.risk("medium")
def test_the_owner_can_read_a_favourite_by_id(
    customer: Customer, all_products: list[Product]
) -> None:
    favourite = favorites_of(customer).add(all_products[0].id)

    response = favorites_of(customer).get(favourite.id)

    assert response.status_code == 200
    assert response.json()["product_id"] == all_products[0].id


@pytest.mark.case("FAV-006")
@pytest.mark.risk("low")
@pytest.mark.negative
def test_an_unknown_favourite_is_a_404(customer: Customer) -> None:
    assert favorites_of(customer).get("no-such-favourite").status_code == 404


@pytest.mark.case("FAV-007")
@pytest.mark.risk("high")
def test_a_customer_can_remove_a_favourite(customer: Customer, all_products: list[Product]) -> None:
    favourite = favorites_of(customer).add(all_products[0].id)

    assert favorites_of(customer).delete(favourite.id).status_code == 204

    assert favourite.id not in favorites_of(customer).favorite_ids()


@pytest.mark.case("FAV-008")
@pytest.mark.risk("high")
@pytest.mark.negative
def test_another_customer_cannot_remove_my_favourite(
    customer: Customer, other_customer: Customer, all_products: list[Product]
) -> None:
    favourite = favorites_of(customer).add(all_products[0].id)

    favorites_of(other_customer).delete(favourite.id)

    assert favourite.id in favorites_of(customer).favorite_ids()


@pytest.mark.case("FAV-009")
@pytest.mark.risk("high")
@pytest.mark.negative
@pytest.mark.defect("DEF-015")
@pytest.mark.xfail(
    strict=True,
    reason="DEF-015: a favourite can be read by id by any logged-in customer; the owner is "
    "not checked",
)
def test_another_customer_cannot_read_my_favourite_by_id(
    customer: Customer, other_customer: Customer, all_products: list[Product]
) -> None:
    favourite = favorites_of(customer).add(all_products[0].id)

    response = favorites_of(other_customer).get(favourite.id)

    assert 400 <= response.status_code < 500
