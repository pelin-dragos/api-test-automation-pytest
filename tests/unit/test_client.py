import logging

import httpx
import pytest
import respx

from toolshop_api_tests.client import ApiClient, UnexpectedResponseError, expect_status

BASE_URL = "http://toolshop.test"


@pytest.fixture
def api() -> ApiClient:
    return ApiClient(BASE_URL, timeout_seconds=3)


@respx.mock
def test_requests_go_to_the_base_url_and_ask_for_json(api: ApiClient) -> None:
    route = respx.get(f"{BASE_URL}/products").mock(return_value=httpx.Response(200, json={}))

    api.get("/products")

    assert route.called
    assert route.calls.last.request.headers["Accept"] == "application/json"


@respx.mock
def test_each_http_verb_sends_the_matching_method(api: ApiClient) -> None:
    route = respx.route(url=f"{BASE_URL}/x").mock(return_value=httpx.Response(200, json={}))

    api.post("/x", json={})
    api.put("/x", json={})
    api.patch("/x", json={})
    api.delete("/x")

    assert [call.request.method for call in route.calls] == ["POST", "PUT", "PATCH", "DELETE"]


@respx.mock
def test_query_parameters_are_sent(api: ApiClient) -> None:
    route = respx.get(f"{BASE_URL}/products").mock(return_value=httpx.Response(200, json={}))

    api.get("/products", params={"page": 2})

    assert route.calls.last.request.url.params["page"] == "2"


@respx.mock
def test_logs_never_contain_passwords_or_tokens(
    api: ApiClient, caplog: pytest.LogCaptureFixture
) -> None:
    caplog.set_level(logging.DEBUG, logger="toolshop.http")
    respx.post(f"{BASE_URL}/users/login").mock(
        return_value=httpx.Response(200, json={"access_token": "token-value-123"})
    )

    api.post("/users/login", json={"email": "a@example.test", "password": "pw-value-456"})

    logged = caplog.text
    assert "POST" in logged
    assert "pw-value-456" not in logged
    assert "token-value-123" not in logged


@respx.mock
def test_long_bodies_are_truncated_in_logs(
    api: ApiClient, caplog: pytest.LogCaptureFixture
) -> None:
    caplog.set_level(logging.DEBUG, logger="toolshop.http")
    respx.get(f"{BASE_URL}/big").mock(return_value=httpx.Response(200, json={"text": "x" * 5000}))

    api.get("/big")

    assert "more chars" in caplog.text


@respx.mock
def test_non_json_bodies_are_logged_as_text(
    api: ApiClient, caplog: pytest.LogCaptureFixture
) -> None:
    caplog.set_level(logging.DEBUG, logger="toolshop.http")
    respx.get(f"{BASE_URL}/page").mock(return_value=httpx.Response(200, text="<html>ok</html>"))

    api.get("/page")

    assert "<html>ok</html>" in caplog.text


@respx.mock
def test_expect_status_returns_the_response_when_status_matches(api: ApiClient) -> None:
    respx.get(f"{BASE_URL}/ok").mock(return_value=httpx.Response(204))

    response = expect_status(api.get("/ok"), 204)

    assert response.status_code == 204


@respx.mock
def test_expect_status_error_explains_the_mismatch_and_masks_secrets(api: ApiClient) -> None:
    respx.get(f"{BASE_URL}/bad").mock(
        return_value=httpx.Response(500, json={"message": "boom", "password": "pw-value-456"})
    )

    with pytest.raises(UnexpectedResponseError) as error:
        expect_status(api.get("/bad"), 200)

    message = str(error.value)
    assert "returned 500, expected 200" in message
    assert "boom" in message
    assert "pw-value-456" not in message


@respx.mock
def test_client_can_be_used_as_a_context_manager() -> None:
    respx.get(f"{BASE_URL}/ok").mock(return_value=httpx.Response(200, json={}))

    with ApiClient(BASE_URL) as api:
        assert api.get("/ok").status_code == 200
