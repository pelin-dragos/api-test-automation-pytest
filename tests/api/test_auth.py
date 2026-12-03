import pytest

from toolshop_api_tests.client import ApiClient
from toolshop_api_tests.models import RegisteredUser

pytestmark = pytest.mark.regression


@pytest.mark.case("AUTH-001")
@pytest.mark.smoke
@pytest.mark.risk("high")
def test_login_returns_a_bearer_token_valid_for_five_minutes(
    client: ApiClient, registered_user: RegisteredUser
) -> None:
    """Login is the gate to everything else: token type and lifetime are a contract.

    `TokenAuth` renews the token 30 s before it expires, so the 300 s lifetime is a number the
    framework depends on. If Toolshop changes it, this test says so.
    """
    response = client.post("/users/login", json=registered_user.credentials.model_dump(mode="json"))

    assert response.status_code == 200
    body = response.json()
    assert body["token_type"] == "bearer"
    assert body["expires_in"] == 300
    assert body["access_token"]


@pytest.mark.case("AUTH-002")
@pytest.mark.risk("high")
@pytest.mark.negative
def test_login_with_a_wrong_password_is_rejected(
    client: ApiClient, registered_user: RegisteredUser
) -> None:
    """A wrong password must give 401 and no token (the account itself is real, so the failure
    is about the password only)."""
    response = client.post(
        "/users/login",
        json={"email": registered_user.credentials.email, "password": "Wrong-Pass-1!x"},
    )

    assert response.status_code == 401


@pytest.mark.case("AUTH-003")
@pytest.mark.risk("medium")
def test_logged_in_user_reads_own_profile(
    user_client: ApiClient, registered_user: RegisteredUser
) -> None:
    """Proves the whole chain at once: register, log in (TokenAuth) and read back your own data."""
    response = user_client.get("/users/me")

    assert response.status_code == 200
    profile = response.json()
    assert profile["id"] == registered_user.user.id
    assert profile["email"] == registered_user.credentials.email


@pytest.mark.case("AUTH-004")
@pytest.mark.risk("high")
@pytest.mark.negative
def test_profile_requires_authentication(client: ApiClient) -> None:
    """The anonymous client has no token, so a protected endpoint must refuse it."""
    response = client.get("/users/me")

    assert response.status_code == 401
