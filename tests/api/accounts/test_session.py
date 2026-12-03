"""Sessions: tokens, refresh, logout, account lockout and disabled accounts."""

from __future__ import annotations

import pytest

from tests.api.conftest import Customer
from toolshop_api_tests.auth import BearerToken
from toolshop_api_tests.client import ApiClient
from toolshop_api_tests.config import Settings
from toolshop_api_tests.users import UserApi

pytestmark = pytest.mark.regression

WRONG_PASSWORD = "Wrong-Pass-1!x"
MAX_FAILED_LOGINS = 3
LOCKED = 423


def issue_token(account: UserApi, customer: Customer) -> str:
    return str(account.login(customer.email, customer.password).json()["access_token"])


def using_token(settings: Settings, token: str) -> ApiClient:
    return ApiClient(settings.base_url, auth=BearerToken(token))


def fail_logins(account: UserApi, customer: Customer, times: int) -> None:
    for _ in range(times):
        assert account.login(customer.email, WRONG_PASSWORD).status_code == 401


@pytest.mark.case("AUT-001")
@pytest.mark.risk("high")
def test_refreshing_issues_a_new_token_and_retires_the_old_one(
    settings: Settings, anonymous_account: UserApi, customer: Customer
) -> None:
    old = issue_token(anonymous_account, customer)

    with using_token(settings, old) as session:
        refreshed = UserApi(session).refresh()
        assert refreshed.status_code == 200
        assert refreshed.json()["expires_in"] == 300
        new = str(refreshed.json()["access_token"])
        assert new != old
        assert UserApi(session).me().status_code == 401  # the old token is no longer valid

    with using_token(settings, new) as session:
        assert UserApi(session).me().status_code == 200


@pytest.mark.case("AUT-002")
@pytest.mark.risk("high")
def test_logging_out_invalidates_the_token(
    settings: Settings, anonymous_account: UserApi, customer: Customer
) -> None:
    token = issue_token(anonymous_account, customer)

    with using_token(settings, token) as session:
        assert UserApi(session).logout().status_code == 200
        assert UserApi(session).me().status_code == 401


@pytest.mark.case("AUT-003")
@pytest.mark.risk("high")
@pytest.mark.negative
def test_an_account_is_locked_after_three_wrong_passwords(
    anonymous_account: UserApi, customer: Customer
) -> None:
    fail_logins(anonymous_account, customer, MAX_FAILED_LOGINS)

    response = anonymous_account.login(customer.email, customer.password)

    assert response.status_code == LOCKED
    assert "locked" in response.json()["error"].lower()


@pytest.mark.case("AUT-004")
@pytest.mark.risk("medium")
def test_a_successful_login_resets_the_count_of_failed_attempts(
    anonymous_account: UserApi, customer: Customer
) -> None:
    fail_logins(anonymous_account, customer, MAX_FAILED_LOGINS - 1)
    assert anonymous_account.login(customer.email, customer.password).status_code == 200
    fail_logins(anonymous_account, customer, MAX_FAILED_LOGINS - 1)

    assert anonymous_account.login(customer.email, customer.password).status_code == 200


@pytest.mark.case("AUT-005")
@pytest.mark.risk("high")
def test_an_administrator_can_unlock_a_locked_account(
    anonymous_account: UserApi, admin_account: UserApi, customer: Customer
) -> None:
    fail_logins(anonymous_account, customer, MAX_FAILED_LOGINS)
    assert anonymous_account.login(customer.email, customer.password).status_code == LOCKED

    unlocked = admin_account.patch(customer.id, {"failed_login_attempts": 0})

    assert unlocked.status_code == 200
    assert anonymous_account.login(customer.email, customer.password).status_code == 200


@pytest.mark.case("AUT-006")
@pytest.mark.risk("high")
@pytest.mark.negative
def test_a_disabled_account_can_neither_log_in_nor_use_an_existing_token(
    settings: Settings,
    anonymous_account: UserApi,
    admin_account: UserApi,
    customer: Customer,
) -> None:
    token = issue_token(anonymous_account, customer)
    admin_account.patch(customer.id, {"enabled": False})

    login = anonymous_account.login(customer.email, customer.password)
    with using_token(settings, token) as session:
        existing = UserApi(session).me()

    assert login.status_code == 403
    assert login.json()["error"] == "Account disabled"
    assert existing.status_code == 403


@pytest.mark.case("AUT-007")
@pytest.mark.risk("medium")
def test_a_re_enabled_account_works_again(
    anonymous_account: UserApi, admin_account: UserApi, customer: Customer
) -> None:
    admin_account.patch(customer.id, {"enabled": False})
    admin_account.patch(customer.id, {"enabled": True})

    assert anonymous_account.login(customer.email, customer.password).status_code == 200


@pytest.mark.case("AUT-008")
@pytest.mark.risk("high")
@pytest.mark.negative
def test_login_does_not_reveal_whether_an_account_exists(
    anonymous_account: UserApi, customer: Customer
) -> None:
    unknown = anonymous_account.login("nobody.here@example.test", WRONG_PASSWORD)
    known = anonymous_account.login(customer.email, WRONG_PASSWORD)

    assert unknown.status_code == known.status_code == 401
    assert unknown.json() == known.json()


@pytest.mark.case("AUT-009")
@pytest.mark.risk("medium")
@pytest.mark.negative
@pytest.mark.defect("DEF-036")
@pytest.mark.xfail(
    strict=True,
    reason="DEF-036 (candidate): refreshing without a token returns 500 and exposes the "
    "exception instead of answering 401",
)
def test_refreshing_without_a_token_is_a_401(anonymous_account: UserApi) -> None:
    assert anonymous_account.refresh().status_code == 401
