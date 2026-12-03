"""Registering a new customer: `POST /users/register`."""

from __future__ import annotations

import datetime as dt
import uuid

import httpx
import pytest

from toolshop_api_tests.auth import TokenAuth
from toolshop_api_tests.client import ApiClient
from toolshop_api_tests.config import Settings
from toolshop_api_tests.factories import build_registration
from toolshop_api_tests.users import UserApi, delete_user

pytestmark = pytest.mark.regression


def body(**overrides: object) -> dict[str, object]:
    return build_registration(**overrides).model_dump(mode="json", exclude_none=True)


def born(years_ago: int, extra_days: int = 0) -> str:
    """A birth date `years_ago` years and `extra_days` days before today (Feb 29 becomes Feb 28)."""
    today = dt.date.today()
    try:
        anniversary = today.replace(year=today.year - years_ago)
    except ValueError:
        anniversary = today.replace(year=today.year - years_ago, day=28)
    return (anniversary - dt.timedelta(days=extra_days)).isoformat()


def discard(admin_client: ApiClient, response: httpx.Response) -> None:
    """Delete the account a (wrongly accepted) registration created, so tests leave no trace."""
    if response.status_code == 201:
        delete_user(admin_client, response.json()["id"], allow_in_use=True)


@pytest.mark.case("REG-001")
@pytest.mark.smoke
@pytest.mark.risk("high")
def test_a_new_customer_can_register_and_then_log_in(anonymous_account: UserApi) -> None:
    data = body()

    response = anonymous_account.register(data)

    assert response.status_code == 201
    created = response.json()
    assert created["email"] == data["email"]
    assert created["first_name"] == data["first_name"]
    assert created["id"]
    assert anonymous_account.login(str(data["email"]), str(data["password"])).status_code == 200


@pytest.mark.case("REG-002")
@pytest.mark.risk("high")
def test_the_registration_response_does_not_contain_the_password(
    anonymous_account: UserApi,
) -> None:
    response = anonymous_account.register(body())

    assert "password" not in response.json()


@pytest.mark.case("REG-003")
@pytest.mark.risk("high")
@pytest.mark.negative
@pytest.mark.parametrize("field", ["first_name", "last_name", "email", "password"])
def test_a_required_registration_field_cannot_be_left_out(
    anonymous_account: UserApi, field: str
) -> None:
    data = body()
    del data[field]

    response = anonymous_account.register(data)

    assert response.status_code == 422
    assert field in response.json()


@pytest.mark.case("REG-004")
@pytest.mark.risk("high")
@pytest.mark.negative
@pytest.mark.parametrize(
    "password",
    ["Ab1!", "abcdefg1!", "ABCDEFG1!", "Abcdefgh!", "Abcdefg12"],
    ids=["too-short", "no-uppercase", "no-lowercase", "no-digit", "no-symbol"],
)
def test_a_password_that_breaks_the_policy_is_rejected(
    anonymous_account: UserApi, password: str
) -> None:
    response = anonymous_account.register(body(password=password))

    assert response.status_code == 422
    assert "password" in response.json()


@pytest.mark.case("REG-005")
@pytest.mark.risk("medium")
def test_a_password_of_exactly_eight_characters_is_accepted(
    anonymous_account: UserApi,
) -> None:
    assert anonymous_account.register(body(password="Abcd12!x")).status_code == 201


@pytest.mark.case("REG-006")
@pytest.mark.risk("high")
@pytest.mark.negative
@pytest.mark.parametrize("spelling", ["same", "upper-case"])
def test_an_e_mail_address_can_only_be_registered_once(
    anonymous_account: UserApi, spelling: str
) -> None:
    first = body()
    anonymous_account.register(first)
    email = str(first["email"])
    again = {**first, "email": email.upper() if spelling == "upper-case" else email}

    response = anonymous_account.register(again)

    assert response.status_code == 422
    assert "email" in response.json()


