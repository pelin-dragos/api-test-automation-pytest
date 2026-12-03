"""Bearer-token authentication that logs in lazily and renews the token before it expires.

Toolshop tokens live for 5 minutes (`expires_in: 300`). A long test run, or a session-wide admin
client, would otherwise start failing with 401 halfway through. `TokenAuth` plugs into `httpx`'s
auth flow, so tests never handle tokens by hand.

It does NOT retry on 401: Toolshop answers 401 for missing permissions too, and a silent retry
would hide exactly the behaviour authorization tests need to observe.
"""

from __future__ import annotations

import time
from collections.abc import Callable, Generator

import httpx

from toolshop_api_tests.models import Token


class AuthenticationError(Exception):
    """Login failed. The message carries the status code only, never credentials."""


class TokenAuth(httpx.Auth):
    """Logs in on the first request, then reuses the token until shortly before it expires.

    `httpx` calls `auth_flow` for every request. It is a generator: `yield request` hands a
    request to httpx and receives the response back, which is how a login can happen in the
    middle of someone else's request without the test noticing.
    """

    requires_response_body = True  # the login response body is read inside `auth_flow`

    def __init__(
        self,
        email: str,
        password: str,
        *,
        login_path: str = "/users/login",
        leeway_seconds: float = 30.0,
        clock: Callable[[], float] = time.monotonic,
    ) -> None:
        self._email = email
        self._password = password
        self._login_path = login_path
        # Renew a little early: a token that expires while the request is in flight gives a 401
        # that looks like an authorization bug but is only bad timing.
        self._leeway_seconds = leeway_seconds
        # Injectable so unit tests can move time forward without sleeping. `monotonic` is used
        # because the wall clock can jump (daylight saving, NTP) and a jump would break expiry.
        self._clock = clock
        self._token: str | None = None
        self._expires_at = 0.0

    def _token_is_usable(self) -> bool:
        return self._token is not None and self._clock() < self._expires_at - self._leeway_seconds

    def _login_request(self, request: httpx.Request) -> httpx.Request:
        # The login goes to the same host as the request that needs it, so the class does not
        # need to know the base URL.
        url = httpx.URL(f"{request.url.scheme}://{request.url.netloc.decode()}{self._login_path}")
        return httpx.Request(
            "POST",
            url,
            json={"email": self._email, "password": self._password},
            headers={"Accept": "application/json"},
        )

    def _store_token(self, response: httpx.Response) -> None:
        if response.status_code != httpx.codes.OK:
            raise AuthenticationError(f"Login failed with status {response.status_code}")
        token = Token.model_validate_json(response.content)
        self._token = token.access_token
        self._expires_at = self._clock() + token.expires_in

    def auth_flow(self, request: httpx.Request) -> Generator[httpx.Request, httpx.Response, None]:
        if not self._token_is_usable():
            login_response = yield self._login_request(request)
            self._store_token(login_response)
        request.headers["Authorization"] = f"Bearer {self._token}"
        yield request


class BearerToken(httpx.Auth):
    """Send a fixed, already issued token. Used to test tokens that expire, refresh or log out."""

    def __init__(self, token: str) -> None:
        self._token = token

    def auth_flow(self, request: httpx.Request) -> Generator[httpx.Request, httpx.Response, None]:
        request.headers["Authorization"] = f"Bearer {self._token}"
        yield request
