"""Changing a password and recovering a forgotten one."""

from __future__ import annotations

import pytest

from tests.api.conftest import Customer
from toolshop_api_tests.factories import build_password
from toolshop_api_tests.mailbox import MailCatcher
from toolshop_api_tests.users import UserApi

pytestmark = pytest.mark.regression

RESET_SUBJECT = "Forget password"
FIXED_RESET_PASSWORD = "welcome02"


@pytest.mark.case("PWD-001")
@pytest.mark.risk("high")
def test_changing_the_password_replaces_the_old_one(
    anonymous_account: UserApi, customer: Customer
) -> None:
    new = build_password()

    response = customer.account.change_password(customer.password, new, new)

    assert response.status_code == 200
    assert anonymous_account.login(customer.email, customer.password).status_code == 401
    assert anonymous_account.login(customer.email, new).status_code == 200


@pytest.mark.case("PWD-002")
@pytest.mark.risk("high")
@pytest.mark.negative
def test_a_wrong_current_password_is_refused_and_nothing_changes(
    anonymous_account: UserApi, customer: Customer
) -> None:
    new = build_password()

    response = customer.account.change_password("Not-My-Pass-1!x", new, new)

    assert response.status_code == 400
    assert anonymous_account.login(customer.email, customer.password).status_code == 200


@pytest.mark.case("PWD-003")
@pytest.mark.risk("medium")
@pytest.mark.negative
def test_a_confirmation_that_does_not_match_is_rejected(customer: Customer) -> None:
    new = build_password()

    response = customer.account.change_password(customer.password, new, new + "x")

    assert response.status_code == 422
    assert "new_password" in response.json()["errors"]


@pytest.mark.case("PWD-004")
@pytest.mark.risk("medium")
@pytest.mark.negative
def test_the_new_password_must_differ_from_the_current_one(customer: Customer) -> None:
    response = customer.account.change_password(
        customer.password, customer.password, customer.password
    )

    assert response.status_code == 400


@pytest.mark.case("PWD-005")
@pytest.mark.risk("high")
@pytest.mark.negative
@pytest.mark.parametrize(
    "weak",
    ["abc", "alllowercase1!", "ALLUPPERCASE1!", "NoDigitsHere!", "NoSymbols123x"],
    ids=["too-short", "no-uppercase", "no-lowercase", "no-digit", "no-symbol"],
)
def test_a_new_password_that_breaks_the_policy_is_rejected(customer: Customer, weak: str) -> None:
    response = customer.account.change_password(customer.password, weak, weak)

    assert response.status_code == 422
    assert "new_password" in response.json()["errors"]


@pytest.mark.case("PWD-006")
@pytest.mark.risk("high")
@pytest.mark.negative
def test_changing_a_password_needs_a_login(anonymous_account: UserApi) -> None:
    response = anonymous_account.change_password("x", "y", "y")

    assert response.status_code == 401


@pytest.mark.case("PWD-007")
@pytest.mark.risk("high")
def test_a_password_reset_e_mails_the_customer_and_retires_the_old_password(
    anonymous_account: UserApi, mailbox: MailCatcher, customer: Customer
) -> None:
    response = anonymous_account.forgot_password(customer.email)

    assert response.status_code == 200
    mailbox.wait_for(customer.email, RESET_SUBJECT)
    assert anonymous_account.login(customer.email, customer.password).status_code == 401


@pytest.mark.case("PWD-008")
@pytest.mark.risk("medium")
@pytest.mark.negative
def test_a_password_reset_for_an_unknown_address_is_refused(
    anonymous_account: UserApi,
) -> None:
    response = anonymous_account.forgot_password("nobody.here@example.test")

    assert response.status_code == 422


@pytest.mark.case("PWD-009")
@pytest.mark.risk("high")
@pytest.mark.negative
@pytest.mark.defect("DEF-004")
@pytest.mark.xfail(
    strict=True,
    reason="DEF-004: a validation error answers 302 (redirect) when the client does not ask "
    "for JSON, instead of 422",
)
def test_a_validation_error_is_a_422_even_without_an_accept_header(customer: Customer) -> None:
    new = build_password()

    response = customer.account.change_password(
        customer.password, new, new + "x", headers={"Accept": "*/*"}
    )

    assert response.status_code == 422


@pytest.mark.case("PWD-010")
@pytest.mark.risk("high")
@pytest.mark.negative
@pytest.mark.defect("DEF-005")
@pytest.mark.xfail(
    strict=True,
    reason="DEF-005: the password reset answers differently for known and unknown addresses, "
    "so anyone can find out who has an account",
)
def test_the_password_reset_does_not_reveal_whether_an_account_exists(
    anonymous_account: UserApi, customer: Customer
) -> None:
    known = anonymous_account.forgot_password(customer.email)
    unknown = anonymous_account.forgot_password("nobody.here@example.test")

    assert known.status_code == unknown.status_code


@pytest.mark.case("PWD-011")
@pytest.mark.risk("high")
@pytest.mark.negative
@pytest.mark.defect("DEF-037")
@pytest.mark.xfail(
    strict=True,
    reason="DEF-037 (candidate): a password reset sets the same fixed, publicly known password "
    f"({FIXED_RESET_PASSWORD}) for every account and e-mails it in clear text",
)
def test_a_password_reset_does_not_set_a_fixed_known_password(
    anonymous_account: UserApi, customer: Customer
) -> None:
    anonymous_account.forgot_password(customer.email)

    assert anonymous_account.login(customer.email, FIXED_RESET_PASSWORD).status_code == 401


@pytest.mark.case("PWD-012")
@pytest.mark.risk("low")
@pytest.mark.negative
@pytest.mark.defect("DEF-038")
@pytest.mark.xfail(
    strict=True,
    reason="DEF-038 (candidate): a password reset without an e-mail address answers 404 "
    "instead of a validation error",
)
def test_a_password_reset_without_an_address_is_a_validation_error(
    anonymous_account: UserApi,
) -> None:
    assert anonymous_account.forgot_password(None).status_code == 422
