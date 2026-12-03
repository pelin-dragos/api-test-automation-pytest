"""Who may create or change products, brands and categories.

Administrators may; nobody else. The tests that show the opposite (DEF-017, DEF-018) really
create data when the defect is present, so everything is registered with `tracked` and removed.
"""

from __future__ import annotations

import pytest

from tests.api.security.conftest import Actors, Tracked
from toolshop_api_tests.catalogue import CatalogueApi
from toolshop_api_tests.catalogue_admin import CatalogueAdminApi, build_product_body
from toolshop_api_tests.client import ApiClient
from toolshop_api_tests.models import ProductDetail

pytestmark = [pytest.mark.regression, pytest.mark.mutates_shared_data]

DENIED = (401, 403)


def caller(actors: Actors, who: str) -> ApiClient:
    """The client for a parametrized caller: anyone not logged in, or an ordinary customer."""
    return actors.anonymous if who == "anonymous" else actors.other.client


@pytest.mark.case("SEC-001")
@pytest.mark.risk("high")
def test_an_administrator_can_create_change_and_delete_a_product(
    admin_catalogue: CatalogueAdminApi,
    catalogue: CatalogueApi,
    tracked: Tracked,
    product_template: dict[str, str],
) -> None:
    created = admin_catalogue.create_product(build_product_body(**product_template))
    tracked.from_response("product", created)
    assert created.status_code == 201
    product_id = str(created.json()["id"])

    assert admin_catalogue.patch_product(product_id, {"price": 12.5}).status_code == 200
    detail = ProductDetail.model_validate_json(catalogue.product(product_id).content)
    assert detail.price == 12.5

    assert admin_catalogue.delete_product(product_id).status_code == 204
    assert catalogue.product(product_id).status_code == 404


@pytest.mark.case("SEC-002")
@pytest.mark.risk("medium")
@pytest.mark.parametrize("kind", ["brand", "category"])
def test_an_administrator_can_create_and_delete_a_brand_or_category(
    admin_catalogue: CatalogueAdminApi, tracked: Tracked, kind: str
) -> None:
    create = admin_catalogue.create_brand if kind == "brand" else admin_catalogue.create_category
    delete = admin_catalogue.delete_brand if kind == "brand" else admin_catalogue.delete_category

    created = create()
    tracked.from_response(kind, created)

    assert created.status_code == 201
    assert delete(str(created.json()["id"])).status_code == 204


@pytest.mark.case("SEC-003")
@pytest.mark.risk("high")
@pytest.mark.negative
@pytest.mark.defect("DEF-017")
@pytest.mark.xfail(strict=True, reason="DEF-017: anyone, even without a token, can create products")
@pytest.mark.parametrize("who", ["anonymous", "customer"])
def test_only_an_administrator_can_create_a_product(
    actors: Actors, tracked: Tracked, product_template: dict[str, str], who: str
) -> None:
    api = CatalogueAdminApi(caller(actors, who))

    response = api.create_product(build_product_body(**product_template))
    tracked.from_response("product", response)

    assert response.status_code in DENIED


@pytest.mark.case("SEC-004")
@pytest.mark.risk("high")
@pytest.mark.negative
@pytest.mark.defect("DEF-017")
@pytest.mark.xfail(
    strict=True, reason="DEF-017: anyone, even without a token, can change a product's price"
)
@pytest.mark.parametrize("who", ["anonymous", "customer"])
def test_only_an_administrator_can_change_a_products_price(
    actors: Actors,
    admin_catalogue: CatalogueAdminApi,
    catalogue: CatalogueApi,
    tracked: Tracked,
    product_template: dict[str, str],
    who: str,
) -> None:
    # The product is the test's own, so a successful (wrong) change never touches real data.
    created = admin_catalogue.create_product(build_product_body(**product_template))
    tracked.from_response("product", created)
    product_id = str(created.json()["id"])
    api = CatalogueAdminApi(caller(actors, who))

    response = api.patch_product(product_id, {"price": 0.01})

    assert response.status_code in DENIED
    assert ProductDetail.model_validate_json(catalogue.product(product_id).content).price == 9.99


@pytest.mark.case("SEC-005")
@pytest.mark.risk("medium")
@pytest.mark.negative
@pytest.mark.defect("DEF-018")
@pytest.mark.xfail(
    strict=True,
    reason="DEF-018: brands and categories can be created without the administrator role",
)
@pytest.mark.parametrize("kind", ["brand", "category"])
@pytest.mark.parametrize("who", ["anonymous", "customer"])
def test_only_an_administrator_can_create_a_brand_or_category(
    actors: Actors, tracked: Tracked, kind: str, who: str
) -> None:
    api = CatalogueAdminApi(caller(actors, who))

    response = api.create_brand() if kind == "brand" else api.create_category()
    tracked.from_response(kind, response)

    assert response.status_code in DENIED
