"""User operations used to prepare and clean up test data.

These helpers assert the status they rely on and raise `UnexpectedResponseError` otherwise, so a
broken precondition fails in setup with a clear message instead of as a confusing test failure.
"""

from __future__ import annotations

from collections.abc import Mapping

import httpx

from toolshop_api_tests.client import ApiClient, expect_status
from toolshop_api_tests.models import (
    Credentials,
    RegisteredUser,
    User,
    UserRegistration,
)


def register_user(client: ApiClient, registration: UserRegistration) -> RegisteredUser:
    """Setup helper: register a user and insist on 201. Use `UserApi.register` to test registration.

    Two styles live in this module on purpose. The functions prepare data and raise when the
    precondition fails (a broken setup is not a test result). The `UserApi` methods return the
    raw response, because the tests of that endpoint assert on every status code.
    """
    response = expect_status(
        client.post(
            "/users/register", json=registration.model_dump(mode="json", exclude_none=True)
        ),
        201,
    )
    return RegisteredUser(
        user=User.model_validate_json(response.content),
        credentials=Credentials(email=registration.email, password=registration.password),
    )


def delete_user(admin_client: ApiClient, user_id: str, *, allow_in_use: bool = False) -> bool:
    """Delete a user (administrators only). Returns whether the user was deleted.

    The API refuses with 409 when the user is referenced elsewhere, for example by an invoice.
    Pass `allow_in_use=True` to accept that answer; any other failure still raises.
    """
    response = admin_client.delete(f"/users/{user_id}")
    if allow_in_use and response.status_code == 409:
        return False
    expect_status(response, 204)
    return True


class UserApi:
    """Account operations: registration, login, profile, password and session."""

    def __init__(self, client: ApiClient) -> None:
        self._client = client

    def register(self, body: Mapping[str, object]) -> httpx.Response:
        return self._client.post("/users/register", json=dict(body))

    def login(self, email: str, password: str) -> httpx.Response:
        return self._client.post("/users/login", json={"email": email, "password": password})

    def me(self) -> httpx.Response:
        return self._client.get("/users/me")

    def profile(self) -> User:
        return User.model_validate_json(expect_status(self.me(), 200).content)

    def get(self, user_id: str) -> httpx.Response:
        return self._client.get(f"/users/{user_id}")

    def list_users(self) -> httpx.Response:
        return self._client.get("/users")

    def search(self, query: str) -> httpx.Response:
        return self._client.get("/users/search", params={"q": query})

    def update(self, user_id: str, body: Mapping[str, object]) -> httpx.Response:
        return self._client.put(f"/users/{user_id}", json=dict(body))

    def patch(self, user_id: str, body: Mapping[str, object]) -> httpx.Response:
        return self._client.patch(f"/users/{user_id}", json=dict(body))

    def change_password(
        self,
        current: str | None,
        new: str | None,
        confirmation: str | None,
        *,
        headers: dict[str, str] | None = None,
    ) -> httpx.Response:
        body = {
            "current_password": current,
            "new_password": new,
            "new_password_confirmation": confirmation,
        }
        return self._client.post(
            "/users/change-password",
            json={key: value for key, value in body.items() if value is not None},
            headers=headers,
        )

    def forgot_password(self, email: str | None) -> httpx.Response:
        return self._client.post("/users/forgot-password", json={"email": email} if email else {})

    def refresh(self) -> httpx.Response:
        return self._client.get("/users/refresh")

    def logout(self) -> httpx.Response:
        return self._client.get("/users/logout")

    def totp_login(self, body: Mapping[str, object]) -> httpx.Response:
        """Second step of a two-factor login."""
        return self._client.post("/totp/login/totp", json=dict(body))
