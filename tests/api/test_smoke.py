import pytest

from toolshop_api_tests.client import ApiClient

pytestmark = pytest.mark.smoke


@pytest.mark.case("SMK-001")
@pytest.mark.risk("high")
def test_status_endpoint_reports_the_application(client: ApiClient) -> None:
    response = client.get("/status")

    assert response.status_code == 200
    assert response.json()["app_name"] == "Toolshop"


@pytest.mark.case("SMK-002")
@pytest.mark.risk("high")
def test_product_list_is_paginated(client: ApiClient) -> None:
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
    product = client.get("/products").json()["data"][0]

    assert {"id", "name", "price", "category", "brand", "in_stock"} <= product.keys()
    assert product["price"] > 0
