"""Invoices (orders): creation, validation, access control, search and status handling."""

from __future__ import annotations

import re
from collections.abc import Callable

import httpx
import pytest

from tests.api.conftest import CartFactory, Customer, ProductPool
from toolshop_api_tests.catalogue import CatalogueApi
from toolshop_api_tests.invoices import (
    INVOICE_STATUSES,
    PAYMENT_DETAILS,
    InvoiceApi,
    build_invoice_body,
)
from toolshop_api_tests.models import InvoicePage, ProductDetail

pytestmark = pytest.mark.regression

INVOICE_NUMBER = re.compile(r"^INV-\d{10}$")
INITIAL_STATUS = "AWAITING_FULFILLMENT"


@pytest.mark.case("INV-001")
@pytest.mark.smoke
@pytest.mark.risk("high")
def test_a_customer_can_turn_a_cart_into_an_invoice(
    make_cart: CartFactory, customer: Customer, pool: ProductPool
) -> None:
    invoice = customer.invoices.create(make_cart((pool.ordinary, 1)))

    assert INVOICE_NUMBER.match(invoice.invoice_number)
    assert invoice.user_id == customer.id
    stored = customer.invoices.invoice(invoice.id)
    assert stored.status == INITIAL_STATUS
    assert stored.status_message is None
    assert (stored.billing_street, stored.billing_city, stored.billing_country) == (
        "Main Street 1",
        "Amsterdam",
        "NL",
    )


@pytest.mark.case("INV-002")
@pytest.mark.risk("medium")
def test_invoice_numbers_are_unique_and_increase(
    make_cart: CartFactory, customer: Customer, pool: ProductPool
) -> None:
    first = customer.invoices.create(make_cart((pool.ordinary, 1)))
    second = customer.invoices.create(make_cart((pool.ordinary, 1)))

    assert int(second.invoice_number.removeprefix("INV-")) > int(
        first.invoice_number.removeprefix("INV-")
    )


@pytest.mark.case("INV-003")
@pytest.mark.risk("high")
@pytest.mark.negative
@pytest.mark.parametrize(
    "call",
    [
        lambda api: api.post(build_invoice_body("any-cart")),
        lambda api: api.list_invoices(),
        lambda api: api.get("any-invoice"),
        lambda api: api.set_status("any-invoice", "SHIPPED"),
        lambda api: api.search("INV"),
    ],
    ids=["create", "list", "get", "set-status", "search"],
)
def test_invoice_operations_need_a_login(
    guest_invoices: InvoiceApi, call: Callable[[InvoiceApi], httpx.Response]
) -> None:
    assert call(guest_invoices).status_code == 401


@pytest.mark.case("INV-004")
@pytest.mark.risk("high")
@pytest.mark.negative
@pytest.mark.parametrize(
    "field", ["billing_street", "billing_city", "billing_country", "payment_method", "cart_id"]
)
def test_a_required_invoice_field_cannot_be_left_out(
    make_cart: CartFactory, customer: Customer, pool: ProductPool, field: str
) -> None:
    body = build_invoice_body(make_cart((pool.ordinary, 1)))
    del body[field]

    response = customer.invoices.post(body)

    assert response.status_code == 422
    assert field in response.json()


@pytest.mark.case("INV-005")
@pytest.mark.risk("medium")
@pytest.mark.negative
def test_payment_details_must_be_present(
    make_cart: CartFactory, customer: Customer, pool: ProductPool
) -> None:
    body = build_invoice_body(make_cart((pool.ordinary, 1)))
    del body["payment_details"]

    response = customer.invoices.post(body)

    assert response.status_code == 422
    assert "payment_details" in response.json()


