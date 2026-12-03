"""Sorting of `GET /products` with `sort=<column>,<direction>`."""

from __future__ import annotations

import itertools
from collections.abc import Callable, Sequence
from typing import Any

import pytest

from toolshop_api_tests.catalogue import CatalogueApi
from toolshop_api_tests.models import Product

pytestmark = pytest.mark.regression

SORT_KEYS: dict[str, Callable[[Product], Any]] = {
    "price": lambda product: product.price,
    "name": lambda product: product.name.casefold(),
    "co2_rating": lambda product: product.co2_rating or "",
}
SORT_COMBINATIONS = [(column, direction) for column in SORT_KEYS for direction in ("asc", "desc")]


def is_ordered(values: Sequence[Any], *, descending: bool) -> bool:
    pairs = list(itertools.pairwise(values))
    if descending:
        return all(earlier >= later for earlier, later in pairs)
    return all(earlier <= later for earlier, later in pairs)


@pytest.mark.case("SRT-001")
@pytest.mark.risk("medium")
def test_sorting_by_price_ascending_returns_non_decreasing_prices(
    catalogue: CatalogueApi,
) -> None:
    # Technique: check a property of the result (the order) instead of comparing with a
    # hard-coded list, so the test survives changes in the seed data.
    page = catalogue.products_page(sort="price,asc")

    prices = [product.price for product in page.data]
    assert len(prices) > 1, "need at least two products to check an order"
    assert is_ordered(prices, descending=False)


@pytest.mark.case("SRT-002")
@pytest.mark.risk("high")
@pytest.mark.parametrize(("column", "direction"), SORT_COMBINATIONS)
def test_sorting_orders_the_whole_catalogue_not_just_one_page(
    catalogue: CatalogueApi, column: str, direction: str
) -> None:
    products = catalogue.all_products(sort=f"{column},{direction}")

    values = [SORT_KEYS[column](product) for product in products]
    assert is_ordered(values, descending=direction == "desc")


def assert_pages_neither_drop_nor_repeat(
    catalogue: CatalogueApi, all_products: list[Product], sort: str
) -> None:
    # Ties (many products share a CO2 rating) must not make products repeat or vanish
    # when the sorted list is read page by page.
    sorted_ids = [p.id for p in catalogue.all_products(sort=sort)]

    assert len(sorted_ids) == len(set(sorted_ids)), "a product appears on two pages"
    assert set(sorted_ids) == {p.id for p in all_products}, "a product is on no page"


@pytest.mark.case("SRT-003")
@pytest.mark.risk("high")
@pytest.mark.parametrize(
    ("column", "direction"),
    [combination for combination in SORT_COMBINATIONS if combination != ("co2_rating", "desc")],
)
def test_sorting_neither_drops_nor_duplicates_products(
    catalogue: CatalogueApi,
    all_products: list[Product],
    column: str,
    direction: str,
) -> None:
    assert_pages_neither_drop_nor_repeat(catalogue, all_products, f"{column},{direction}")


@pytest.mark.case("SRT-004")
@pytest.mark.risk("low")
def test_the_column_name_is_case_insensitive(catalogue: CatalogueApi) -> None:
    lower = catalogue.products_page(sort="name,asc")
    upper = catalogue.products_page(sort="NAME,asc")

    assert [p.id for p in upper.data] == [p.id for p in lower.data]


@pytest.mark.case("SRT-005")
@pytest.mark.risk("low")
@pytest.mark.negative
def test_sorting_without_a_direction_does_not_fail(catalogue: CatalogueApi) -> None:
    response = catalogue.list_products(sort="price")

    assert response.status_code == 200


@pytest.mark.case("SRT-006")
@pytest.mark.risk("medium")
@pytest.mark.negative
@pytest.mark.defect("DEF-007")
@pytest.mark.xfail(strict=True, reason="DEF-007: an unknown sort column returns 500")
@pytest.mark.parametrize("sort", ["does_not_exist,asc", ",asc"])
def test_an_invalid_sort_column_is_a_client_error_not_a_server_error(
    catalogue: CatalogueApi, sort: str
) -> None:
    response = catalogue.list_products(sort=sort)

    assert 400 <= response.status_code < 500


@pytest.mark.case("SRT-007")
@pytest.mark.risk("high")
@pytest.mark.defect("DEF-022")
@pytest.mark.xfail(
    strict=False,
    reason="DEF-022 (candidate): sort=co2_rating,desc can repeat some products and skip others "
    "across pages (ties have no secondary order). Intermittent: it reproduced on a freshly "
    "seeded database and not after other tests had run, so XPASS is not an error.",
)
def test_sorting_by_co2_rating_descending_neither_drops_nor_duplicates_products(
    catalogue: CatalogueApi, all_products: list[Product]
) -> None:
    assert_pages_neither_drop_nor_repeat(catalogue, all_products, "co2_rating,desc")
