"""Filters of `GET /products`: brand, category and the rental / eco-friendly flags."""

from __future__ import annotations

import pytest

from toolshop_api_tests.catalogue import CatalogueApi
from toolshop_api_tests.models import Brand, CategoryNode, Product

pytestmark = pytest.mark.regression

ECO_RATINGS = {"A", "B"}


def ids(products: list[Product]) -> set[str]:
    return {product.id for product in products}


@pytest.mark.case("FLT-001")
@pytest.mark.risk("high")
def test_filtering_by_brand_returns_only_that_brands_products(
    catalogue: CatalogueApi, brands: list[Brand]
) -> None:
    for brand in brands:
        first_page = catalogue.products_page(by_brand=brand.id)
        products = catalogue.all_products(by_brand=brand.id)

        assert products, f"brand {brand.name} has no products"
        assert len(products) == first_page.total
        assert {product.brand.id for product in products} == {brand.id}


@pytest.mark.case("FLT-002")
@pytest.mark.risk("high")
def test_the_brand_filters_together_cover_the_whole_catalogue(
    catalogue: CatalogueApi, brands: list[Brand], all_products: list[Product]
) -> None:
    per_brand = [catalogue.all_products(by_brand=brand.id) for brand in brands]

    covered = [product.id for products in per_brand for product in products]
    assert len(covered) == len(set(covered)), "a product appears under two brands"
    assert set(covered) == ids(all_products)


@pytest.mark.case("FLT-003")
@pytest.mark.risk("high")
def test_filtering_by_category_returns_only_that_categorys_products(
    catalogue: CatalogueApi, leaf_categories: list[CategoryNode]
) -> None:
    for category in leaf_categories:
        products = catalogue.all_products(by_category=category.id)

        assert {product.category.id for product in products} <= {category.id}


@pytest.mark.case("FLT-004")
@pytest.mark.risk("high")
def test_the_category_filters_together_cover_the_whole_catalogue(
    catalogue: CatalogueApi, leaf_categories: list[CategoryNode], all_products: list[Product]
) -> None:
    covered = [
        product.id
        for category in leaf_categories
        for product in catalogue.all_products(by_category=category.id)
    ]

    assert len(covered) == len(set(covered)), "a product appears under two categories"
    assert set(covered) == ids(all_products)


@pytest.mark.case("FLT-005")
@pytest.mark.risk("medium")
@pytest.mark.negative
@pytest.mark.parametrize("filter_name", ["by_brand", "by_category"])
def test_an_unknown_brand_or_category_returns_an_empty_page(
    catalogue: CatalogueApi, filter_name: str
) -> None:
    response = catalogue.list_products(**{filter_name: "does-not-exist"})

    assert response.status_code == 200
    body = response.json()
    assert body["data"] == []
    assert body["total"] == 0


@pytest.mark.case("FLT-006")
@pytest.mark.risk("medium")
def test_brand_and_category_filters_combine_as_an_intersection(
    catalogue: CatalogueApi, all_products: list[Product]
) -> None:
    sample = all_products[0]
    expected = {
        product.id
        for product in all_products
        if product.brand.id == sample.brand.id and product.category.id == sample.category.id
    }

    result = catalogue.all_products(by_brand=sample.brand.id, by_category=sample.category.id)

    assert expected, "the sample product must match its own filters"
    assert ids(result) == expected


@pytest.mark.case("FLT-007")
@pytest.mark.risk("medium")
def test_the_rental_filter_returns_only_rental_products(catalogue: CatalogueApi) -> None:
    rentals = catalogue.all_products(is_rental="true")

    assert rentals
    assert all(product.is_rental for product in rentals)


@pytest.mark.case("FLT-008")
@pytest.mark.risk("medium")
def test_rental_products_are_left_out_of_the_default_listing(
    all_products: list[Product],
) -> None:
    # Observed behaviour: rentals only show up when asked for with is_rental=true.
    assert not any(product.is_rental for product in all_products)


@pytest.mark.case("FLT-009")
@pytest.mark.risk("medium")
def test_the_eco_friendly_filter_returns_exactly_the_eco_friendly_products(
    catalogue: CatalogueApi, all_products: list[Product]
) -> None:
    eco = catalogue.all_products(eco_friendly="true")

    assert eco
    assert all(product.is_eco_friendly and product.co2_rating in ECO_RATINGS for product in eco)
    assert ids(eco) == {product.id for product in all_products if product.is_eco_friendly}


@pytest.mark.case("FLT-010")
@pytest.mark.risk("low")
@pytest.mark.parametrize("flag", ["is_rental", "eco_friendly"])
def test_one_is_accepted_as_a_synonym_for_true_in_flags(catalogue: CatalogueApi, flag: str) -> None:
    with_true = catalogue.products_page(**{flag: "true"})
    with_one = catalogue.products_page(**{flag: "1"})

    assert with_one.total == with_true.total
    assert [p.id for p in with_one.data] == [p.id for p in with_true.data]


@pytest.mark.case("FLT-011")
@pytest.mark.risk("low")
@pytest.mark.negative
@pytest.mark.parametrize("value", ["false", "0", ""])
@pytest.mark.parametrize("flag", ["is_rental", "eco_friendly"])
def test_a_flag_set_to_false_or_empty_does_not_filter(
    catalogue: CatalogueApi, flag: str, value: str
) -> None:
    # Observed behaviour: only a true value narrows the listing.
    unfiltered = catalogue.products_page()

    page = catalogue.products_page(**{flag: value})

    assert page.total == unfiltered.total


@pytest.mark.case("FLT-012")
@pytest.mark.risk("low")
@pytest.mark.negative
def test_an_unknown_query_parameter_is_ignored(catalogue: CatalogueApi) -> None:
    unfiltered = catalogue.products_page()

    page = catalogue.products_page(no_such_filter="x")

    assert page.total == unfiltered.total