@pytest.mark.case("INV-006")
@pytest.mark.risk("medium")
@pytest.mark.parametrize(
    ("field", "length"),
    [
        ("billing_street", 70),
        ("billing_city", 40),
        ("billing_country", 40),
        ("billing_postal_code", 10),
    ],
)
def test_billing_fields_of_the_maximum_length_are_accepted(
    make_cart: CartFactory, customer: Customer, pool: ProductPool, field: str, length: int
) -> None:
    body = build_invoice_body(make_cart((pool.ordinary, 1)), **{field: "x" * length})

    assert customer.invoices.post(body).status_code == 201


@pytest.mark.case("INV-007")
@pytest.mark.risk("medium")
@pytest.mark.negative
@pytest.mark.parametrize(
    ("field", "length"),
    [
        ("billing_street", 71),
        ("billing_city", 41),
        ("billing_country", 41),
        ("billing_postal_code", 11),
    ],
)
def test_billing_fields_longer_than_the_maximum_are_rejected(
    make_cart: CartFactory, customer: Customer, pool: ProductPool, field: str, length: int
) -> None:
    body = build_invoice_body(make_cart((pool.ordinary, 1)), **{field: "x" * length})

    response = customer.invoices.post(body)

    assert response.status_code == 422
    assert field in response.json()


@pytest.mark.case("INV-008")
@pytest.mark.risk("high")
@pytest.mark.parametrize("method", list(PAYMENT_DETAILS))
def test_every_payment_method_can_be_used_to_create_an_invoice(
    make_cart: CartFactory, customer: Customer, pool: ProductPool, method: str
) -> None:
    body = build_invoice_body(
        make_cart((pool.ordinary, 1)),
        payment_method=method,
        payment_details=PAYMENT_DETAILS[method],
    )

    assert customer.invoices.post(body).status_code == 201


@pytest.mark.case("INV-009")
@pytest.mark.risk("medium")
@pytest.mark.negative
def test_an_unknown_payment_method_is_rejected(
    make_cart: CartFactory, customer: Customer, pool: ProductPool
) -> None:
    body = build_invoice_body(make_cart((pool.ordinary, 1)), payment_method="bitcoin")

    response = customer.invoices.post(body)

    assert response.status_code == 422
    assert "payment_method" in response.json()


@pytest.mark.case("INV-010")
@pytest.mark.risk("medium")
@pytest.mark.negative
def test_an_unknown_cart_is_a_404(customer: Customer) -> None:
    response = customer.invoices.post(build_invoice_body("no-such-cart"))

    assert response.status_code == 404


@pytest.mark.case("INV-011")
@pytest.mark.risk("high")
def test_a_customer_sees_only_their_own_invoices(
    make_cart: CartFactory, customer: Customer, other_customer: Customer, pool: ProductPool
) -> None:
    mine = customer.invoices.create(make_cart((pool.ordinary, 1)))
    theirs = other_customer.invoices.create(make_cart((pool.other, 1)))

    page = customer.invoices.invoices_page()

    assert {invoice.id for invoice in page.data} == {mine.id}
    assert theirs.id not in {invoice.id for invoice in page.data}


@pytest.mark.case("INV-012")
@pytest.mark.risk("high")
@pytest.mark.negative
def test_another_customers_invoice_looks_like_it_does_not_exist(
    make_cart: CartFactory, customer: Customer, other_customer: Customer, pool: ProductPool
) -> None:
    theirs = other_customer.invoices.create(make_cart((pool.ordinary, 1)))

    assert customer.invoices.get(theirs.id).status_code == 404


@pytest.mark.case("INV-013")
@pytest.mark.risk("high")
def test_an_administrator_can_read_any_invoice(
    make_cart: CartFactory,
    customer: Customer,
    admin_invoices: InvoiceApi,
    pool: ProductPool,
) -> None:
    created = customer.invoices.create(make_cart((pool.ordinary, 1)))

    assert admin_invoices.invoice(created.id).user_id == customer.id


@pytest.mark.case("INV-014")
@pytest.mark.risk("medium")
@pytest.mark.negative
def test_an_unknown_invoice_is_a_404(customer: Customer) -> None:
    assert customer.invoices.get("no-such-invoice").status_code == 404


