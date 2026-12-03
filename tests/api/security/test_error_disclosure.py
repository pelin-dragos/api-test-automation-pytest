"""Error responses must not reveal how the application is built."""

from __future__ import annotations

from collections.abc import Callable

import httpx
import pytest

from toolshop_api_tests.catalogue import CatalogueApi
from toolshop_api_tests.contact import ContactApi
from toolshop_api_tests.users import UserApi

pytestmark = [pytest.mark.regression, pytest.mark.negative]

INTERNAL_KEYS = {"exception", "trace", "file", "line"}


def leaks(response: httpx.Response) -> set[str]:
    body = response.json()
    return INTERNAL_KEYS & set(body) if isinstance(body, dict) else set()


@pytest.mark.case("SEC-006")
@pytest.mark.risk("high")
@pytest.mark.defect("DEF-008")
@pytest.mark.xfail(
    strict=True,
    reason="DEF-008: several error responses include the exception class, the file and a stack "
    "trace (the application runs with debug output on)",
)
@pytest.mark.parametrize(
    "provoke",
    [
        lambda catalogue, accounts, contact: catalogue.related_products("no-such-product"),
        lambda catalogue, accounts, contact: accounts.refresh(),
        lambda catalogue, accounts, contact: contact.post({"subject": "S", "message": "m"}),
    ],
    ids=["related-unknown-product", "refresh-without-token", "contact-without-name"],
)
def test_error_responses_do_not_expose_internal_details(
    catalogue: CatalogueApi,
    anonymous_account: UserApi,
    anonymous_contact: ContactApi,
    provoke: Callable[[CatalogueApi, UserApi, ContactApi], httpx.Response],
) -> None:
    response = provoke(catalogue, anonymous_account, anonymous_contact)

    assert response.status_code >= 400
    assert leaks(response) == set()


@pytest.mark.case("SEC-007")
@pytest.mark.risk("medium")
def test_errors_that_are_handled_do_not_expose_internal_details(
    catalogue: CatalogueApi, anonymous_account: UserApi
) -> None:
    responses = [
        catalogue.product("no-such-product"),
        catalogue.list_products(sort="no_such_column,asc"),
        anonymous_account.me(),
    ]

    assert [leaks(response) for response in responses] == [set(), set(), set()]


@pytest.mark.case("SEC-008")
@pytest.mark.risk("low")
def test_the_two_factor_login_route_without_a_token_is_a_401(
    anonymous_account: UserApi,
) -> None:
    # Regression check for DEF-006 (the route used to answer 500); not reproduced on 2.0.
    response = anonymous_account._client.post("/totp/login/totp", json={})

    assert response.status_code == 401
