import pytest

from toolshop_api_tests.client import ApiClient

pytestmark = pytest.mark.smoke


@pytest.mark.case("SMK-001")
@pytest.mark.risk("high")
def test_status_endpoint_reports_the_application(client: ApiClient) -> None:
    """The cheapest check there is: is the right application answering at all?

    If this fails, every other test would fail for the same reason, so it runs first in the
    smoke suite and tells you to look at the environment, not at the tests.
    """
    response = client.get("/status")

    assert response.status_code == 200
    assert response.json()["app_name"] == "Toolshop"


@pytest.mark.case("SMK-002")
@pytest.mark.risk("high")
def test_product_list_is_paginated(client: ApiClient) -> None:
    """The product list is the front door of the shop; clients rely on its paging fields.

    The assertions check relationships (page size >= items, last page >= current page), not
    fixed numbers, so they stay true when the catalogue grows.
    """
    response = client.get("/products")

    assert response.status_code == 200
    page = response.json()
    assert page["current_page"] == 1
    assert 0 < len(page["data"]) <= page["per_page"]
    assert page["total"] >= len(page["data"])
    assert page["last_page"] >= page["current_page"]


@pytest.mark.case("SMK-003")
@pytest.mark.risk("medium")
def test_product_has_the_fields_clients_rely_on(client: ApiClient) -> None:
    """A basic contract check: the fields a storefront needs are present (a subset check, `<=`)."""
    product = client.get("/products").json()["data"][0]

    assert {"id", "name", "price", "category", "brand", "in_stock"} <= product.keys()
    assert product["price"] > 0
