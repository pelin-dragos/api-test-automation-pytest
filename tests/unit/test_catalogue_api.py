import httpx
import pytest
import respx

from toolshop_api_tests.catalogue import CatalogueApi
from toolshop_api_tests.client import ApiClient, UnexpectedResponseError
from toolshop_api_tests.models import CategoryNode

BASE_URL = "http://toolshop.test"


def product_json(product_id: str) -> dict[str, object]:
    return {
        "id": product_id,
        "name": f"Product {product_id}",
        "price": 9.99,
        "in_stock": True,
        "is_rental": False,
        "is_location_offer": False,
        "is_eco_friendly": False,
        "co2_rating": "C",
        "brand": {"id": "b1", "name": "Brand"},
        "category": {"id": "c1", "name": "Category"},  # nested categories may lack a slug
    }


def page_json(page: int, last_page: int, ids: list[str]) -> dict[str, object]:
    return {
        "current_page": page,
        "last_page": last_page,
        "per_page": 2,
        "total": 5,
        "data": [product_json(product_id) for product_id in ids],
    }


@pytest.fixture
def catalogue() -> CatalogueApi:
    return CatalogueApi(ApiClient(BASE_URL))


@respx.mock
def test_list_products_sends_the_given_query_parameters(catalogue: CatalogueApi) -> None:
    route = respx.get(f"{BASE_URL}/products").mock(
        return_value=httpx.Response(200, json=page_json(1, 1, ["a"]))
    )

    catalogue.list_products(sort="price,asc", page=2)

    params = route.calls.last.request.url.params
    assert params["sort"] == "price,asc"
    assert params["page"] == "2"


@respx.mock
def test_list_products_without_parameters_sends_no_query(catalogue: CatalogueApi) -> None:
    route = respx.get(f"{BASE_URL}/products").mock(
        return_value=httpx.Response(200, json=page_json(1, 1, ["a"]))
    )

    catalogue.list_products()

    assert route.calls.last.request.url.query == b""


@respx.mock
def test_products_page_parses_the_page_and_tolerates_a_category_without_slug(
    catalogue: CatalogueApi,
) -> None:
    respx.get(f"{BASE_URL}/products").mock(
        return_value=httpx.Response(200, json=page_json(1, 3, ["a", "b"]))
    )

    page = catalogue.products_page()

    assert [product.id for product in page.data] == ["a", "b"]
    assert page.last_page == 3
    assert page.data[0].category.slug is None


@respx.mock
def test_products_page_fails_clearly_on_an_error_response(catalogue: CatalogueApi) -> None:
    respx.get(f"{BASE_URL}/products").mock(return_value=httpx.Response(500, json={}))

    with pytest.raises(UnexpectedResponseError, match="returned 500, expected 200"):
        catalogue.products_page()


@respx.mock
def test_all_products_walks_every_page_in_order(catalogue: CatalogueApi) -> None:
    pages = {
        "1": page_json(1, 3, ["a", "b"]),
        "2": page_json(2, 3, ["c", "d"]),
        "3": page_json(3, 3, ["e"]),
    }

    def serve(request: httpx.Request) -> httpx.Response:
        return httpx.Response(200, json=pages[request.url.params.get("page", "1")])

    respx.get(f"{BASE_URL}/products").mock(side_effect=serve)

    products = catalogue.all_products(sort="name,asc")

    assert [product.id for product in products] == ["a", "b", "c", "d", "e"]


@respx.mock
def test_search_sends_the_query_and_returns_a_page(catalogue: CatalogueApi) -> None:
    route = respx.get(f"{BASE_URL}/products/search").mock(
        return_value=httpx.Response(200, json=page_json(1, 1, ["a"]))
    )

    page = catalogue.search_page("hammer", page=2)

    assert route.calls.last.request.url.params["q"] == "hammer"
    assert route.calls.last.request.url.params["page"] == "2"
    assert page.data[0].id == "a"


@respx.mock
def test_search_returns_the_raw_response_for_assertions_on_errors(
    catalogue: CatalogueApi,
) -> None:
    respx.get(f"{BASE_URL}/products/search").mock(return_value=httpx.Response(500, json={}))

    assert catalogue.search("x").status_code == 500


@respx.mock
def test_product_and_related_use_the_product_id_in_the_path(catalogue: CatalogueApi) -> None:
    detail = respx.get(f"{BASE_URL}/products/p1").mock(return_value=httpx.Response(200, json={}))
    related = respx.get(f"{BASE_URL}/products/p1/related").mock(
        return_value=httpx.Response(200, json=[])
    )

    catalogue.product("p1")
    catalogue.related_products("p1")

    assert detail.called
    assert related.called


@respx.mock
def test_brands_and_category_tree_are_parsed(catalogue: CatalogueApi) -> None:
    respx.get(f"{BASE_URL}/brands").mock(
        return_value=httpx.Response(200, json=[{"id": "b1", "name": "Brand", "slug": "brand"}])
    )
    respx.get(f"{BASE_URL}/categories/tree").mock(
        return_value=httpx.Response(
            200,
            json=[
                {
                    "id": "r1",
                    "name": "Root",
                    "slug": "root",
                    "parent_id": None,
                    "sub_categories": [
                        {"id": "l1", "name": "Leaf", "slug": "leaf", "parent_id": "r1"}
                    ],
                }
            ],
        )
    )

    assert [brand.name for brand in catalogue.brands()] == ["Brand"]
    tree = catalogue.category_tree()
    assert [leaf.id for leaf in tree[0].leaves()] == ["l1"]


def test_a_category_without_children_is_its_own_leaf() -> None:
    node = CategoryNode(id="x", name="Solo", slug="solo")

    assert node.leaves() == [node]
