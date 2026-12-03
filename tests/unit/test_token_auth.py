import httpx
import pytest
import respx

from toolshop_api_tests.auth import AuthenticationError, BearerToken, TokenAuth
from toolshop_api_tests.client import ApiClient

BASE_URL = "http://toolshop.test"


class FakeClock:
    def __init__(self) -> None:
        self.now = 1000.0

    def __call__(self) -> float:
        return self.now


def token_response(token: str, expires_in: int = 300) -> httpx.Response:
    return httpx.Response(
        200, json={"access_token": token, "token_type": "bearer", "expires_in": expires_in}
    )


@pytest.fixture
def clock() -> FakeClock:
    return FakeClock()


def make_client(clock: FakeClock) -> ApiClient:
    auth = TokenAuth("user@example.test", "pw-value-456", clock=clock, leeway_seconds=30)
    return ApiClient(BASE_URL, auth=auth)


@respx.mock
def test_first_request_logs_in_and_sends_the_bearer_token(clock: FakeClock) -> None:
    login = respx.post(f"{BASE_URL}/users/login").mock(return_value=token_response("tok-1"))
    target = respx.get(f"{BASE_URL}/users/me").mock(return_value=httpx.Response(200, json={}))

    make_client(clock).get("/users/me")

    assert login.call_count == 1
    assert target.calls.last.request.headers["Authorization"] == "Bearer tok-1"


@respx.mock
def test_login_body_carries_the_credentials(clock: FakeClock) -> None:
    login = respx.post(f"{BASE_URL}/users/login").mock(return_value=token_response("tok-1"))
    respx.get(f"{BASE_URL}/users/me").mock(return_value=httpx.Response(200, json={}))

    make_client(clock).get("/users/me")

    assert login.calls.last.request.read() == (
        b'{"email":"user@example.test","password":"pw-value-456"}'
    )


@respx.mock
def test_token_is_reused_while_it_is_still_valid(clock: FakeClock) -> None:
    login = respx.post(f"{BASE_URL}/users/login").mock(return_value=token_response("tok-1"))
    respx.get(f"{BASE_URL}/users/me").mock(return_value=httpx.Response(200, json={}))
    api = make_client(clock)

    api.get("/users/me")
    clock.now += 200  # 100 s left, more than the 30 s leeway
    api.get("/users/me")

    assert login.call_count == 1


@respx.mock
def test_token_is_renewed_before_it_expires(clock: FakeClock) -> None:
    login = respx.post(f"{BASE_URL}/users/login").mock(
        side_effect=[token_response("tok-1"), token_response("tok-2")]
    )
    target = respx.get(f"{BASE_URL}/users/me").mock(return_value=httpx.Response(200, json={}))
    api = make_client(clock)

    api.get("/users/me")
    clock.now += 280  # 20 s left, inside the 30 s leeway
    api.get("/users/me")

    assert login.call_count == 2
    assert target.calls.last.request.headers["Authorization"] == "Bearer tok-2"


@respx.mock
def test_failed_login_raises_without_leaking_credentials(clock: FakeClock) -> None:
    respx.post(f"{BASE_URL}/users/login").mock(return_value=httpx.Response(401, json={}))

    with pytest.raises(AuthenticationError) as error:
        make_client(clock).get("/users/me")

    assert "401" in str(error.value)
    assert "pw-value-456" not in str(error.value)


@respx.mock
def test_a_401_from_a_protected_endpoint_is_not_retried(clock: FakeClock) -> None:
    login = respx.post(f"{BASE_URL}/users/login").mock(return_value=token_response("tok-1"))
    target = respx.delete(f"{BASE_URL}/users/1").mock(return_value=httpx.Response(401, json={}))

    response = make_client(clock).delete("/users/1")

    assert response.status_code == 401
    assert login.call_count == 1
    assert target.call_count == 1


@respx.mock
def test_a_fixed_bearer_token_is_sent_without_logging_in() -> None:
    target = respx.get(f"{BASE_URL}/users/me").mock(return_value=httpx.Response(200, json={}))
    api = ApiClient(BASE_URL, auth=BearerToken("fixed-token"))

    api.get("/users/me")

    assert target.calls.last.request.headers["Authorization"] == "Bearer fixed-token"
