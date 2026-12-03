"""Pagination of `GET /products`: page size, boundaries, invalid page numbers."""

from __future__ import annotations

import math

import pytest

from toolshop_api_tests.catalogue import CatalogueApi
from toolshop_api_tests.models import Product

pytestmark = pytest.mark.regression


@pytest.mark.case("PAG-001")
@pytest.mark.smoke
@pytest.mark.risk("high")
def test_first_page_is_full_and_its_metadata_is_consistent(catalogue: CatalogueApi) -> None:
    page = catalogue.products_page()

    assert page.current_page == 1
    assert page.per_page > 0
    assert len(page.data) == min(page.per_page, page.total)
    assert page.last_page == math.ceil(page.total / page.per_page)


@pytest.mark.case("PAG-002")
@pytest.mark.risk("high")
def test_walking_every_page_returns_each_product_exactly_once(
    catalogue: CatalogueApi, all_products: list[Product]
) -> None:
    total = catalogue.products_page().total
    ids = [product.id for product in all_products]

    assert len(ids) == total
    assert len(set(ids)) == total


@pytest.mark.case("PAG-003")
@pytest.mark.risk("medium")
def test_last_page_holds_the_remaining_products(catalogue: CatalogueApi) -> None:
    first = catalogue.products_page()
    last = catalogue.products_page(page=first.last_page)

    assert len(last.data) == first.total - first.per_page * (first.last_page - 1)
    assert 0 < len(last.data) <= first.per_page


@pytest.mark.case("PAG-004")
@pytest.mark.risk("medium")
def test_second_page_continues_where_the_first_ended(catalogue: CatalogueApi) -> None:
    first = catalogue.products_page(page=1)
    second = catalogue.products_page(page=2)

    assert second.current_page == 2
    assert {p.id for p in first.data}.isdisjoint({p.id for p in second.data})


@pytest.mark.case("PAG-005")
@pytest.mark.risk("medium")
@pytest.mark.negative
@pytest.mark.parametrize("pages_past_the_end", [1, 1000])
def test_a_page_past_the_end_is_empty_and_keeps_the_totals(
    catalogue: CatalogueApi, pages_past_the_end: int
) -> None:
    first = catalogue.products_page()

    page = catalogue.products_page(page=first.last_page + pages_past_the_end)

    assert page.data == []
    assert page.total == first.total
    assert page.last_page == first.last_page


@pytest.mark.case("PAG-006")
@pytest.mark.risk("medium")
@pytest.mark.negative
@pytest.mark.parametrize("invalid_page", ["0", "-1", "abc", "1.5", ""])
def test_an_invalid_page_number_falls_back_to_the_first_page(
    catalogue: CatalogueApi, invalid_page: str
) -> None:
    # Observed behaviour: the API does not reject these values, it serves page 1.
    first = catalogue.products_page()

    response = catalogue.list_products(page=invalid_page)

    assert response.status_code == 200
    page = response.json()
    assert page["current_page"] == 1
    assert [item["id"] for item in page["data"]] == [p.id for p in first.data]


@pytest.mark.case("PAG-007")
@pytest.mark.risk("low")
def test_the_same_page_requested_twice_is_identical(catalogue: CatalogueApi) -> None:
    first = catalogue.products_page(page=2)
    again = catalogue.products_page(page=2)

    assert [p.id for p in first.data] == [p.id for p in again.data]