@pytest.mark.case("INV-015")
@pytest.mark.risk("medium")
def test_invoices_are_listed_newest_first_fifteen_to_a_page(
    make_cart: CartFactory, customer: Customer, pool: ProductPool
) -> None:
    created = [customer.invoices.create(make_cart((pool.ordinary, 1))) for _ in range(3)]

    page: InvoicePage = customer.invoices.invoices_page()

    assert page.per_page == 15
    assert {invoice.id for invoice in page.data} == {invoice.id for invoice in created}
    dates = [invoice.invoice_date or "" for invoice in page.data]
    assert all(dates), "every invoice carries a date"
    assert dates == sorted(dates, reverse=True)


@pytest.mark.case("INV-016")
@pytest.mark.risk("medium")
def test_search_finds_an_invoice_by_its_number_among_the_customers_own(
    make_cart: CartFactory, customer: Customer, other_customer: Customer, pool: ProductPool
) -> None:
    mine = customer.invoices.create(make_cart((pool.ordinary, 1)))

    found = InvoicePage.model_validate_json(customer.invoices.search(mine.invoice_number).content)
    elsewhere = InvoicePage.model_validate_json(
        other_customer.invoices.search(mine.invoice_number).content
    )

    assert [invoice.id for invoice in found.data] == [mine.id]
    assert elsewhere.data == []


@pytest.mark.case("INV-017")
@pytest.mark.risk("low")
@pytest.mark.negative
def test_searching_for_a_number_that_does_not_exist_finds_nothing(customer: Customer) -> None:
    page = InvoicePage.model_validate_json(customer.invoices.search("INV-0000000000").content)

    assert page.data == []


@pytest.mark.case("INV-018")
@pytest.mark.risk("high")
@pytest.mark.parametrize("status", [s for s in INVOICE_STATUSES if s != INITIAL_STATUS])
def test_an_administrator_can_move_an_invoice_to_any_other_status(
    make_cart: CartFactory,
    customer: Customer,
    admin_invoices: InvoiceApi,
    pool: ProductPool,
    status: str,
) -> None:
    invoice = customer.invoices.create(make_cart((pool.ordinary, 1)))

    response = admin_invoices.set_status(invoice.id, status)

    assert response.status_code == 200
    assert admin_invoices.invoice(invoice.id).status == status


@pytest.mark.case("INV-019")
@pytest.mark.risk("low")
@pytest.mark.parametrize("length", [5, 50])
def test_a_status_message_of_five_to_fifty_characters_is_stored(
    make_cart: CartFactory,
    customer: Customer,
    admin_invoices: InvoiceApi,
    pool: ProductPool,
    length: int,
) -> None:
    invoice = customer.invoices.create(make_cart((pool.ordinary, 1)))
    message = "m" * length

    response = admin_invoices.set_status(invoice.id, "ON_HOLD", message)

    assert response.status_code == 200
    assert admin_invoices.invoice(invoice.id).status_message == message


@pytest.mark.case("INV-020")
@pytest.mark.risk("medium")
@pytest.mark.negative
@pytest.mark.parametrize(
    ("status", "message", "field"),
    [
        ("NOT_A_STATUS", None, "status"),
        ("SHIPPED", "m" * 4, "status_message"),
        ("SHIPPED", "m" * 51, "status_message"),
    ],
    ids=["unknown-status", "message-too-short", "message-too-long"],
)
def test_an_invalid_status_or_status_message_is_rejected(
    make_cart: CartFactory,
    customer: Customer,
    admin_invoices: InvoiceApi,
    pool: ProductPool,
    status: str,
    message: str | None,
    field: str,
) -> None:
    invoice = customer.invoices.create(make_cart((pool.ordinary, 1)))

    response = admin_invoices.set_status(invoice.id, status, message)

    assert response.status_code == 422
    assert field in response.json()["errors"]
    assert admin_invoices.invoice(invoice.id).status == INITIAL_STATUS


