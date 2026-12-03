"""Who may do what: one table of expectations for every protected resource.

Each test sends the same request as four callers and compares the statuses they got with the
documented policy:

- `anonymous`: not logged in
- `other`: a logged-in customer who does not own the resource
- `customer`: the customer who owns it
- `admin`: the administrator

Where the application breaks the policy the expected cell is left out here and a separate
`xfail` test, linked to a defect, covers it (see `docs/defects.md`).
"""

from __future__ import annotations

import pytest

from tests.api.conftest import ProductPool
from tests.api.security.conftest import Actors
from toolshop_api_tests.carts import CartApi
from toolshop_api_tests.invoices import InvoiceApi

pytestmark = [pytest.mark.regression, pytest.mark.negative]

UNKNOWN = "no-such-record"


def order_for(actors: Actors, carts: CartApi, pool: ProductPool) -> str:
    """An invoice owned by `actors.customer`; returns its id."""
    cart_id = carts.create()
    carts.fill(cart_id, [(pool.ordinary.id, 1)])
    try:
        return InvoiceApi(actors.customer.client).create(cart_id).id
    finally:
        carts.delete(cart_id)


@pytest.mark.case("ACL-001")
@pytest.mark.risk("high")
def test_who_may_read_a_customer_profile(actors: Actors) -> None:
    path = f"/users/{actors.customer.id}"

    assert actors.statuses("GET", path) == {
        "anonymous": 401,
        "other": 404,  # hidden rather than forbidden
        "customer": 200,
        "admin": 200,
    }


@pytest.mark.case("ACL-002")
@pytest.mark.risk("high")
def test_who_may_change_a_customer_profile(actors: Actors) -> None:
    path = f"/users/{actors.customer.id}"

    assert actors.statuses("PATCH", path, json={"first_name": "Changed"}) == {
        "anonymous": 401,
        "other": 403,
        "customer": 200,
        "admin": 200,
    }


@pytest.mark.case("ACL-003")
@pytest.mark.risk("high")
def test_nobody_but_an_administrator_may_delete_or_list_users(actors: Actors) -> None:
    path = f"/users/{UNKNOWN}"

    assert actors.statuses("DELETE", path) == {
        "anonymous": 401,
        "other": 403,
        "customer": 403,
        "admin": 422,  # allowed, but the id is validated first and does not exist
    }
    listing = actors.statuses("GET", "/users")
    assert listing["anonymous"] == 401
    assert listing["other"] == listing["customer"] == 403
    assert listing["admin"] == 200


@pytest.mark.case("ACL-004")
@pytest.mark.risk("high")
def test_who_may_read_an_invoice(actors: Actors, carts: CartApi, pool: ProductPool) -> None:
    path = f"/invoices/{order_for(actors, carts, pool)}"

    assert actors.statuses("GET", path) == {
        "anonymous": 401,
        "other": 404,
        "customer": 200,
        "admin": 200,
    }


@pytest.mark.case("ACL-005")
@pytest.mark.risk("high")
def test_invoice_lists_and_searches_need_a_login(actors: Actors) -> None:
    for path in ("/invoices", "/invoices/search?q=INV"):
        result = actors.statuses("GET", path)

        assert result["anonymous"] == 401, path
        assert result["other"] == result["customer"] == result["admin"] == 200, path


@pytest.mark.case("ACL-006")
@pytest.mark.risk("high")
def test_an_anonymous_caller_cannot_change_an_invoice_status(
    actors: Actors, carts: CartApi, pool: ProductPool
) -> None:
    path = f"/invoices/{order_for(actors, carts, pool)}/status"

    # Only these two: the other callers can change the status too (DEF-011), and a second change
    # to the same value within a second is answered 404 (DEF-030), which would hide the check.
    result = actors.statuses("PUT", path, json={"status": "SHIPPED"}, only=("anonymous", "admin"))

    assert result == {"anonymous": 401, "admin": 200}


@pytest.mark.case("ACL-007")
@pytest.mark.risk("high")
def test_who_may_read_a_contact_message(actors: Actors) -> None:
    message_id = actors.customer.contact.send("ACL check", "message").id

    result = actors.statuses("GET", f"/messages/{message_id}")

    assert result["anonymous"] == 401
    assert result["customer"] == result["admin"] == 200


@pytest.mark.case("ACL-008")
@pytest.mark.risk("high")
def test_contact_message_lists_and_replies_need_a_login(actors: Actors) -> None:
    message_id = actors.customer.contact.send("ACL check", "message").id

    listing = actors.statuses("GET", "/messages")
    reply = actors.statuses("POST", f"/messages/{message_id}/reply", json={"message": "A reply"})

    assert listing["anonymous"] == 401
    assert listing["customer"] == listing["admin"] == 200
    assert reply["anonymous"] == 401
    assert reply["customer"] == reply["admin"] == 201


@pytest.mark.case("ACL-009")
@pytest.mark.risk("high")
def test_an_anonymous_caller_cannot_change_a_contact_message_status(actors: Actors) -> None:
    message_id = actors.customer.contact.send("ACL check", "message").id

    result = actors.statuses(
        "PUT",
        f"/messages/{message_id}/status",
        json={"status": "RESOLVED"},
        only=("anonymous", "admin"),
    )

    assert result == {"anonymous": 401, "admin": 200}


@pytest.mark.case("ACL-010")
@pytest.mark.risk("high")
def test_favourites_need_a_login(actors: Actors) -> None:
    listing = actors.statuses("GET", "/favorites")

    assert listing["anonymous"] == 401
    assert listing["other"] == listing["customer"] == listing["admin"] == 200
    assert actors.anonymous.post("/favorites", json={"product_id": "x"}).status_code == 401


@pytest.mark.case("ACL-011")
@pytest.mark.risk("high")
def test_reports_are_for_administrators_only(actors: Actors) -> None:
    assert actors.statuses("GET", "/reports/total-sales-of-years") == {
        "anonymous": 401,
        "other": 403,
        "customer": 403,
        "admin": 200,
    }


@pytest.mark.case("ACL-012")
@pytest.mark.risk("high")
@pytest.mark.parametrize("collection", ["products", "brands", "categories"])
def test_only_an_administrator_may_delete_catalogue_records(
    actors: Actors, collection: str
) -> None:
    # An unknown id keeps this safe: the permission check comes before the lookup, so the
    # administrator gets past it and is then told the id does not exist (422).
    result = actors.statuses("DELETE", f"/{collection}/{UNKNOWN}")

    assert result == {"anonymous": 401, "other": 403, "customer": 403, "admin": 422}