@pytest.mark.case("REG-007")
@pytest.mark.risk("medium")
@pytest.mark.parametrize(
    ("field", "length"), [("first_name", 40), ("last_name", 20), ("phone", 24)]
)
def test_fields_of_the_maximum_length_are_accepted(
    anonymous_account: UserApi, field: str, length: int
) -> None:
    response = anonymous_account.register(body(**{field: "1" * length}))

    assert response.status_code == 201


@pytest.mark.case("REG-008")
@pytest.mark.risk("medium")
@pytest.mark.negative
@pytest.mark.parametrize(
    ("field", "length"), [("first_name", 41), ("last_name", 21), ("phone", 25)]
)
def test_fields_longer_than_the_maximum_are_rejected(
    anonymous_account: UserApi, field: str, length: int
) -> None:
    response = anonymous_account.register(body(**{field: "1" * length}))

    assert response.status_code == 422
    assert field in response.json()


@pytest.mark.case("REG-009")
@pytest.mark.risk("high")
def test_someone_just_over_eighteen_can_register(anonymous_account: UserApi) -> None:
    # Two days of margin keep the test independent of the server's time zone.
    assert anonymous_account.register(body(dob=born(18, extra_days=2))).status_code == 201


@pytest.mark.case("REG-010")
@pytest.mark.risk("high")
@pytest.mark.negative
@pytest.mark.parametrize("dob", [born(18, extra_days=-2), born(10), "05/05/1990", "not-a-date"])
def test_someone_under_eighteen_or_a_badly_formatted_date_is_rejected(
    anonymous_account: UserApi, dob: str
) -> None:
    response = anonymous_account.register(body(dob=dob))

    assert response.status_code == 422
    assert "dob" in response.json()


@pytest.mark.case("REG-011")
@pytest.mark.risk("medium")
def test_optional_phone_and_address_are_stored(
    anonymous_account: UserApi, settings: Settings
) -> None:
    data = body(
        phone="0612345678",
        address={"street": "Main Street 1", "city": "Utrecht", "country": "NL"},
    )
    anonymous_account.register(data)

    auth = TokenAuth(str(data["email"]), str(data["password"]))
    with ApiClient(settings.base_url, auth=auth) as api:
        profile = UserApi(api).me().json()

    assert profile["phone"] == "0612345678"
    assert profile["address"]["city"] == "Utrecht"
    assert profile["address"]["street"] == "Main Street 1"


@pytest.mark.case("REG-012")
@pytest.mark.risk("high")
@pytest.mark.negative
@pytest.mark.defect("DEF-003")
@pytest.mark.xfail(strict=True, reason="DEF-003: registration accepts malformed e-mail addresses")
@pytest.mark.parametrize(
    "template",
    ["plain-{}", "missing-at-{}.example.test", "two@@{}.example.test"],
    ids=["no-at-sign", "no-at-sign-with-domain", "two-at-signs"],
)
def test_a_malformed_e_mail_address_is_rejected_with_a_validation_error(
    anonymous_account: UserApi, admin_client: ApiClient, template: str
) -> None:
    # Unique per run: the failing 500 still creates the account (see DEF-003 in docs/defects.md),
    # so a fixed address would be refused as a duplicate the next time and hide the defect.
    response = anonymous_account.register(body(email=template.format(uuid.uuid4().hex[:10])))

    try:
        assert response.status_code == 422
    finally:
        discard(admin_client, response)


@pytest.mark.case("REG-013")
@pytest.mark.risk("medium")
@pytest.mark.negative
@pytest.mark.defect("DEF-031")
@pytest.mark.xfail(
    strict=True,
    reason="DEF-031 (candidate): the age limit is meant to be 75 but customers up to 93 are "
    "accepted (the date object is changed by the first check and reused by the second)",
)
def test_a_customer_older_than_seventy_five_is_rejected(
    anonymous_account: UserApi, admin_client: ApiClient
) -> None:
    response = anonymous_account.register(body(dob=born(80)))

    try:
        assert response.status_code == 422
    finally:
        discard(admin_client, response)