@pytest.mark.case("INV-021")
@pytest.mark.risk("medium")
def test_a_customer_can_correct_the_billing_city_of_their_own_invoice(
    make_cart: CartFactory, customer: Customer, pool: ProductPool
) -> None:
    invoice = customer.invoices.create(make_cart((pool.ordinary, 1)))

    response = customer.invoices.patch(invoice.id, {"billing_city": "Utrecht"})

    assert response.status_code == 200
    assert customer.invoices.invoice(invoice.id).billing_city == "Utrecht"


@pytest.mark.case("INV-022")
@pytest.mark.risk("high")
@pytest.mark.negative
def test_another_customer_cannot_change_an_invoice_they_do_not_own(
    make_cart: CartFactory, customer: Customer, other_customer: Customer, pool: ProductPool
) -> None:
    invoice = customer.invoices.create(make_cart((pool.ordinary, 1)))

    other_customer.invoices.patch(invoice.id, {"billing_city": "Hacked"})

    assert customer.invoices.invoice(invoice.id).billing_city == "Amsterdam"


@pytest.mark.case("INV-023")
@pytest.mark.risk("high")
def test_a_guest_can_check_out_without_an_account(
    guest_invoices: InvoiceApi, make_cart: CartFactory, pool: ProductPool
) -> None:
    body = {
        **build_invoice_body(make_cart((pool.ordinary, 1))),
        "guest_email": "guest@example.test",
        "guest_first_name": "Guest",
        "guest_last_name": "Buyer",
    }

    response = guest_invoices.post_guest(body)

    assert response.status_code == 201
    assert response.json()["user_id"] is None
    assert INVOICE_NUMBER.match(response.json()["invoice_number"])


@pytest.mark.case("INV-024")
@pytest.mark.risk("medium")
@pytest.mark.negative
@pytest.mark.parametrize(
    ("change", "field"),
    [
        ({"guest_email": "not-an-email"}, "guest_email"),
        ({"guest_email": None}, "guest_email"),
        ({"guest_first_name": None}, "guest_first_name"),
        ({"guest_last_name": None}, "guest_last_name"),
    ],
    ids=["bad-email", "no-email", "no-first-name", "no-last-name"],
)
def test_a_guest_checkout_needs_a_valid_email_and_a_name(
    guest_invoices: InvoiceApi,
    make_cart: CartFactory,
    pool: ProductPool,
    change: dict[str, object],
    field: str,
) -> None:
    body = {
        **build_invoice_body(make_cart((pool.ordinary, 1))),
        "guest_email": "guest@example.test",
        "guest_first_name": "Guest",
        "guest_last_name": "Buyer",
    }
    for key, value in change.items():
        if value is None:
            del body[key]
        else:
            body[key] = value

    response = guest_invoices.post_guest(body)

    assert response.status_code == 422
    assert field in response.json()["errors"]


@pytest.mark.case("INV-025")
@pytest.mark.risk("low")
@pytest.mark.negative
def test_the_pdf_of_a_new_invoice_is_not_yet_available(
    make_cart: CartFactory, customer: Customer, pool: ProductPool
) -> None:
    # The PDF is produced later by a background job, which this test stack does not run.
    invoice = customer.invoices.create(make_cart((pool.ordinary, 1)))

    response = customer.invoices.pdf_status(invoice.id)

    assert response.status_code == 400
    assert response.json() == {"status": "NOT_INITIATED"}


@pytest.mark.case("INV-026")
@pytest.mark.risk("high")
@pytest.mark.negative
@pytest.mark.defect("DEF-010")
@pytest.mark.xfail(strict=True, reason="DEF-010: an empty cart can be turned into an invoice")
def test_an_empty_cart_cannot_be_invoiced(make_cart: CartFactory, customer: Customer) -> None:
    response = customer.invoices.post(build_invoice_body(make_cart()))

    assert 400 <= response.status_code < 500


