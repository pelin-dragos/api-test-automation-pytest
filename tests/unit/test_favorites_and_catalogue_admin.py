import httpx
import pytest
import respx

from toolshop_api_tests.catalogue_admin import (
    CatalogueAdminApi,
    build_product_body,
    unique_slug,
)
from toolshop_api_tests.client import ApiClient, UnexpectedResponseError
from toolshop_api_tests.favorites import FavoritesApi
from toolshop_api_tests.users import UserApi

BASE_URL = "http://toolshop.test"
FAVORITE = {"id": "f1", "user_id": "u1", "product_id": "p1"}


@pytest.fixture
def client() -> ApiClient:
    return ApiClient(BASE_URL)


@respx.mock
def test_a_favourite_is_added_listed_read_and_removed(client: ApiClient) -> None:
    post = respx.post(f"{BASE_URL}/favorites").mock(return_value=httpx.Response(201, json=FAVORITE))
    listing = respx.get(f"{BASE_URL}/favorites").mock(
        return_value=httpx.Response(200, json=[FAVORITE])
    )
    get = respx.get(f"{BASE_URL}/favorites/f1").mock(return_value=httpx.Response(200, json={}))
    delete = respx.delete(f"{BASE_URL}/favorites/f1").mock(return_value=httpx.Response(204))
    favorites = FavoritesApi(client)

    assert favorites.add("p1").id == "f1"
    assert favorites.favorite_ids() == {"f1"}
    favorites.get("f1")
    favorites.delete("f1")

    assert post.calls.last.request.read() == b'{"product_id":"p1"}'
    assert listing.called
    assert get.called
    assert delete.called


@respx.mock
def test_posting_a_favourite_without_a_product_sends_an_empty_body(client: ApiClient) -> None:
    route = respx.post(f"{BASE_URL}/favorites").mock(return_value=httpx.Response(422, json={}))

    FavoritesApi(client).post(None)

    assert route.calls.last.request.read() == b"{}"


@respx.mock
def test_adding_a_favourite_fails_clearly_when_refused(client: ApiClient) -> None:
    respx.post(f"{BASE_URL}/favorites").mock(return_value=httpx.Response(422, json={}))

    with pytest.raises(UnexpectedResponseError):
        FavoritesApi(client).add("p1")


def test_a_product_body_has_valid_defaults_and_accepts_overrides() -> None:
    body = build_product_body(category_id="c", brand_id="b", image_id="i", price=1.5)

    assert body["category_id"] == "c"
    assert body["brand_id"] == "b"
    assert body["product_image_id"] == "i"
    assert body["price"] == 1.5
    assert str(body["name"]).startswith("QA test product")


def test_generated_slugs_are_unique_and_url_safe() -> None:
    slugs = {unique_slug() for _ in range(20)}

    assert len(slugs) == 20
    assert all(slug.startswith("qa-") and slug.replace("-", "").isalnum() for slug in slugs)


@respx.mock
def test_catalogue_admin_operations_use_the_documented_paths(client: ApiClient) -> None:
    routes = {
        "create-product": respx.post(f"{BASE_URL}/products").mock(
            return_value=httpx.Response(201, json={})
        ),
        "patch-product": respx.patch(f"{BASE_URL}/products/p1").mock(
            return_value=httpx.Response(200, json={})
        ),
        "delete-product": respx.delete(f"{BASE_URL}/products/p1").mock(
            return_value=httpx.Response(204)
        ),
        "create-brand": respx.post(f"{BASE_URL}/brands").mock(
            return_value=httpx.Response(201, json={})
        ),
        "delete-brand": respx.delete(f"{BASE_URL}/brands/b1").mock(
            return_value=httpx.Response(204)
        ),
        "create-category": respx.post(f"{BASE_URL}/categories").mock(
            return_value=httpx.Response(201, json={})
        ),
        "delete-category": respx.delete(f"{BASE_URL}/categories/c1").mock(
            return_value=httpx.Response(204)
        ),
    }
    admin = CatalogueAdminApi(client)

    admin.create_product({"name": "x"})
    admin.patch_product("p1", {"price": 1})
    admin.delete_product("p1")
    admin.create_brand(slug="fixed-slug")
    admin.delete_brand("b1")
    admin.create_category()
    admin.delete_category("c1")

    assert all(route.called for route in routes.values())
    assert b'"slug":"fixed-slug"' in routes["create-brand"].calls.last.request.read()


@respx.mock
def test_the_two_factor_login_route_is_called_with_the_given_body(client: ApiClient) -> None:
    route = respx.post(f"{BASE_URL}/totp/login/totp").mock(
        return_value=httpx.Response(401, json={})
    )

    UserApi(client).totp_login({"totp": "123456"})

    assert route.calls.last.request.read() == b'{"totp":"123456"}'
