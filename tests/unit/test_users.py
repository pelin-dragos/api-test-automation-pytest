import httpx
import pytest
import respx

from toolshop_api_tests.client import ApiClient, UnexpectedResponseError
from toolshop_api_tests.factories import build_registration
from toolshop_api_tests.users import delete_user, register_user

BASE_URL = "http://toolshop.test"

CREATED_USER = {
    "id": "u-1",
    "first_name": "Test",
    "last_name": "User",
    "email": "qa.one@example.test",
    "dob": "1990-05-05",
    "created_at": "2026-12-02 10:00:00",
    "address": {"street": None, "city": None, "state": None, "country": None, "postal_code": None},
}


@pytest.fixture
def api() -> ApiClient:
    return ApiClient(BASE_URL)


@respx.mock
def test_register_user_returns_the_user_with_the_credentials_used(api: ApiClient) -> None:
    route = respx.post(f"{BASE_URL}/users/register").mock(
        return_value=httpx.Response(201, json=CREATED_USER)
    )
    registration = build_registration(email="qa.one@example.test")

    registered = register_user(api, registration)

    assert registered.user.id == "u-1"
    assert registered.credentials.email == "qa.one@example.test"
    assert registered.credentials.password == registration.password
    sent = route.calls.last.request.read().decode()
    assert '"phone"' not in sent  # optional fields that are not set are not sent


@respx.mock
def test_register_user_fails_clearly_when_the_api_rejects_the_data(api: ApiClient) -> None:
    respx.post(f"{BASE_URL}/users/register").mock(
        return_value=httpx.Response(422, json={"password": ["too weak"]})
    )

    with pytest.raises(UnexpectedResponseError, match="returned 422, expected 201"):
        register_user(api, build_registration())


@respx.mock
def test_delete_user_expects_no_content(api: ApiClient) -> None:
    route = respx.delete(f"{BASE_URL}/users/u-1").mock(return_value=httpx.Response(204))

    delete_user(api, "u-1")

    assert route.called


@respx.mock
def test_delete_user_fails_when_not_allowed(api: ApiClient) -> None:
    respx.delete(f"{BASE_URL}/users/u-1").mock(
        return_value=httpx.Response(401, json={"message": "Unauthorized"})
    )

    with pytest.raises(UnexpectedResponseError, match="returned 401, expected 204"):
        delete_user(api, "u-1")