@pytest.mark.case("INV-027")
@pytest.mark.risk("high")
@pytest.mark.negative
@pytest.mark.defect("DEF-011")
@pytest.mark.xfail(
    strict=True,
    reason="DEF-011: any logged-in customer can change the status of another customer's invoice",
)
def test_a_customer_cannot_change_the_status_of_someone_elses_invoice(
    make_cart: CartFactory,
    customer: Customer,
    other_customer: Customer,
    admin_invoices: InvoiceApi,
    pool: ProductPool,
) -> None:
    invoice = customer.invoices.create(make_cart((pool.ordinary, 1)))

    response = other_customer.invoices.set_status(invoice.id, "COMPLETED")

    assert 400 <= response.status_code < 500
    assert admin_invoices.invoice(invoice.id).status == INITIAL_STATUS


@pytest.mark.case("INV-028")
@pytest.mark.risk("high")
@pytest.mark.negative
@pytest.mark.defect("DEF-026")
@pytest.mark.xfail(
    strict=True,
    reason="DEF-026 (candidate): stock is never checked; an invoice can cover more units "
    "than exist",
)
def test_an_invoice_cannot_cover_more_units_than_are_in_stock(
    catalogue: CatalogueApi,
    make_cart: CartFactory,
    customer: Customer,
    pool: ProductPool,
) -> None:
    stock = ProductDetail.model_validate_json(catalogue.product(pool.ordinary.id).content).stock
    assert stock is not None

    response = customer.invoices.post(build_invoice_body(make_cart((pool.ordinary, stock + 1))))

    assert 400 <= response.status_code < 500


@pytest.mark.case("INV-029")
@pytest.mark.risk("high")
@pytest.mark.negative
@pytest.mark.defect("DEF-028")
@pytest.mark.xfail(
    strict=True,
    reason="DEF-028 (candidate): a credit-card invoice with invalid payment details returns "
    "500 instead of a validation error",
)
def test_invalid_payment_details_on_an_invoice_are_a_client_error(
    make_cart: CartFactory, customer: Customer, pool: ProductPool
) -> None:
    body = build_invoice_body(
        make_cart((pool.ordinary, 1)),
        payment_method="credit-card",
        payment_details={"credit_card_number": "not-a-card"},
    )

    response = customer.invoices.post(body)

    assert 400 <= response.status_code < 500


@pytest.mark.case("INV-030")
@pytest.mark.risk("high")
@pytest.mark.negative
@pytest.mark.defect("DEF-029")
@pytest.mark.xfail(
    strict=True,
    reason="DEF-029 (candidate): the same cart can be invoiced again and again",
)
def test_a_cart_cannot_be_invoiced_twice(
    make_cart: CartFactory, customer: Customer, pool: ProductPool
) -> None:
    cart_id = make_cart((pool.ordinary, 1))
    customer.invoices.create(cart_id)

    second = customer.invoices.post(build_invoice_body(cart_id))

    assert 400 <= second.status_code < 500


@pytest.mark.case("INV-031")
@pytest.mark.risk("medium")
@pytest.mark.negative
@pytest.mark.defect("DEF-030")
@pytest.mark.xfail(
    strict=False,
    reason="DEF-030 (candidate): setting an invoice to the status it already has answers 404 "
    "'Invoice not found' when it happens within the second of the previous change. Intermittent "
    "by nature, so XPASS is not an error.",
)
def test_setting_the_status_an_invoice_already_has_is_not_an_error(
    make_cart: CartFactory,
    customer: Customer,
    admin_invoices: InvoiceApi,
    pool: ProductPool,
) -> None:
    invoice = customer.invoices.create(make_cart((pool.ordinary, 1)))
    assert admin_invoices.set_status(invoice.id, "SHIPPED").status_code == 200

    again = admin_invoices.set_status(invoice.id, "SHIPPED")

    assert again.status_code == 200
