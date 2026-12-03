"""The customer profile: reading, updating and who may do either."""

from __future__ import annotations

from collections.abc import Callable

import httpx
import pytest

from tests.api.conftest import Customer
from toolshop_api_tests.models import UserPage
from toolshop_api_tests.users import UserApi

pytestmark = pytest.mark.regression

ADDRESS = {"street": "Main Street 1", "city": "Utrecht", "country": "NL"}


def full_profile(customer: Customer, **overrides: object) -> dict[str, object]:
    """A complete, valid body for `PUT /users/{id}` (which requires the whole profile)."""
    body: dict[str, object] = {
        "first_name": "Anna",
        "last_name": "Lee",
        "email": customer.email,
        "dob": "1990-05-05",
        "phone": "0612345678",
        "address": ADDRESS,
    }
    body.update(overrides)
    return body


@pytest.mark.case("PRF-001")
@pytest.mark.smoke
@pytest.mark.risk("high")
def test_a_customer_reads_their_own_profile(customer: Customer) -> None:
    profile = customer.account.profile()

    assert profile.id == customer.id
    assert profile.email == customer.email
    assert profile.first_name == customer.registered.user.first_name


@pytest.mark.case("PRF-002")
@pytest.mark.risk("high")
def test_a_profile_never_contains_a_password(customer: Customer) -> None:
    keys = set(customer.account.me().json())

    assert keys.isdisjoint({"password", "password_hash", "remember_token"})


@pytest.mark.case("PRF-003")
@pytest.mark.risk("medium")
def test_a_customer_can_read_their_profile_by_id(customer: Customer) -> None:
    response = customer.account.get(customer.id)

    assert response.status_code == 200
    assert response.json()["id"] == customer.id


@pytest.mark.case("PRF-004")
@pytest.mark.risk("high")
@pytest.mark.negative
def test_a_customer_cannot_read_another_customers_profile(
    customer: Customer, other_customer: Customer
) -> None:
    response = customer.account.get(other_customer.id)

    assert response.status_code == 404
    assert other_customer.email not in response.text


@pytest.mark.case("PRF-005")
@pytest.mark.risk("high")
def test_an_administrator_can_read_any_profile_including_the_role(
    customer: Customer, admin_account: UserApi
) -> None:
    response = admin_account.get(customer.id)

    assert response.status_code == 200
    assert response.json()["role"] == "user"


@pytest.mark.case("PRF-006")
@pytest.mark.risk("medium")
@pytest.mark.negative
def test_an_unknown_user_is_a_404(customer: Customer) -> None:
    assert customer.account.get("no-such-user").status_code == 404


@pytest.mark.case("PRF-007")
@pytest.mark.risk("high")
@pytest.mark.negative
@pytest.mark.parametrize(
    "call",
    [
        lambda api: api.me(),
        lambda api: api.get("any-user"),
        lambda api: api.update("any-user", {}),
        lambda api: api.patch("any-user", {}),
        lambda api: api.search("a"),
        lambda api: api.logout(),
    ],
    ids=["me", "get", "update", "patch", "search", "logout"],
)
def test_profile_operations_need_a_login(
    anonymous_account: UserApi, call: Callable[[UserApi], httpx.Response]
) -> None:
    assert call(anonymous_account).status_code == 401


@pytest.mark.case("PRF-008")
@pytest.mark.risk("high")
def test_a_full_profile_update_is_stored(customer: Customer) -> None:
    response = customer.account.update(customer.id, full_profile(customer))

    assert response.status_code == 200
    stored = customer.account.me().json()
    assert stored["first_name"] == "Anna"
    assert stored["phone"] == "0612345678"
    assert stored["address"]["city"] == "Utrecht"


@pytest.mark.case("PRF-009")
@pytest.mark.risk("medium")
@pytest.mark.negative
def test_a_full_update_needs_the_address(customer: Customer) -> None:
    body = full_profile(customer)
    del body["address"]

    response = customer.account.update(customer.id, body)

    assert response.status_code == 422
    assert {"address.street", "address.city", "address.country"} <= set(response.json())


@pytest.mark.case("PRF-010")
@pytest.mark.risk("high")
def test_a_partial_update_changes_only_the_fields_sent(customer: Customer) -> None:
    before = customer.account.me().json()

    response = customer.account.patch(customer.id, {"first_name": "Annie"})

    assert response.status_code == 200
    after = customer.account.me().json()
    assert after["first_name"] == "Annie"
    assert after["last_name"] == before["last_name"]
    assert after["email"] == before["email"]


@pytest.mark.case("PRF-011")
@pytest.mark.risk("medium")
@pytest.mark.negative
@pytest.mark.parametrize(
    ("body", "field"),
    [({"first_name": "a" * 41}, "first_name"), ({"dob": "2015-01-01"}, "dob")],
    ids=["first-name-too-long", "under-eighteen"],
)
def test_an_invalid_partial_update_is_rejected_and_nothing_changes(
    customer: Customer, body: dict[str, object], field: str
) -> None:
    before = customer.account.me().json()

    response = customer.account.patch(customer.id, body)

    assert response.status_code == 422
    assert field in response.json()
    assert customer.account.me().json() == before


