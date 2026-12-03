import httpx
import pytest
import respx

from toolshop_api_tests.carts import CartApi
from toolshop_api_tests.client import ApiClient, UnexpectedResponseError
from toolshop_api_tests.invoices import InvoiceApi, PaymentApi, build_invoice_body
from toolshop_api_tests.users import delete_user

BASE_URL = "http://toolshop.test"

CART: dict[str, object] = {
    "id": "c1",
    "additional_discount_percentage": None,
    "lat": None,
    "lng": None,
    "cart_items": [],
}
INVOICE: dict[str, object] = {
    "id": "i1",
    "invoice_number": "INV-2026000001",
    "user_id": "u1",
    "subtotal": 10.0,
    "total": 10.0,
    "additional_discount_percentage": None,
    "additional_discount_amount": 0,
    "eco_discount_percentage": 0,
    "eco_discount_amount": 0,
    "billing_street": "Main Street 1",
    "billing_city": "Amsterdam",
    "billing_country": "NL",
}


@pytest.fixture
def client() -> ApiClient:
    return ApiClient(BASE_URL)


@respx.mock
def test_create_cart_returns_the_new_id_and_sends_coordinates_only_when_given(
    client: ApiClient,
) -> None:
    route = respx.post(f"{BASE_URL}/carts").mock(
        return_value=httpx.Response(201, json={"id": "c1"})
    )
    carts = CartApi(client)

    assert carts.create() == "c1"
    assert route.calls.last.request.read() == b""
    carts.create(lat=52, lng=5)
    assert route.calls.last.request.read() == b'{"lat":52,"lng":5}'


@respx.mock
def test_fill_adds_each_line_and_fails_when_one_is_refused(client: ApiClient) -> None:
    respx.post(f"{BASE_URL}/carts/c1").mock(
        side_effect=[httpx.Response(200, json={}), httpx.Response(422, json={})]
    )

    with pytest.raises(UnexpectedResponseError):
        CartApi(client).fill("c1", [("p1", 1), ("p2", 2)])


@respx.mock
def test_fill_with_no_lines_sends_nothing(client: ApiClient) -> None:
    route = respx.post(f"{BASE_URL}/carts/c1").mock(return_value=httpx.Response(200, json={}))

    CartApi(client).fill("c1", [])

    assert not route.called


@respx.mock
def test_cart_operations_use_the_documented_paths_and_bodies(client: ApiClient) -> None:
    add = respx.post(f"{BASE_URL}/carts/c1").mock(return_value=httpx.Response(200, json={}))
    put = respx.put(f"{BASE_URL}/carts/c1/product/quantity").mock(
        return_value=httpx.Response(200, json={})
    )
    remove = respx.delete(f"{BASE_URL}/carts/c1/product/p1").mock(return_value=httpx.Response(204))
    delete = respx.delete(f"{BASE_URL}/carts/c1").mock(return_value=httpx.Response(204))
    get = respx.get(f"{BASE_URL}/carts/c1").mock(return_value=httpx.Response(200, json=CART))
    carts = CartApi(client)

    carts.add_item("c1", "p1", 3)
    carts.set_quantity("c1", "p1", 5)
    carts.remove_item("c1", "p1")
    carts.delete("c1")
    cart = carts.cart("c1")

    assert add.calls.last.request.read() == b'{"product_id":"p1","quantity":3}'
    assert put.calls.last.request.read() == b'{"product_id":"p1","quantity":5}'
    assert remove.called
    assert delete.called
    assert get.called
    assert cart.id == "c1"


def test_the_invoice_body_has_valid_defaults_that_can_be_overridden() -> None:
    body = build_invoice_body("c1", billing_city="Utrecht")

    assert body["cart_id"] == "c1"
    assert body["billing_city"] == "Utrecht"
    assert body["payment_method"] == "cash-on-delivery"


@respx.mock
def test_invoice_operations_use_the_documented_paths(client: ApiClient) -> None:
    post = respx.post(f"{BASE_URL}/invoices").mock(return_value=httpx.Response(201, json=INVOICE))
    guest = respx.post(f"{BASE_URL}/invoices/guest").mock(
        return_value=httpx.Response(201, json=INVOICE)
    )
    get = respx.get(f"{BASE_URL}/invoices/i1").mock(return_value=httpx.Response(200, json=INVOICE))
    listing = respx.get(f"{BASE_URL}/invoices").mock(
        return_value=httpx.Response(
            200,
            json={"current_page": 1, "last_page": 1, "per_page": 15, "total": 0, "data": []},
        )
    )
    search = respx.get(f"{BASE_URL}/invoices/search").mock(
        return_value=httpx.Response(200, json={})
    )
    status = respx.put(f"{BASE_URL}/invoices/i1/status").mock(
        return_value=httpx.Response(200, json={})
    )
    patch = respx.patch(f"{BASE_URL}/invoices/i1").mock(return_value=httpx.Response(200, json={}))
    pdf = respx.get(f"{BASE_URL}/invoices/i1/download-pdf-status").mock(
        return_value=httpx.Response(400, json={})
    )
    invoices = InvoiceApi(client)

    assert invoices.create("c1").id == "i1"
    invoices.post_guest({})
    assert invoices.invoice("i1").invoice_number == "INV-2026000001"
    assert invoices.invoices_page(page=2).total == 0
    invoices.search("INV")
    invoices.set_status("i1", "SHIPPED", "on its way")
    invoices.patch("i1", {"billing_city": "Utrecht"})
    invoices.pdf_status("i1")

    assert post.called
    assert guest.called
    assert get.called
    assert listing.calls.last.request.url.params["page"] == "2"
    assert search.calls.last.request.url.params["q"] == "INV"
    assert status.calls.last.request.read() == (
        b'{"status":"SHIPPED","status_message":"on its way"}'
    )
    assert patch.called
    assert pdf.called


@respx.mock
def test_set_status_without_a_message_sends_only_the_status(client: ApiClient) -> None:
    route = respx.put(f"{BASE_URL}/invoices/i1/status").mock(
        return_value=httpx.Response(200, json={})
    )

    InvoiceApi(client).set_status("i1", "SHIPPED")

    assert route.calls.last.request.read() == b'{"status":"SHIPPED"}'


@respx.mock
def test_payment_check_sends_the_default_details_of_the_method(client: ApiClient) -> None:
    route = respx.post(f"{BASE_URL}/payment/check").mock(return_value=httpx.Response(200, json={}))
    payments = PaymentApi(client)

    payments.check_method("gift-card")
    assert b'"gift_card_number":"ABC123"' in route.calls.last.request.read()
    payments.check_method("gift-card", {})
    assert b'"payment_details":{}' in route.calls.last.request.read()


@respx.mock
def test_delete_user_can_tolerate_a_user_that_is_in_use(client: ApiClient) -> None:
    respx.delete(f"{BASE_URL}/users/u1").mock(return_value=httpx.Response(409, json={}))

    assert delete_user(client, "u1", allow_in_use=True) is False
    with pytest.raises(UnexpectedResponseError):
        delete_user(client, "u1")


@respx.mock
def test_delete_user_reports_success(client: ApiClient) -> None:
    respx.delete(f"{BASE_URL}/users/u1").mock(return_value=httpx.Response(204))

    assert delete_user(client, "u1") is True
