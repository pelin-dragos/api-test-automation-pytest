"""The `between=price,<min>,<max>` filter of `GET /products`."""

from __future__ import annotations

import pytest

from toolshop_api_tests.catalogue import CatalogueApi
from toolshop_api_tests.models import Product

pytestmark = pytest.mark.regression

RANGES = [(0, 5), (10, 20), (50, 200)]


def in_range(product: Product, low: float, high: float) -> bool:
    return low <= product.price <= high


@pytest.mark.case("PRC-001")
@pytest.mark.risk("high")
@pytest.mark.parametrize(("low", "high"), RANGES)
def test_every_product_returned_is_inside_the_range(
    catalogue: CatalogueApi, low: int, high: int
) -> None:
    products = catalogue.all_products(between=f"price,{low},{high}")

    assert products
    assert all(in_range(product, low, high) for product in products)


@pytest.mark.case("PRC-002")
@pytest.mark.risk("high")
@pytest.mark.parametrize(("low", "high"), RANGES)
def test_no_product_inside_the_range_is_missed(
    catalogue: CatalogueApi, all_products: list[Product], low: int, high: int
) -> None:
    expected = {product.id for product in all_products if in_range(product, low, high)}

    returned = {p.id for p in catalogue.all_products(between=f"price,{low},{high}")}

    assert returned == expected


@pytest.mark.case("PRC-003")
@pytest.mark.risk("medium")
def test_both_limits_of_the_range_are_inclusive(
    catalogue: CatalogueApi, all_products: list[Product]
) -> None:
    cheapest = min(all_products, key=lambda product: product.price)
    dearest = max(all_products, key=lambda product: product.price)

    for product in (cheapest, dearest):
        page = catalogue.products_page(between=f"price,{product.price},{product.price}")

        assert product.id in {p.id for p in page.data}


@pytest.mark.case("PRC-004")
@pytest.mark.risk("medium")
@pytest.mark.negative
def test_a_range_whose_minimum_is_above_its_maximum_is_empty(catalogue: CatalogueApi) -> None:
    page = catalogue.products_page(between="price,20,10")

    assert page.data == []
    assert page.total == 0


@pytest.mark.case("PRC-005")
@pytest.mark.risk("medium")
@pytest.mark.negative
@pytest.mark.parametrize("between", ["price,a,b", "price,,"])
def test_non_numeric_limits_return_an_empty_page_without_an_error(
    catalogue: CatalogueApi, between: str
) -> None:
    response = catalogue.list_products(between=between)

    assert response.status_code == 200
    assert response.json()["data"] == []


@pytest.mark.case("PRC-006")
@pytest.mark.risk("low")
def test_a_range_wider_than_the_catalogue_returns_everything(
    catalogue: CatalogueApi, all_products: list[Product]
) -> None:
    page = catalogue.products_page(between="price,0,100000")

    assert page.total == len(all_products)


@pytest.mark.case("PRC-007")
@pytest.mark.risk("low")
def test_a_negative_minimum_behaves_like_zero(catalogue: CatalogueApi) -> None:
    with_negative = catalogue.all_products(between="price,-5,5")
    with_zero = catalogue.all_products(between="price,0,5")

    assert {p.id for p in with_negative} == {p.id for p in with_zero}


@pytest.mark.case("PRC-008")
@pytest.mark.risk("medium")
@pytest.mark.negative
@pytest.mark.parametrize("between", ["price", "price,10"])
def test_an_incomplete_range_is_ignored(catalogue: CatalogueApi, between: str) -> None:
    # Observed behaviour: without both limits the filter is not applied.
    unfiltered = catalogue.products_page()

    page = catalogue.products_page(between=between)

    assert page.total == unfiltered.total


@pytest.mark.case("PRC-009")
@pytest.mark.risk("medium")
def test_the_range_combines_with_brand_filter_and_sorting(
    catalogue: CatalogueApi, all_products: list[Product]
) -> None:
    brand_id = all_products[0].brand.id
    low, high = 10, 60
    expected = {
        product.id
        for product in all_products
        if product.brand.id == brand_id and in_range(product, low, high)
    }

    result = catalogue.all_products(
        by_brand=brand_id, between=f"price,{low},{high}", sort="price,asc"
    )

    assert {p.id for p in result} == expected
    prices = [p.price for p in result]
    assert prices == sorted(prices)