@pytest.mark.case("PRF-012")
@pytest.mark.risk("high")
@pytest.mark.negative
@pytest.mark.parametrize("method", ["update", "patch"])
def test_a_customer_cannot_change_another_customers_profile(
    customer: Customer, other_customer: Customer, method: str
) -> None:
    body = full_profile(other_customer, first_name="Hacked")
    send = customer.account.update if method == "update" else customer.account.patch

    response = send(other_customer.id, body)

    assert response.status_code == 403
    assert other_customer.account.profile().first_name != "Hacked"


@pytest.mark.case("PRF-013")
@pytest.mark.risk("high")
@pytest.mark.negative
def test_a_customer_cannot_make_themselves_an_administrator(
    customer: Customer, admin_account: UserApi
) -> None:
    customer.account.patch(customer.id, {"role": "admin"})

    assert admin_account.get(customer.id).json()["role"] == "user"
    assert customer.account.list_users().status_code == 403


@pytest.mark.case("PRF-014")
@pytest.mark.risk("high")
@pytest.mark.negative
def test_the_password_cannot_be_changed_through_a_profile_update(customer: Customer) -> None:
    customer.account.patch(customer.id, {"password": "Hijacked1!aa"})

    assert customer.account.login(customer.email, customer.password).status_code == 200
    assert customer.account.login(customer.email, "Hijacked1!aa").status_code == 401


@pytest.mark.case("PRF-015")
@pytest.mark.risk("high")
@pytest.mark.negative
def test_only_an_administrator_can_list_users(customer: Customer, admin_account: UserApi) -> None:
    assert customer.account.list_users().status_code == 403

    response = admin_account.list_users()

    assert response.status_code == 200
    page = UserPage.model_validate_json(response.content)
    assert page.total >= 1
    assert page.data


@pytest.mark.case("PRF-016")
@pytest.mark.risk("medium")
def test_an_administrator_can_update_a_customers_profile(
    customer: Customer, admin_account: UserApi
) -> None:
    response = admin_account.patch(customer.id, {"first_name": "ByAdmin"})

    assert response.status_code == 200
    assert customer.account.profile().first_name == "ByAdmin"


@pytest.mark.case("PRF-017")
@pytest.mark.risk("medium")
def test_a_customer_can_search_for_themselves(customer: Customer) -> None:
    response = customer.account.search(customer.email)

    assert response.status_code == 200
    assert customer.id in {user.id for user in UserPage.model_validate_json(response.content).data}


@pytest.mark.case("PRF-018")
@pytest.mark.risk("high")
@pytest.mark.negative
@pytest.mark.defect("DEF-032")
@pytest.mark.xfail(
    strict=True,
    reason="DEF-032 (candidate): changing your e-mail to one already in use answers 403 and "
    "puts the raw SQL error, with the other customer's address, in the response",
)
def test_taking_an_e_mail_address_that_is_in_use_is_a_validation_error(
    customer: Customer, other_customer: Customer
) -> None:
    response = customer.account.update(
        customer.id, full_profile(customer, email=other_customer.email)
    )

    assert response.status_code == 422
    assert "SQLSTATE" not in response.text


@pytest.mark.case("PRF-019")
@pytest.mark.risk("medium")
@pytest.mark.negative
@pytest.mark.defect("DEF-033")
@pytest.mark.xfail(
    strict=True, reason="DEF-033 (candidate): a profile update accepts a malformed e-mail address"
)
def test_a_profile_update_rejects_a_malformed_e_mail_address(customer: Customer) -> None:
    response = customer.account.update(customer.id, full_profile(customer, email="abc"))

    assert response.status_code == 422


@pytest.mark.case("PRF-020")
@pytest.mark.risk("high")
@pytest.mark.negative
@pytest.mark.defect("DEF-034")
@pytest.mark.xfail(
    strict=True,
    reason="DEF-034 (candidate): any customer can search all customers and read their e-mail "
    "address and date of birth",
)
def test_a_customer_cannot_find_other_customers_through_search(
    customer: Customer, other_customer: Customer
) -> None:
    response = customer.account.search(other_customer.email)

    assert other_customer.id not in {
        user.id for user in UserPage.model_validate_json(response.content).data
    }


@pytest.mark.case("PRF-021")
@pytest.mark.risk("medium")
@pytest.mark.negative
@pytest.mark.defect("DEF-035")
@pytest.mark.xfail(
    strict=True,
    reason="DEF-035 (candidate): a customer can change administrative fields of their own "
    "account, such as `enabled`, with a profile update",
)
def test_a_customer_cannot_disable_their_own_account(customer: Customer) -> None:
    customer.account.patch(customer.id, {"enabled": False})

    assert customer.account.me().status_code == 200
