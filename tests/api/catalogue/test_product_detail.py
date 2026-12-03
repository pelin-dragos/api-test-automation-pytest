"""`GET /products/{id}` and `GET /products/{id}/related`."""

from __future__ import annotations

from collections import Counter

import pytest

from toolshop_api_tests.catalogue import CatalogueApi
from toolshop_api_tests.models import Product, ProductDetail

pytestmark = pytest.mark.regression

UNKNOWN_IDS = ["does-not-exist", "00000000000000000000000000"]


def product_with_siblings(all_products: list[Product]) -> Product:
    """A product whose category holds at least one other product."""
    per_category = Counter(product.category.id for product in all_products)
    return next(product for product in all_products if per_category[product.category.id] > 1)


@pytest.mark.case("PRD-001")
@pytest.mark.smoke
@pytest.mark.risk("high")
def test_the_detail_of_a_product_matches_its_catalogue_entry(
    catalogue: CatalogueApi, all_products: list[Product]
) -> None:
    for listed in all_products[:9]:
        response = catalogue.product(listed.id)

        assert response.status_code == 200
        detail = ProductDetail.model_validate_json(response.content)
        assert detail.id == listed.id
        assert detail.name == listed.name
        assert detail.price == listed.price
        assert detail.brand.id == listed.brand.id
        assert detail.category.id == listed.category.id


@pytest.mark.case("PRD-002")
@pytest.mark.risk("medium")
def test_in_stock_in_the_listing_agrees_with_the_stock_in_the_detail(
    catalogue: CatalogueApi, all_products: list[Product]
) -> None:
    for listed in all_products[:9]:
        detail = ProductDetail.model_validate_json(catalogue.product(listed.id).content)

        assert detail.stock is not None, "regular products always have a stock figure"
        assert detail.stock >= 0
        assert listed.in_stock == (detail.stock > 0)


@pytest.mark.case("PRD-003")
@pytest.mark.risk("high")
@pytest.mark.negative
@pytest.mark.parametrize("product_id", UNKNOWN_IDS)
def test_an_unknown_product_is_a_404_with_a_short_message(
    catalogue: CatalogueApi, product_id: str
) -> None:
    response = catalogue.product(product_id)

    assert response.status_code == 404
    assert set(response.json()) == {"message"}


@pytest.mark.case("PRD-004")
@pytest.mark.risk("medium")
def test_related_products_share_the_category_and_exclude_the_product_itself(
    catalogue: CatalogueApi, all_products: list[Product]
) -> None:
    product = product_with_siblings(all_products)

    response = catalogue.related_products(product.id)

    assert response.status_code == 200
    related = [Product.model_validate(item) for item in response.json()]
    assert related
    assert product.id not in {item.id for item in related}
    assert {item.category.id for item in related} == {product.category.id}


@pytest.mark.case("PRD-005")
@pytest.mark.risk("medium")
@pytest.mark.negative
@pytest.mark.defect("DEF-020")
@pytest.mark.xfail(
    strict=True, reason="DEF-020 (candidate): related products of an unknown id return 500"
)
@pytest.mark.parametrize("product_id", UNKNOWN_IDS)
def test_related_products_of_an_unknown_product_is_a_404(
    catalogue: CatalogueApi, product_id: str
) -> None:
    response = catalogue.related_products(product_id)

    assert response.status_code == 404


@pytest.mark.case("PRD-006")
@pytest.mark.risk("high")
@pytest.mark.negative
@pytest.mark.defect("DEF-008")
@pytest.mark.xfail(
    strict=True, reason="DEF-008: error responses include the exception class and a stack trace"
)
def test_an_error_response_does_not_expose_internal_details(catalogue: CatalogueApi) -> None:
    response = catalogue.related_products("does-not-exist")

    assert response.status_code >= 400
    assert not {"exception", "trace", "file", "line"} & set(response.json())
