"""Invariants that must hold for every product, brand and category in the catalogue."""

from __future__ import annotations

import pytest

from toolshop_api_tests.models import Brand, CategoryNode, Product

pytestmark = pytest.mark.regression

CO2_RATINGS = {"A", "B", "C", "D", "E"}
ECO_RATINGS = {"A", "B"}


@pytest.mark.case("DAT-001")
@pytest.mark.risk("high")
def test_every_product_has_a_name_a_positive_price_and_a_valid_rating(
    all_products: list[Product],
) -> None:
    for product in all_products:
        assert product.name.strip(), product.id
        assert product.price > 0, product.name
        assert product.co2_rating in CO2_RATINGS | {None}, product.name


@pytest.mark.case("DAT-002")
@pytest.mark.risk("medium")
def test_product_names_are_unique(all_products: list[Product]) -> None:
    names = [product.name for product in all_products]

    assert len(names) == len(set(names))


@pytest.mark.case("DAT-003")
@pytest.mark.risk("low")
def test_prices_have_at_most_two_decimals(all_products: list[Product]) -> None:
    assert all(round(product.price, 2) == product.price for product in all_products)


@pytest.mark.case("DAT-004")
@pytest.mark.risk("medium")
def test_the_eco_flag_agrees_with_the_co2_rating(all_products: list[Product]) -> None:
    for product in all_products:
        assert product.is_eco_friendly == (product.co2_rating in ECO_RATINGS), product.name


@pytest.mark.case("DAT-005")
@pytest.mark.risk("medium")
def test_brands_are_unique_and_every_product_has_a_listed_brand(
    brands: list[Brand], all_products: list[Product]
) -> None:
    assert len({brand.id for brand in brands}) == len(brands)
    assert len({brand.name for brand in brands}) == len(brands)
    assert {product.brand.id for product in all_products} <= {brand.id for brand in brands}


@pytest.mark.case("DAT-006")
@pytest.mark.risk("medium")
def test_the_category_tree_is_consistent(
    category_tree: list[CategoryNode], leaf_categories: list[CategoryNode]
) -> None:
    assert all(root.parent_id is None for root in category_tree)
    for root in category_tree:
        assert all(child.parent_id == root.id for child in root.sub_categories)
    slugs = [leaf.slug for leaf in leaf_categories]
    assert len(slugs) == len(set(slugs))


@pytest.mark.case("DAT-007")
@pytest.mark.risk("high")
def test_every_product_belongs_to_a_leaf_category(
    leaf_categories: list[CategoryNode], all_products: list[Product]
) -> None:
    leaf_ids = {leaf.id for leaf in leaf_categories}

    assert {product.category.id for product in all_products} <= leaf_ids
